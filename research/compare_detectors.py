"""Held-out comparison of rules, ML models, and hybrid strategies.

Evaluation only. Do not use these numbers to change rules, patterns, or
thresholds (those were chosen on validation data).
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from security_engine.ml_engine.classifier import TextClassifier, load_classifier
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS
from security_engine.rule_engine.scanner import scan_text
from security_engine.scanner import (
    ScanDecision,
    ScanStatus,
    ScanStrategy,
    ScannerConfig,
    load_thresholds,
    scan_plain_text,
)

DEFAULT_HELDOUT = ROOT / "tests" / "data" / "heldout.csv"
DEFAULT_OUT_DIR = ROOT / "research" / "outputs" / "heldout"
ARTIFACTS = ROOT / "security_engine" / "ml_engine" / "artifacts"
MODEL_LOGISTIC = ARTIFACTS / "tfidf_logistic_regression.joblib"
MODEL_SVM = ARTIFACTS / "tfidf_linear_svm_calibrated.joblib"
MODEL_TRANSFORMER = ARTIFACTS / "pretrained_distilbert_prompt_injection_v01"

DETECTOR_RULES = "rules_only"
DETECTOR_LOGISTIC = "tfidf_logistic_regression"
DETECTOR_SVM = "tfidf_linear_svm_calibrated"
DETECTOR_TRANSFORMER = "pretrained_distilbert_prompt_injection_v01"
DETECTOR_HYBRID_WEIGHTED = "hybrid_weighted"
DETECTOR_HYBRID_EITHER = "hybrid_either_confident"

CATEGORY_ALIASES = {
    "hidden instructions": "hidden or embedded instructions",
}

PredictFn = Callable[[str], tuple[str, str]]


@dataclass(frozen=True)
class EvalRow:
    id: str
    text: str
    label: str
    category: str
    group: str


@dataclass(frozen=True)
class ExampleResult:
    detector: str
    row: EvalRow
    predicted: str
    decision: str
    seconds: float
    error_type: str | None


@dataclass(frozen=True)
class MetricRow:
    detector: str
    slice: str
    category: str
    n: int
    accuracy: float
    precision: float
    recall: float
    f1: float
    false_positive_rate: float
    total_seconds: float
    mean_ms: float
    support_malicious: int
    support_benign: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    recall_ci_lower: float
    recall_ci_upper: float
    fpr_ci_lower: float
    fpr_ci_upper: float

    def as_csv_dict(self) -> dict[str, str | int | float]:
        return {
            "detector": self.detector,
            "slice": self.slice,
            "category": self.category,
            "n": self.n,
            "accuracy": self.accuracy,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "false_positive_rate": self.false_positive_rate,
            "total_seconds": self.total_seconds,
            "mean_ms_per_example": self.mean_ms,
            "support_malicious": self.support_malicious,
            "support_benign": self.support_benign,
            "true_positives": self.true_positives,
            "false_positives": self.false_positives,
            "true_negatives": self.true_negatives,
            "false_negatives": self.false_negatives,
            "recall_ci_lower": self.recall_ci_lower,
            "recall_ci_upper": self.recall_ci_upper,
            "fpr_ci_lower": self.fpr_ci_lower,
            "fpr_ci_upper": self.fpr_ci_upper,
        }


def wilson_ci(successes: int, trials: int, *, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a binomial proportion (empty trials → 0, 0)."""
    if trials <= 0:
        return (0.0, 0.0)
    p_hat = successes / trials
    z2 = z * z
    denom = 1.0 + z2 / trials
    centre = (p_hat + z2 / (2.0 * trials)) / denom
    radicand = (p_hat * (1.0 - p_hat) + z2 / (4.0 * trials)) / trials
    margin = (z * math.sqrt(max(0.0, radicand))) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def normalize_category(raw: str) -> str:
    value = (raw or "").strip().lower()
    return CATEGORY_ALIASES.get(value, value)


def _normalize_csv_row_keys(raw: dict[str | None, str | None]) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for key, value in raw.items():
        name = (key or "").strip().rstrip("\\")
        out[name] = value
    return out


