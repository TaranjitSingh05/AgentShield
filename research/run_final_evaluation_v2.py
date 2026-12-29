"""Final held-out v2 evaluation (rules, SVM, production hybrid). Evaluation only."""

from __future__ import annotations

import shutil
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compare_detectors import (  # noqa: E402
    DETECTOR_HYBRID_WEIGHTED,
    DETECTOR_RULES,
    DETECTOR_SVM,
    ExampleResult,
    MetricRow,
    evaluate_detector,
    load_eval_csv,
    metric_rows_for,
    write_charts,
    write_errors_csv,
    write_metrics_csv,
)
from run_final_evaluation import (  # noqa: E402
    build_heldout_detectors,
    copy_heldout_charts,
)
from security_engine.ml_engine.classifier import load_classifier  # noqa: E402

FINAL_V2_DIR = ROOT / "research" / "results" / "final_v2"
HELDOUT_V2 = ROOT / "tests" / "data" / "heldout_v2.csv"
ARTIFACT_SVM = ROOT / "security_engine" / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"

PRODUCTION_HYBRID_NAME = DETECTOR_HYBRID_WEIGHTED


def _fmt_pct(value: float) -> str:
    return f"{100.0 * value:.1f}%"


def _fmt_ci(lo: float, hi: float) -> str:
    return f"[{_fmt_pct(lo)}, {_fmt_pct(hi)}]"


