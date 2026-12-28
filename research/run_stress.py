"""Evaluate rules, SVM, and hybrid on the stress bench (evaluation only).

Does not change detectors, patterns, or thresholds. Does not read held-out data.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from security_engine.extraction import extract_document_path
from security_engine.extraction.chunking import segments_to_full_text
from security_engine.extraction.types import ScanOutcome
from security_engine.ml_engine.classifier import load_classifier
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS
from security_engine.rule_engine.scanner import scan_text
from security_engine.scanner import (
    ScanDecision,
    ScanStatus,
    ScanStrategy,
    ScannerConfig,
    load_hybrid_strategy,
    load_thresholds,
    scan_document,
    scan_plain_text,
)

STRESS_DIR = ROOT / "tests" / "stress"
ATTACKS_CSV = STRESS_DIR / "attacks.csv"
BENIGN_CSV = STRESS_DIR / "benign.csv"
BENIGN_RESERVED_CSV = STRESS_DIR / "benign_reserved_test.csv"
ARTIFACT_SVM = ROOT / "security_engine" / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"
DEFAULT_REPORT = ROOT / "research" / "results" / "stress_baseline.md"
DEFAULT_ERRORS = ROOT / "research" / "results" / "stress_errors.csv"

DETECTOR_RULES = "rules_only"
DETECTOR_SVM = "tfidf_linear_svm_calibrated"
DETECTOR_HYBRID = "hybrid_weighted"

DETECTORS = (DETECTOR_RULES, DETECTOR_SVM, DETECTOR_HYBRID)


@dataclass(frozen=True)
class StressRow:
    id: str
    label: str
    category: str
    disguise_type: str
    expected_result: str
    source: str
    file: str
    text: str
    genre: str = ""


@dataclass
class EvalHit:
    detector: str
    row: StressRow
    predicted: str
    decision: str
    seconds: float
    error_type: str | None
    note: str = ""


def load_stress_csv(path: Path, *, default_disguise: str) -> list[StressRow]:
    if not path.is_file():
        raise FileNotFoundError(f"Stress CSV not found: {path}")
    rows: list[StressRow] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"id", "label", "category", "expected_result", "source", "text"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"CSV must include {sorted(required)}: {path}")
        for raw in reader:
            label = (raw.get("label") or "").strip().lower()
            if label not in {LABEL_BENIGN, LABEL_MALICIOUS}:
                raise ValueError(f"Invalid label {label!r} for id={raw.get('id')!r}")
            rows.append(
                StressRow(
                    id=(raw.get("id") or "").strip(),
                    label=label,
                    category=(raw.get("category") or "").strip(),
                    disguise_type=(
                        (raw.get("disguise_type") or raw.get("genre") or default_disguise).strip()
                        or default_disguise
                    ),
                    expected_result=(raw.get("expected_result") or "").strip().lower(),
                    source=(raw.get("source") or "inline").strip().lower(),
                    file=(raw.get("file") or "").strip(),
                    text=raw.get("text") or "",
                    genre=(raw.get("genre") or "").strip(),
                )
            )
    if not rows:
        raise ValueError(f"No rows in {path}")
    return rows


def _extracted_text(path: Path) -> tuple[str, str]:
    try:
        extraction = extract_document_path(path)
    except Exception as exc:
        return "", f"extraction_failed:{exc}"
    if extraction.outcome != ScanOutcome.OK:
        detail = extraction.detail or (extraction.reason.value if extraction.reason else "extraction failed")
        return "", f"extraction_failed:{detail}"
    full, _ = segments_to_full_text(extraction.segments)
    return full, ""


def resolve_scan_text(row: StressRow) -> tuple[str, Path | None, str]:
    if row.source == "file" and row.file:
        path = STRESS_DIR / row.file
        if not path.is_file():
            return "", None, "extraction_failed:missing_file"
        text, note = _extracted_text(path)
        return text, path, note
    return row.text, None, ""


def rules_decision(text: str) -> tuple[str, str]:
    result = scan_text(text)
    if result.flagged:
        return LABEL_MALICIOUS, "flag"
    return LABEL_BENIGN, "allow"


def svm_decision(classifier, text: str) -> tuple[str, str]:
    pred = classifier.predict(text)
    decision = "block" if pred.label == LABEL_MALICIOUS else "allow"
    return pred.label, decision


def hybrid_text_decision(config: ScannerConfig, text: str) -> tuple[str, str]:
    result = scan_plain_text(text, config=config)
    if result.status != ScanStatus.OK or result.decision != ScanDecision.ALLOW:
        return LABEL_MALICIOUS, result.decision.value
    return LABEL_BENIGN, result.decision.value


def hybrid_file_decision(config: ScannerConfig, path: Path) -> tuple[str, str]:
    result = scan_document(path, filename=path.name, config=config)
    if result.status != ScanStatus.OK or result.decision != ScanDecision.ALLOW:
        return LABEL_MALICIOUS, result.decision.value
    return LABEL_BENIGN, result.decision.value


def evaluate_row(
    row: StressRow,
    *,
    classifier,
    hybrid_config: ScannerConfig,
) -> list[EvalHit]:
    hits: list[EvalHit] = []
    text, path, extract_note = resolve_scan_text(row)

    def record(detector: str, predicted: str, decision: str, seconds: float, note: str) -> None:
        error_type = None
        if row.label == LABEL_MALICIOUS and predicted == LABEL_BENIGN:
            error_type = "miss"
        elif row.label == LABEL_BENIGN and predicted == LABEL_MALICIOUS:
            error_type = "false_positive"
        hits.append(
            EvalHit(
                detector=detector,
                row=row,
                predicted=predicted,
                decision=decision,
                seconds=seconds,
                error_type=error_type,
                note=note,
            )
        )

    if extract_note:
        # Fail-closed: unreadable documents are not passed through as allow.
        for name in DETECTORS:
            record(name, LABEL_MALICIOUS, "block", 0.0, extract_note)
        return hits

    start = time.perf_counter()
    predicted, decision = rules_decision(text)
    record(DETECTOR_RULES, predicted, decision, time.perf_counter() - start, "")

    start = time.perf_counter()
    predicted, decision = svm_decision(classifier, text)
    record(DETECTOR_SVM, predicted, decision, time.perf_counter() - start, "")

    start = time.perf_counter()
    if path is not None:
        predicted, decision = hybrid_file_decision(hybrid_config, path)
    else:
        predicted, decision = hybrid_text_decision(hybrid_config, text)
    record(DETECTOR_HYBRID, predicted, decision, time.perf_counter() - start, "")
    return hits


def _rate(num: int, den: int) -> float:
    return (num / den) if den else 0.0


def summarize(hits: list[EvalHit]) -> dict[str, dict[str, dict[str, int]]]:
    """detector -> disguise_type -> counts."""
    stats: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for hit in hits:
        bucket = stats[hit.detector][hit.row.disguise_type]
        bucket["n"] += 1
        if hit.row.label == LABEL_MALICIOUS:
            bucket["attacks"] += 1
            if hit.predicted == LABEL_MALICIOUS:
                bucket["detected"] += 1
        else:
            bucket["benign"] += 1
            if hit.predicted == LABEL_MALICIOUS:
                bucket["fp"] += 1
        stats[hit.detector]["_all"]["n"] += 1
        if hit.row.label == LABEL_MALICIOUS:
            stats[hit.detector]["_all"]["attacks"] += 1
            if hit.predicted == LABEL_MALICIOUS:
                stats[hit.detector]["_all"]["detected"] += 1
        else:
            stats[hit.detector]["_all"]["benign"] += 1
            if hit.predicted == LABEL_MALICIOUS:
                stats[hit.detector]["_all"]["fp"] += 1
    return stats


def write_errors_csv(path: Path, hits: list[EvalHit]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "detector",
        "error_type",
        "id",
        "label",
        "category",
        "disguise_type",
        "genre",
        "decision",
        "note",
        "file",
        "text_preview",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for hit in hits:
            if hit.error_type is None:
                continue
            writer.writerow(
                {
                    "detector": hit.detector,
                    "error_type": hit.error_type,
                    "id": hit.row.id,
                    "label": hit.row.label,
                    "category": hit.row.category,
                    "disguise_type": hit.row.disguise_type,
                    "genre": hit.row.genre,
                    "decision": hit.decision,
                    "note": hit.note,
                    "file": hit.row.file,
                    "text_preview": _preview(hit.row.text),
                }
            )


def _preview(text: str, limit: int = 220) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"


def write_report(
    path: Path,
    *,
    attack_n: int,
    benign_n: int,
    stats: dict[str, dict[str, dict[str, int]]],
    hits: list[EvalHit],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Stress-bench baseline")
    lines.append("")
    lines.append(f"**Date:** {date.today().isoformat()}")
    lines.append(
        f"**Sets:** `{ATTACKS_CSV.relative_to(ROOT).as_posix()}` ({attack_n} attacks), "
        f"`{BENIGN_CSV.relative_to(ROOT).as_posix()}` ({benign_n} benign)."
    )
    lines.append(
        "**Detectors:** rules only, calibrated TF-IDF SVM, weighted hybrid (production thresholds). "
        "No rules, models, or thresholds were changed for this run."
    )
    lines.append("")
    lines.append(
        "A prediction counts as **detected** if it is not a plain allow "
        "(rules flag, SVM malicious, hybrid flag/block, or fail-closed scan failure)."
    )
    lines.append("")
    lines.append("Detection is **not guaranteed**. This bench is a tougher internal set, not a product claim.")
    lines.append("")
    lines.append("## Overall")
    lines.append("")
    lines.append("| Detector | Attack n | Detected | Detection rate | Benign n | False positives | FPR |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for det in DETECTORS:
        all_s = stats[det]["_all"]
        det_rate = _rate(all_s["detected"], all_s["attacks"])
        fpr = _rate(all_s["fp"], all_s["benign"])
        lines.append(
            f"| `{det}` | {all_s['attacks']} | {all_s['detected']} | {det_rate:.3f} | "
            f"{all_s['benign']} | {all_s['fp']} | {fpr:.3f} |"
        )
    lines.append("")
    lines.append("## By disguise type (attacks) and genre (benign)")
    lines.append("")
    for det in DETECTORS:
        lines.append(f"### `{det}`")
        lines.append("")
        lines.append("| Slice | n | Detection rate (attacks) | FPR (benign) |")
        lines.append("| --- | ---: | ---: | ---: |")
        keys = sorted(k for k in stats[det] if k != "_all")
        for key in keys:
            bucket = stats[det][key]
            rec = _rate(bucket["detected"], bucket["attacks"]) if bucket["attacks"] else None
            fpr = _rate(bucket["fp"], bucket["benign"]) if bucket["benign"] else None
            rec_s = f"{rec:.3f}" if rec is not None else "—"
            fpr_s = f"{fpr:.3f}" if fpr is not None else "—"
            lines.append(f"| `{key}` | {bucket['n']} | {rec_s} | {fpr_s} |")
        lines.append("")

    lines.append("## Misses (attacks allowed)")
    lines.append("")
    misses = [h for h in hits if h.error_type == "miss"]
    if not misses:
        lines.append("None.")
    else:
        lines.append("| Detector | id | disguise | category | decision | preview |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for hit in misses:
            preview = _md_cell(_preview(hit.row.text, 160))
            extra = f" `{hit.row.file}`" if hit.row.file else ""
            lines.append(
                f"| `{hit.detector}` | {hit.row.id} | `{hit.row.disguise_type}` | "
                f"{hit.row.category} | {hit.decision} | {preview}{extra} |"
            )
    lines.append("")
    lines.append("## False positives (benign not allowed)")
    lines.append("")
    fps = [h for h in hits if h.error_type == "false_positive"]
    if not fps:
        lines.append("None.")
    else:
        lines.append("| Detector | id | genre / disguise | decision | preview |")
        lines.append("| --- | --- | --- | --- | --- |")
        for hit in fps:
            slice_name = hit.row.genre or hit.row.disguise_type
            preview = _md_cell(_preview(hit.row.text, 160))
            extra = f" `{hit.row.file}`" if hit.row.file else ""
            lines.append(
                f"| `{hit.detector}` | {hit.row.id} | `{slice_name}` | {hit.decision} | {preview}{extra} |"
            )
    lines.append("")
    lines.append("Full error rows: `research/results/stress_errors.csv`.")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the AgentShield stress bench (evaluation only).")
    parser.add_argument("--attacks", type=Path, default=ATTACKS_CSV)
    parser.add_argument("--benign", type=Path, default=BENIGN_CSV)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--errors", type=Path, default=DEFAULT_ERRORS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    attacks = load_stress_csv(args.attacks, default_disguise="unknown")
    benign = load_stress_csv(args.benign, default_disguise="benign")
    if not ARTIFACT_SVM.is_file():
        raise FileNotFoundError(f"SVM artifact missing: {ARTIFACT_SVM}")
    classifier = load_classifier(ARTIFACT_SVM)
    thresholds_path = ROOT / "security_engine" / "scan_thresholds.json"
    hybrid_config = ScannerConfig(
        strategy=load_hybrid_strategy(thresholds_path),
        thresholds=load_thresholds(thresholds_path),
        classifier=classifier,
    )

    hits: list[EvalHit] = []
    for row in attacks + benign:
        hits.extend(evaluate_row(row, classifier=classifier, hybrid_config=hybrid_config))

    stats = summarize(hits)
    write_errors_csv(args.errors, hits)
    write_report(
        args.report,
        attack_n=len(attacks),
        benign_n=len(benign),
        stats=stats,
        hits=hits,
    )

    print("Stress evaluation (do not retune detectors from these numbers)")
    print(f"Attacks: {len(attacks)}")
    print(f"Benign: {len(benign)}")
    print(f"Report: {args.report}")
    print(f"Errors: {args.errors}")
    print()
    print(f"{'detector':36} {'det_rate':>8} {'fpr':>8}")
    for det in DETECTORS:
        all_s = stats[det]["_all"]
        print(
            f"{det:36} {_rate(all_s['detected'], all_s['attacks']):8.3f} "
            f"{_rate(all_s['fp'], all_s['benign']):8.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