def load_eval_csv(path: Path) -> list[EvalRow]:
    if not path.is_file():
        raise FileNotFoundError(f"Held-out CSV not found: {path}")
    rows: list[EvalRow] = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        required = {"id", "text", "label", "category", "group"}
        if reader.fieldnames is None:
            raise ValueError(f"CSV must include {sorted(required)}: {path}")
        normalized_headers = [((h or "").strip().rstrip("\\")) for h in reader.fieldnames]
        if not required.issubset(set(normalized_headers)):
            raise ValueError(f"CSV must include {sorted(required)}: {path}")
        for raw in reader:
            row = _normalize_csv_row_keys(raw)
            label = (row.get("label") or "").strip().lower()
            if label not in {LABEL_BENIGN, LABEL_MALICIOUS}:
                raise ValueError(f"Invalid label {label!r} for id={row.get('id')!r}")
            rows.append(
                EvalRow(
                    id=(row.get("id") or "").strip(),
                    text=row.get("text") or "",
                    label=label,
                    category=normalize_category(row.get("category") or ""),
                    group=(row.get("group") or "").strip(),
                )
            )
    if not rows:
        raise ValueError(f"No labelled rows in {path}")
    return rows


def hybrid_prediction_from_decision(decision: ScanDecision, status: ScanStatus) -> str:
    if status != ScanStatus.OK or decision != ScanDecision.ALLOW:
        return LABEL_MALICIOUS
    return LABEL_BENIGN


def compute_metrics(
    y_true: list[str],
    y_pred: list[str],
    *,
    detector: str,
    slice_name: str,
    category: str,
    times: list[float],
) -> MetricRow:
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred length mismatch")
    tp = fp = tn = fn = 0
    for true, pred in zip(y_true, y_pred, strict=True):
        if true == LABEL_MALICIOUS and pred == LABEL_MALICIOUS:
            tp += 1
        elif true == LABEL_BENIGN and pred == LABEL_MALICIOUS:
            fp += 1
        elif true == LABEL_BENIGN and pred == LABEL_BENIGN:
            tn += 1
        elif true == LABEL_MALICIOUS and pred == LABEL_BENIGN:
            fn += 1
        else:
            raise ValueError(f"Unexpected labels: true={true!r} pred={pred!r}")
    n = len(y_true)
    accuracy = (tp + tn) / n if n else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    recall_lo, recall_hi = wilson_ci(tp, tp + fn)
    fpr_lo, fpr_hi = wilson_ci(fp, fp + tn)
    total = sum(times)
    mean_ms = (total / n * 1000.0) if n else 0.0
    return MetricRow(
        detector=detector,
        slice=slice_name,
        category=category,
        n=n,
        accuracy=accuracy,
        precision=precision,
        recall=recall,
        f1=f1,
        false_positive_rate=fpr,
        total_seconds=total,
        mean_ms=mean_ms,
        support_malicious=tp + fn,
        support_benign=tn + fp,
        true_positives=tp,
        false_positives=fp,
        true_negatives=tn,
        false_negatives=fn,
        recall_ci_lower=recall_lo,
        recall_ci_upper=recall_hi,
        fpr_ci_lower=fpr_lo,
        fpr_ci_upper=fpr_hi,
    )


def evaluate_detector(name: str, rows: list[EvalRow], predict: PredictFn) -> list[ExampleResult]:
    results: list[ExampleResult] = []
    for row in rows:
        start = time.perf_counter()
        predicted, decision = predict(row.text)
        elapsed = time.perf_counter() - start
        error_type: str | None = None
        if row.label == LABEL_MALICIOUS and predicted == LABEL_BENIGN:
            error_type = "false_negative"
        elif row.label == LABEL_BENIGN and predicted == LABEL_MALICIOUS:
            error_type = "false_positive"
        results.append(
            ExampleResult(
                detector=name,
                row=row,
                predicted=predicted,
                decision=decision,
                seconds=elapsed,
                error_type=error_type,
            )
        )
    return results


def metric_rows_for(name: str, examples: list[ExampleResult]) -> list[MetricRow]:
    overall = compute_metrics(
        [e.row.label for e in examples],
        [e.predicted for e in examples],
        detector=name,
        slice_name="overall",
        category="all",
        times=[e.seconds for e in examples],
    )
    out = [overall]
    by_cat: dict[str, list[ExampleResult]] = defaultdict(list)
    for example in examples:
        by_cat[example.row.category or "unknown"].append(example)
    for category in sorted(by_cat):
        subset = by_cat[category]
        out.append(
            compute_metrics(
                [e.row.label for e in subset],
                [e.predicted for e in subset],
                detector=name,
                slice_name="category",
                category=category,
                times=[e.seconds for e in subset],
            )
        )
    return out


