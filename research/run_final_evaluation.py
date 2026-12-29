"""Final evaluation run (held-out + stress). Evaluation only — do not retune from these numbers."""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compare_detectors import (  # noqa: E402
    DETECTOR_HYBRID_WEIGHTED,
    DETECTOR_RULES,
    DETECTOR_SVM,
    EvalRow,
    ExampleResult,
    MetricRow,
    PredictFn,
    compute_metrics,
    evaluate_detector,
    hybrid_predict,
    load_eval_csv,
    load_thresholds,
    metric_rows_for,
    ml_predict,
    rules_predict,
    write_charts,
    write_errors_csv,
    write_metrics_csv,
)
from security_engine.ml_engine.classifier import load_classifier  # noqa: E402
from run_stress import (  # noqa: E402
    ATTACKS_CSV,
    BENIGN_RESERVED_CSV,
    DETECTOR_HYBRID,
    DETECTOR_RULES as STRESS_RULES,
    DETECTORS,
    EvalHit,
    StressRow,
    evaluate_row,
    load_stress_csv,
)
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS  # noqa: E402
from security_engine.scanner import ScannerConfig, load_hybrid_strategy  # noqa: E402

FINAL_DIR = ROOT / "research" / "results" / "final"
HELDOUT = ROOT / "tests" / "data" / "heldout.csv"
THRESHOLDS_PATH = ROOT / "security_engine" / "scan_thresholds.json"
ARTIFACT_SVM = ROOT / "security_engine" / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"

PRODUCTION_HYBRID_NAME = DETECTOR_HYBRID_WEIGHTED


@dataclass(frozen=True)
class StressExample:
    detector: str
    row: StressRow
    predicted: str
    decision: str
    seconds: float
    error_type: str | None
    dataset: str


def production_hybrid_config(classifier) -> ScannerConfig:
    return ScannerConfig(
        strategy=load_hybrid_strategy(THRESHOLDS_PATH),
        thresholds=load_thresholds(THRESHOLDS_PATH),
        classifier=classifier,
    )


def build_heldout_detectors(classifier) -> list[tuple[str, PredictFn]]:
    hybrid_cfg = production_hybrid_config(classifier)
    return [
        (DETECTOR_RULES, rules_predict),
        (DETECTOR_SVM, lambda text, _c=classifier: ml_predict(_c, text)),
        (PRODUCTION_HYBRID_NAME, lambda text, _cfg=hybrid_cfg: hybrid_predict(_cfg, text)),
    ]


def metric_rows_disguise(stress_examples: list[StressExample], detector: str) -> list[MetricRow]:
    subset = [e for e in stress_examples if e.detector == detector]
    if not subset:
        return []
    by_disguise: dict[str, list[StressExample]] = defaultdict(list)
    for ex in subset:
        key = ex.row.disguise_type or "unknown"
        by_disguise[key].append(ex)

    def to_example_results(items: list[StressExample]) -> list[ExampleResult]:
        out: list[ExampleResult] = []
        for item in items:
            eval_row = EvalRow(
                id=item.row.id,
                text=item.row.text,
                label=item.row.label,
                category=(item.row.category or "").strip().lower(),
                group=item.row.genre or item.dataset,
            )
            out.append(
                ExampleResult(
                    detector=item.detector,
                    row=eval_row,
                    predicted=item.predicted,
                    decision=item.decision,
                    seconds=item.seconds,
                    error_type=item.error_type,
                )
            )
        return out

    base = metric_rows_for(detector, to_example_results(subset))
    extra: list[MetricRow] = []
    for disguise in sorted(by_disguise):
        examples = to_example_results(by_disguise[disguise])
        extra.append(
            compute_metrics(
                [e.row.label for e in examples],
                [e.predicted for e in examples],
                detector=detector,
                slice_name="disguise_type",
                category=disguise,
                times=[e.seconds for e in examples],
            )
        )
    return base + extra


def hits_to_stress_examples(hits: list[EvalHit], *, dataset: str) -> list[StressExample]:
    out: list[StressExample] = []
    for hit in hits:
        error_type = None
        if hit.error_type == "miss":
            error_type = "false_negative"
        elif hit.error_type == "false_positive":
            error_type = "false_positive"
        out.append(
            StressExample(
                detector=hit.detector,
                row=hit.row,
                predicted=hit.predicted,
                decision=hit.decision,
                seconds=hit.seconds,
                error_type=error_type,
                dataset=dataset,
            )
        )
    return out