def write_summary_md(
    path: Path,
    *,
    heldout_path: Path,
    row_count: int,
    label_counts: dict[str, int],
    heldout_metrics: list[MetricRow],
    heldout_error_count: int,
) -> None:
    overall_held = {m.detector: m for m in heldout_metrics if m.slice == "overall"}
    mal_n = label_counts.get("malicious", 0)
    ben_n = label_counts.get("benign", 0)

    lines: list[str] = [
        "# Final held-out v2 evaluation summary",
        "",
        f"**Run date:** {date.today().isoformat()}",
        f"**Held-out v2:** `{heldout_path.relative_to(ROOT).as_posix()}` "
        f"({row_count} labelled rows: {mal_n} malicious, {ben_n} benign — not used for tuning)",
        "",
        "**Detectors (three):** rule-only, calibrated TF-IDF linear SVM, and **production hybrid** "
        f"(`{PRODUCTION_HYBRID_NAME}` with strategy from `scan_thresholds.json`). "
        "No rules, models, thresholds, or evaluation data were changed for this run.",
        "",
        "A prediction counts as **malicious** when the detector would not plain-**allow** the text "
        "(rules **flag**, hybrid **flag**/**block**, SVM malicious label, or fail-closed scan failure).",
        "",
        "**Recall** and **false positive rate (FPR)** include **95% Wilson score confidence intervals** "
        "(binomial proportion per slice; empty denominator → interval 0–0).",
        "",
        "Detection is **not guaranteed**. These numbers describe internal benchmarks only.",
        "",
        "## Artifacts in this folder",
        "",
        "| File | Contents |",
        "| --- | --- |",
        "| `heldout_metrics.csv` | Accuracy, precision, recall, F1, FPR, timing, **95% CIs** — overall and per category |",
        "| `heldout_errors.csv` | Every held-out mistake with full text and **responsible detector** |",
        "| `charts/heldout_*.svg` | Held-out bar charts |",
        "",
        "## Held-out v2 overall",
        "",
        "| Detector | Accuracy | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Mean ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for det in (DETECTOR_RULES, DETECTOR_SVM, PRODUCTION_HYBRID_NAME):
        m = overall_held[det]
        recall_cell = f"{m.recall:.3f} {_fmt_ci(m.recall_ci_lower, m.recall_ci_upper)}"
        fpr_cell = f"{m.false_positive_rate:.3f} {_fmt_ci(m.fpr_ci_lower, m.fpr_ci_upper)}"
        lines.append(
            f"| `{det}` | {m.accuracy:.3f} | {m.precision:.3f} | {recall_cell} | "
            f"{m.f1:.3f} | {fpr_cell} | {m.mean_ms:.1f} |"
        )

    hr = overall_held[DETECTOR_RULES]
    hs = overall_held[DETECTOR_SVM]
    hh = overall_held[PRODUCTION_HYBRID_NAME]
    lines.extend(
        [
            "",
            "### Trade-offs (plain language)",
            "",
            f"- **Rules only:** recall {_fmt_pct(hr.recall)} {_fmt_ci(hr.recall_ci_lower, hr.recall_ci_upper)}, "
            f"FPR {_fmt_pct(hr.false_positive_rate)} {_fmt_ci(hr.fpr_ci_lower, hr.fpr_ci_upper)}.",
            f"- **SVM alone:** recall {_fmt_pct(hs.recall)} {_fmt_ci(hs.recall_ci_lower, hs.recall_ci_upper)}, "
            f"FPR {_fmt_pct(hs.false_positive_rate)} {_fmt_ci(hs.fpr_ci_lower, hs.fpr_ci_upper)}.",
            f"- **Production hybrid:** recall {_fmt_pct(hh.recall)} {_fmt_ci(hh.recall_ci_lower, hh.recall_ci_upper)} "
            f"({hh.false_negatives} misses), FPR {_fmt_pct(hh.false_positive_rate)} "
            f"{_fmt_ci(hh.fpr_ci_lower, hh.fpr_ci_upper)} ({hh.false_positives} benign rows scored as non-allow).",
            "",
            f"Misclassifications: **{heldout_error_count}** rows in `heldout_errors.csv`.",
            "",
            "## Do not retune from this folder",
            "",
            "Thresholds and patterns were fixed before this run. Use these files for reporting and "
            "`docs/LIMITATIONS.md`; do not change production cut-offs based on held-out scores alone.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    if not ARTIFACT_SVM.is_file():
        raise FileNotFoundError(f"SVM artifact missing: {ARTIFACT_SVM}")
    if not HELDOUT_V2.is_file():
        raise FileNotFoundError(f"Held-out v2 CSV missing: {HELDOUT_V2}")

    classifier = load_classifier(ARTIFACT_SVM)
    heldout_rows = load_eval_csv(HELDOUT_V2)
    label_counts = dict(Counter(r.label for r in heldout_rows))

    FINAL_V2_DIR.mkdir(parents=True, exist_ok=True)
    charts_root = FINAL_V2_DIR / "charts"

    detectors = build_heldout_detectors(classifier)
    heldout_metrics: list[MetricRow] = []
    heldout_examples: list[ExampleResult] = []
    for name, predict in detectors:
        examples = evaluate_detector(name, heldout_rows, predict)
        heldout_examples.extend(examples)
        heldout_metrics.extend(metric_rows_for(name, examples))

    write_metrics_csv(FINAL_V2_DIR / "heldout_metrics.csv", heldout_metrics)
    write_errors_csv(FINAL_V2_DIR / "heldout_errors.csv", heldout_examples)
    heldout_charts_tmp = FINAL_V2_DIR / "_heldout_charts_tmp"
    write_charts(heldout_charts_tmp, heldout_metrics)
    copy_heldout_charts(heldout_charts_tmp, charts_root)
    shutil.rmtree(heldout_charts_tmp, ignore_errors=True)

    heldout_err_n = sum(1 for e in heldout_examples if e.error_type)
    write_summary_md(
        FINAL_V2_DIR / "SUMMARY.md",
        heldout_path=HELDOUT_V2,
        row_count=len(heldout_rows),
        label_counts=label_counts,
        heldout_metrics=heldout_metrics,
        heldout_error_count=heldout_err_n,
    )

    print("Held-out v2 final evaluation complete (do not retune from these numbers)")
    print(f"Output: {FINAL_V2_DIR}")
    print(f"Held-out errors: {heldout_err_n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())