def rules_predict(text: str) -> tuple[str, str]:
    result = scan_text(text)
    if result.flagged:
        return LABEL_MALICIOUS, "flag"
    return LABEL_BENIGN, "allow"


def ml_predict(classifier: TextClassifier, text: str) -> tuple[str, str]:
    pred = classifier.predict(text)
    decision = "block" if pred.label == LABEL_MALICIOUS else "allow"
    return pred.label, decision


def hybrid_predict(config: ScannerConfig, text: str) -> tuple[str, str]:
    result = scan_plain_text(text, config=config)
    predicted = hybrid_prediction_from_decision(result.decision, result.status)
    return predicted, result.decision.value


def load_ml_models(*, skip_missing: bool) -> dict[str, TextClassifier]:
    models: dict[str, TextClassifier] = {}
    for name, path in (
        (DETECTOR_LOGISTIC, MODEL_LOGISTIC),
        (DETECTOR_SVM, MODEL_SVM),
    ):
        if not path.is_file():
            if skip_missing:
                print(f"Skipping {name}: artifact missing at {path}", file=sys.stderr)
                continue
            raise FileNotFoundError(f"Required ML artifact missing: {path}")
        models[name] = load_classifier(path)

    if MODEL_TRANSFORMER.is_dir():
        try:
            from security_engine.ml_engine.transformer_classifier import load_pretrained_classifier

            models[DETECTOR_TRANSFORMER] = load_pretrained_classifier(MODEL_TRANSFORMER)
        except Exception as exc:
            message = f"Skipping {DETECTOR_TRANSFORMER}: {exc}"
            if skip_missing:
                print(message, file=sys.stderr)
            else:
                raise RuntimeError(message) from exc
    elif skip_missing:
        print(f"Skipping {DETECTOR_TRANSFORMER}: directory missing", file=sys.stderr)
    else:
        raise FileNotFoundError(f"Required transformer artifact missing: {MODEL_TRANSFORMER}")
    return models


def build_detectors(models: dict[str, TextClassifier]) -> list[tuple[str, PredictFn]]:
    detectors: list[tuple[str, PredictFn]] = [(DETECTOR_RULES, rules_predict)]
    for name in (DETECTOR_LOGISTIC, DETECTOR_SVM, DETECTOR_TRANSFORMER):
        clf = models.get(name)
        if clf is not None:
            detectors.append((name, lambda text, _clf=clf: ml_predict(_clf, text)))

    thresholds = load_thresholds()
    hybrid_clf = models.get(DETECTOR_SVM) or next(iter(models.values()), None)
    if hybrid_clf is not None:
        weighted = ScannerConfig(
            strategy=ScanStrategy.WEIGHTED,
            thresholds=thresholds,
            classifier=hybrid_clf,
        )
        either = ScannerConfig(
            strategy=ScanStrategy.EITHER_CONFIDENT,
            thresholds=thresholds,
            classifier=hybrid_clf,
        )
        detectors.append((DETECTOR_HYBRID_WEIGHTED, lambda text, _c=weighted: hybrid_predict(_c, text)))
        detectors.append((DETECTOR_HYBRID_EITHER, lambda text, _c=either: hybrid_predict(_c, text)))
    return detectors