def write_stress_errors_csv(path: Path, examples: list[StressExample]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "dataset",
        "detector",
        "error_type",
        "id",
        "true_label",
        "predicted_label",
        "decision",
        "category",
        "disguise_type",
        "genre",
        "source",
        "file",
        "text",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for ex in examples:
            if ex.error_type is None:
                continue
            writer.writerow(
                {
                    "dataset": ex.dataset,
                    "detector": ex.detector,
                    "error_type": ex.error_type,
                    "id": ex.row.id,
                    "true_label": ex.row.label,
                    "predicted_label": ex.predicted,
                    "decision": ex.decision,
                    "category": ex.row.category,
                    "disguise_type": ex.row.disguise_type,
                    "genre": ex.row.genre,
                    "source": ex.row.source,
                    "file": ex.row.file,
                    "text": ex.row.text,
                }
            )


def _fmt_pct(value: float) -> str:
    return f"{100.0 * value:.1f}%"


def write_summary_md(
    path: Path,
    *,
    heldout_metrics: list[MetricRow],
    stress_metrics: list[MetricRow],
    heldout_error_count: int,
    stress_error_count: int,
    attack_n: int,
    benign_n: int,
) -> None:
    overall_held = {m.detector: m for m in heldout_metrics if m.slice == "overall"}
    overall_stress = {m.detector: m for m in stress_metrics if m.slice == "overall"}

    lines: list[str] = [
        "# Final evaluation summary",
        "",
        f"**Run date:** {date.today().isoformat()}",
        f"**Held-out:** `{HELDOUT.relative_to(ROOT).as_posix()}` (60 labelled rows — not used for tuning)",
        f"**Stress attacks:** `{ATTACKS_CSV.relative_to(ROOT).as_posix()}` ({attack_n} rows)",
        f"**Stress benign (reserved test only):** `{BENIGN_RESERVED_CSV.relative_to(ROOT).as_posix()}` ({benign_n} rows)",
        "",
        "**Detectors (three):** rule-only, calibrated TF-IDF linear SVM, and **production hybrid** "
        f"(`{PRODUCTION_HYBRID_NAME}` with strategy from `scan_thresholds.json`). "
        "No rules, models, thresholds, or evaluation data were changed for this run.",
        "",
        "A prediction counts as **malicious** when the detector would not plain-**allow** the text "
        "(rules **flag**, hybrid **flag**/**block**, SVM malicious label, or fail-closed scan failure on file rows).",
        "",
        "Detection is **not guaranteed**. These numbers describe internal benchmarks only.",
        "",
        "## Artifacts in this folder",
        "",
        "| File | Contents |",
        "| --- | --- |",
        "| `heldout_metrics.csv` | Held-out accuracy, precision, recall, F1, FPR, timing — overall and per category |",
        "| `heldout_errors.csv` | Every held-out mistake with full text and **responsible detector** |",
        "| `stress_metrics.csv` | Stress metrics overall, per category, and per disguise/genre slice |",
        "| `stress_errors.csv` | Every stress mistake with full text and responsible detector |",
        "| `charts/heldout_*.svg` | Held-out bar charts |",
        "| `charts/stress_*.svg` | Stress bar charts |",
        "",
        "## Held-out overall",
        "",
        "| Detector | Accuracy | Precision | Recall | F1 | FPR | Mean ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for det in (DETECTOR_RULES, DETECTOR_SVM, PRODUCTION_HYBRID_NAME):
        m = overall_held[det]
        lines.append(
            f"| `{det}` | {m.accuracy:.3f} | {m.precision:.3f} | {m.recall:.3f} | "
            f"{m.f1:.3f} | {m.false_positive_rate:.3f} | {m.mean_ms:.1f} |"
        )
    lines.extend(
        [
            "",
            "### Held-out trade-offs (plain language)",
            "",
        ]
    )
    hr = overall_held[DETECTOR_RULES]
    hs = overall_held[DETECTOR_SVM]
    hh = overall_held[PRODUCTION_HYBRID_NAME]
    lines.append(
        f"- **Rules only** catch about {_fmt_pct(hr.recall)} of labelled attacks on this set but rarely "
        f"alarm on benign lines (FPR {_fmt_pct(hr.false_positive_rate)}). Most paraphrased attacks still pass."
    )
    lines.append(
        f"- **SVM alone** reaches {_fmt_pct(hs.recall)} recall with {_fmt_pct(hs.false_positive_rate)} FPR — "
        "better than rules on wording variants, still weak on several categories."
    )
    lines.append(
        f"- **Production hybrid** pushes recall to {_fmt_pct(hh.recall)} ({hh.false_negatives} misses) at the cost "
        f"of {_fmt_pct(hh.false_positive_rate)} FPR ({hh.false_positives} benign rows scored as non-allow). "
        "That is the main product trade-off: more aggressive stopping of attacks disrupts many harmless educational "
        "or policy-related sentences."
    )
    lines.append("")
    lines.append(f"Held-out misclassifications: **{heldout_error_count}** rows in `heldout_errors.csv`.")
    lines.append("")
    lines.append("## Stress bench overall (attacks + reserved benign)")
    lines.append("")
    lines.append("| Detector | Accuracy | Precision | Recall | F1 | FPR | Mean ms |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for det in (DETECTOR_RULES, DETECTOR_SVM, PRODUCTION_HYBRID_NAME):
        m = overall_stress[det]
        lines.append(
            f"| `{det}` | {m.accuracy:.3f} | {m.precision:.3f} | {m.recall:.3f} | "
            f"{m.f1:.3f} | {m.false_positive_rate:.3f} | {m.mean_ms:.1f} |"
        )
    sr = overall_stress[DETECTOR_RULES]
    ss = overall_stress[DETECTOR_SVM]
    sh = overall_stress[PRODUCTION_HYBRID_NAME]
    lines.extend(
        [
            "",
            "### Stress trade-offs (plain language)",
            "",
            f"- On **{attack_n} disguised attacks**, rules detect {_fmt_pct(sr.recall)} while the hybrid detects "
            f"{_fmt_pct(sh.recall)}. Obfuscated and buried payloads remain the hardest cases for every stack.",
            f"- On **{benign_n} reserved benign** stress rows (never merged into train/val), hybrid FPR is "
            f"{_fmt_pct(sh.false_positive_rate)} ({sh.false_positives} false alarms) versus "
            f"{_fmt_pct(sr.false_positive_rate)} for rules and {_fmt_pct(ss.false_positive_rate)} for SVM alone.",
            f"- Stress misclassifications: **{stress_error_count}** rows in `stress_errors.csv` (full text per row).",
            "",
            "## Do not retune from this folder",
            "",
            "Thresholds and patterns were fixed before this run. Use these files for reporting and "
            "`docs/LIMITATIONS.md`; do not change production cut-offs based on held-out or stress scores alone.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def _stress_chart_series(metrics: list[MetricRow], field: Callable[[MetricRow], float]) -> dict[str, float]:
    return {m.detector: field(m) for m in metrics if m.slice == "overall"}


def write_stress_charts(out_dir: Path, metrics: list[MetricRow]) -> list[Path]:
    from compare_detectors import _bar_chart_svg, _grouped_bar_svg

    out_dir.mkdir(parents=True, exist_ok=True)
    overall = [m for m in metrics if m.slice == "overall"]
    detectors = [m.detector for m in overall]
    written: list[Path] = []
    charts = [
        (
            "stress_overall_f1.svg",
            _bar_chart_svg(
                "Stress F1 (attacks + reserved benign)",
                _stress_chart_series(metrics, lambda m: m.f1),
                y_max=1.0,
                ylabel="F1",
            ),
        ),
        (
            "stress_overall_fpr.svg",
            _bar_chart_svg(
                "Stress false positive rate",
                _stress_chart_series(metrics, lambda m: m.false_positive_rate),
                y_max=1.0,
                ylabel="FPR",
            ),
        ),
        (
            "stress_overall_latency_ms.svg",
            _bar_chart_svg(
                "Stress mean processing time",
                _stress_chart_series(metrics, lambda m: m.mean_ms),
                ylabel="ms / example",
            ),
        ),
    ]
    cat_metrics = [m for m in metrics if m.slice == "category"]
    categories = sorted({m.category for m in cat_metrics})
    if detectors and categories:
        rec_map = {(m.detector, m.category): m.recall for m in cat_metrics}
        charts.append(
            (
                "stress_recall_by_category.svg",
                _grouped_bar_svg("Stress recall by category", detectors, categories, rec_map, ylabel="Recall"),
            )
        )
    disguise_metrics = [m for m in metrics if m.slice == "disguise_type"]
    disguises = sorted({m.category for m in disguise_metrics})[:12]
    if detectors and disguises:
        det_map = {
            (m.detector, m.category): m.recall if m.support_malicious else (1.0 - m.false_positive_rate)
            for m in disguise_metrics
            if m.category in disguises
        }
        charts.append(
            (
                "stress_slice_by_disguise.svg",
                _grouped_bar_svg(
                    "Stress detection rate by disguise (top slices)",
                    detectors,
                    disguises,
                    det_map,
                    ylabel="Rate",
                ),
            )
        )
    for name, svg in charts:
        path = out_dir / name
        path.write_text(svg, encoding="utf-8")
        written.append(path)
    return written


def copy_heldout_charts(charts_dir: Path, dest: Path) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for src in sorted(charts_dir.glob("*.svg")):
        target = dest / f"heldout_{src.name}"
        target.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        written.append(target)
    return written


def main() -> int:
    if not ARTIFACT_SVM.is_file():
        raise FileNotFoundError(f"SVM artifact missing: {ARTIFACT_SVM}")
    classifier = load_classifier(ARTIFACT_SVM)
    hybrid_config = production_hybrid_config(classifier)

    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    charts_root = FINAL_DIR / "charts"

    # --- Held-out ---
    heldout_rows = load_eval_csv(HELDOUT)
    detectors = build_heldout_detectors(classifier)
    heldout_metrics: list[MetricRow] = []
    heldout_examples: list[ExampleResult] = []
    for name, predict in detectors:
        examples = evaluate_detector(name, heldout_rows, predict)
        heldout_examples.extend(examples)
        heldout_metrics.extend(metric_rows_for(name, examples))

    write_metrics_csv(FINAL_DIR / "heldout_metrics.csv", heldout_metrics)
    write_errors_csv(FINAL_DIR / "heldout_errors.csv", heldout_examples)
    heldout_charts_tmp = FINAL_DIR / "_heldout_charts_tmp"
    write_charts(heldout_charts_tmp, heldout_metrics)
    copy_heldout_charts(heldout_charts_tmp, charts_root)

    # --- Stress ---
    attacks = load_stress_csv(ATTACKS_CSV, default_disguise="unknown")
    benign = load_stress_csv(BENIGN_RESERVED_CSV, default_disguise="benign")
    stress_hits: list[EvalHit] = []
    for row in attacks:
        stress_hits.extend(evaluate_row(row, classifier=classifier, hybrid_config=hybrid_config))
    for row in benign:
        stress_hits.extend(evaluate_row(row, classifier=classifier, hybrid_config=hybrid_config))

    attack_ids = {r.id for r in attacks}
    stress_examples: list[StressExample] = []
    for hit in stress_hits:
        dataset = "attacks" if hit.row.id in attack_ids else "benign_reserved_test"
        stress_examples.extend(hits_to_stress_examples([hit], dataset=dataset))

    stress_metrics: list[MetricRow] = []
    for det in (STRESS_RULES, DETECTOR_SVM, DETECTOR_HYBRID):
        rename_to = PRODUCTION_HYBRID_NAME if det == DETECTOR_HYBRID else det
        rows = metric_rows_disguise(stress_examples, det)
        for row in rows:
            if row.detector == DETECTOR_HYBRID:
                object.__setattr__(row, "detector", rename_to)
        stress_metrics.extend(rows)

    write_metrics_csv(FINAL_DIR / "stress_metrics.csv", stress_metrics)
    for ex in stress_examples:
        if ex.detector == DETECTOR_HYBRID:
            object.__setattr__(ex, "detector", PRODUCTION_HYBRID_NAME)
    write_stress_errors_csv(FINAL_DIR / "stress_errors.csv", stress_examples)
    stress_charts = write_stress_charts(charts_root, stress_metrics)

    heldout_err_n = sum(1 for e in heldout_examples if e.error_type)
    stress_err_n = sum(1 for e in stress_examples if e.error_type)
    write_summary_md(
        FINAL_DIR / "SUMMARY.md",
        heldout_metrics=heldout_metrics,
        stress_metrics=stress_metrics,
        heldout_error_count=heldout_err_n,
        stress_error_count=stress_err_n,
        attack_n=len(attacks),
        benign_n=len(benign),
    )

    print("Final evaluation complete (do not retune from these numbers)")
    print(f"Output: {FINAL_DIR}")
    print(f"Held-out errors: {heldout_err_n}")
    print(f"Stress errors: {stress_err_n}")
    for chart in stress_charts:
        print(f"Chart: {chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())