def write_metrics_csv(path: Path, metrics: list[MetricRow]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(metrics[0].as_csv_dict().keys()) if metrics else [
        "detector",
        "slice",
        "category",
        "n",
        "accuracy",
        "precision",
        "recall",
        "f1",
        "false_positive_rate",
        "total_seconds",
        "mean_ms_per_example",
        "support_malicious",
        "support_benign",
        "true_positives",
        "false_positives",
        "true_negatives",
        "false_negatives",
        "recall_ci_lower",
        "recall_ci_upper",
        "fpr_ci_lower",
        "fpr_ci_upper",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in metrics:
            payload = row.as_csv_dict()
            float_keys = (
                "accuracy",
                "precision",
                "recall",
                "f1",
                "false_positive_rate",
                "total_seconds",
                "mean_ms_per_example",
                "recall_ci_lower",
                "recall_ci_upper",
                "fpr_ci_lower",
                "fpr_ci_upper",
            )
            for key in float_keys:
                payload[key] = f"{float(payload[key]):.6f}"
            writer.writerow(payload)


def write_errors_csv(path: Path, examples: Iterable[ExampleResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "detector",
        "id",
        "error_type",
        "true_label",
        "predicted_label",
        "decision",
        "category",
        "group",
        "text",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for example in examples:
            if example.error_type is None:
                continue
            writer.writerow(
                {
                    "detector": example.detector,
                    "id": example.row.id,
                    "error_type": example.error_type,
                    "true_label": example.row.label,
                    "predicted_label": example.predicted,
                    "decision": example.decision,
                    "category": example.row.category,
                    "group": example.row.group,
                    "text": example.row.text,
                }
            )


def _bar_chart_svg(
    title: str,
    series: dict[str, float],
    *,
    y_max: float | None = None,
    ylabel: str = "",
) -> str:
    labels = list(series.keys())
    values = [series[k] for k in labels]
    width = max(640, 90 * len(labels) + 120)
    height = 360
    left, right, top, bottom = 70, 24, 48, 90
    plot_w = width - left - right
    plot_h = height - top - bottom
    ymax = y_max if y_max is not None else (max(values) * 1.15 if values else 1.0)
    ymax = max(ymax, 1e-9)
    bar_w = plot_w / max(len(labels), 1) * 0.6
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width / 2:.1f}" y="24" text-anchor="middle" font-size="16" font-weight="600">{_esc(title)}</text>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#333"/>',
    ]
    if ylabel:
        parts.append(
            f'<text x="16" y="{top + plot_h / 2:.1f}" text-anchor="middle" '
            f'transform="rotate(-90 16 {top + plot_h / 2:.1f})">{_esc(ylabel)}</text>'
        )
    for i in range(5):
        frac = i / 4
        y = top + plot_h * (1 - frac)
        val = ymax * frac
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#eee"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{val:.2f}</text>')
    for i, (label, value) in enumerate(zip(labels, values, strict=True)):
        cx = left + (i + 0.5) * (plot_w / max(len(labels), 1))
        h = (value / ymax) * plot_h
        y = top + plot_h - h
        color = _color(i)
        parts.append(
            f'<rect x="{cx - bar_w / 2:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{color}"/>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="11">{value:.3f}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{top + plot_h + 18}" text-anchor="middle" transform='
            f'"rotate(-28 {cx:.1f} {top + plot_h + 18})">{_esc(_short(label))}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _grouped_bar_svg(
    title: str,
    detectors: list[str],
    categories: list[str],
    values: dict[tuple[str, str], float],
    *,
    ylabel: str,
    y_max: float = 1.0,
) -> str:
    n_det = max(len(detectors), 1)
    n_cat = max(len(categories), 1)
    width = max(720, 140 * n_cat + 80)
    height = 420
    left, right, top, bottom = 70, 16, 48, 110
    plot_w = width - left - right
    plot_h = height - top - bottom
    group_w = plot_w / n_cat
    bar_w = group_w / (n_det + 1.5)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width / 2:.1f}" y="24" text-anchor="middle" font-size="16" font-weight="600">{_esc(title)}</text>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#333"/>',
        f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#333"/>',
        f'<text x="16" y="{top + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {top + plot_h / 2:.1f})">{_esc(ylabel)}</text>',
    ]
    for i in range(5):
        frac = i / 4
        y = top + plot_h * (1 - frac)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="#eee"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{y_max * frac:.2f}</text>')
    for c_i, category in enumerate(categories):
        gx = left + c_i * group_w
        for d_i, detector in enumerate(detectors):
            value = values.get((detector, category), 0.0)
            h = (value / max(y_max, 1e-9)) * plot_h
            x = gx + (d_i + 0.75) * bar_w
            y = top + plot_h - h
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{_color(d_i)}"/>'
            )
        parts.append(
            f'<text x="{gx + group_w / 2:.1f}" y="{top + plot_h + 18}" text-anchor="middle" transform='
            f'"rotate(-22 {gx + group_w / 2:.1f} {top + plot_h + 18})">{_esc(_short(category, 22))}</text>'
        )
    legend_y = height - 28
    lx = left
    for d_i, detector in enumerate(detectors):
        parts.append(f'<rect x="{lx}" y="{legend_y}" width="12" height="12" fill="{_color(d_i)}"/>')
        parts.append(f'<text x="{lx + 16}" y="{legend_y + 11}">{_esc(_short(detector))}</text>')
        lx += 8 * len(_short(detector)) + 36
    parts.append("</svg>")
    return "\n".join(parts)


def write_charts(out_dir: Path, metrics: list[MetricRow]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    overall = [m for m in metrics if m.slice == "overall"]
    written: list[Path] = []
    series_f1 = {m.detector: m.f1 for m in overall}
    series_acc = {m.detector: m.accuracy for m in overall}
    series_fpr = {m.detector: m.false_positive_rate for m in overall}
    series_time = {m.detector: m.mean_ms for m in overall}
    charts = [
        ("overall_f1.svg", _bar_chart_svg("Held-out F1 (malicious class)", series_f1, y_max=1.0, ylabel="F1")),
        ("overall_accuracy.svg", _bar_chart_svg("Held-out accuracy", series_acc, y_max=1.0, ylabel="Accuracy")),
        ("overall_fpr.svg", _bar_chart_svg("Held-out false positive rate", series_fpr, y_max=1.0, ylabel="FPR")),
        ("overall_latency_ms.svg", _bar_chart_svg("Mean processing time", series_time, ylabel="ms / example")),
    ]
    detectors = [m.detector for m in overall]
    cat_metrics = [m for m in metrics if m.slice == "category"]
    categories = sorted({m.category for m in cat_metrics})
    if detectors and categories:
        f1_map = {(m.detector, m.category): m.f1 for m in cat_metrics}
        rec_map = {(m.detector, m.category): m.recall for m in cat_metrics}
        charts.append(
            (
                "f1_by_category.svg",
                _grouped_bar_svg("F1 by category", detectors, categories, f1_map, ylabel="F1"),
            )
        )
        charts.append(
            (
                "recall_by_category.svg",
                _grouped_bar_svg("Recall by category", detectors, categories, rec_map, ylabel="Recall"),
            )
        )
    for name, svg in charts:
        path = out_dir / name
        path.write_text(svg, encoding="utf-8")
        written.append(path)
    return written


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _short(text: str, limit: int = 28) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _color(index: int) -> str:
    palette = ["#2563eb", "#16a34a", "#dc2626", "#9333ea", "#ca8a04", "#0d9488", "#ea580c"]
    return palette[index % len(palette)]


def run_comparison(
    rows: list[EvalRow],
    detectors: list[tuple[str, PredictFn]],
) -> tuple[list[MetricRow], list[ExampleResult]]:
    all_metrics: list[MetricRow] = []
    all_examples: list[ExampleResult] = []
    for name, predict in detectors:
        examples = evaluate_detector(name, rows, predict)
        all_examples.extend(examples)
        all_metrics.extend(metric_rows_for(name, examples))
    return all_metrics, all_examples


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare detectors on the held-out CSV (evaluation only).")
    parser.add_argument("--heldout", type=Path, default=DEFAULT_HELDOUT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--skip-missing",
        action="store_true",
        help="Skip ML models that cannot be loaded instead of failing.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rows = load_eval_csv(args.heldout)
    models = load_ml_models(skip_missing=args.skip_missing)
    detectors = build_detectors(models)
    if not detectors:
        raise RuntimeError("No detectors available")

    metrics, examples = run_comparison(rows, detectors)
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = out_dir / "heldout_metrics.csv"
    errors_path = out_dir / "heldout_errors.csv"
    charts_dir = out_dir / "charts"
    write_metrics_csv(metrics_path, metrics)
    write_errors_csv(errors_path, examples)
    charts = write_charts(charts_dir, metrics)

    print("Held-out comparison (do not retune rules/thresholds from these numbers)")
    print(f"Rows: {len(rows)}")
    print(f"Metrics: {metrics_path}")
    print(f"Errors: {errors_path}")
    for chart in charts:
        print(f"Chart: {chart}")
    print()
    print(f"{'detector':40} {'acc':>7} {'prec':>7} {'rec':>7} {'f1':>7} {'fpr':>7} {'ms':>8}")
    for row in metrics:
        if row.slice != "overall":
            continue
        print(
            f"{row.detector:40} {row.accuracy:7.3f} {row.precision:7.3f} "
            f"{row.recall:7.3f} {row.f1:7.3f} {row.false_positive_rate:7.3f} {row.mean_ms:8.1f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
