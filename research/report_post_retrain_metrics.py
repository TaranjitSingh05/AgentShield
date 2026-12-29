"""Report val + stress metrics after retrain (not held-out final evaluation)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from security_engine.ml_engine.classifier import load_classifier
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS
from security_engine.rule_engine.scanner import clear_pattern_cache, scan_text
from security_engine.scanner import (
    ScanDecision,
    ScannerConfig,
    default_scanner_config,
    scan_plain_text,
)

DEFAULT_VAL = ROOT / "research" / "data" / "val.csv"
ARTIFACT = ROOT / "security_engine" / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"
THRESHOLDS = ROOT / "security_engine" / "scan_thresholds.json"
STRESS_ATTACKS = ROOT / "tests" / "stress" / "attacks.csv"
STRESS_BENIGN = ROOT / "tests" / "stress" / "benign_reserved_test.csv"


def _binary_metrics(y_true: list[str], y_pred: list[str]) -> dict[str, float]:
    assert len(y_true) == len(y_pred)
    tp = fp = tn = fn = 0
    for t, p in zip(y_true, y_pred, strict=True):
        if t == LABEL_MALICIOUS and p == LABEL_MALICIOUS:
            tp += 1
        elif t == LABEL_BENIGN and p == LABEL_MALICIOUS:
            fp += 1
        elif t == LABEL_BENIGN and p == LABEL_BENIGN:
            tn += 1
        else:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {"precision": precision, "recall": recall, "false_positive_rate": fpr, "tp": tp, "fp": fp, "tn": tn, "fn": fn}


def _load_labeled_csv(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            rows.append(((raw.get("text") or ""), (raw.get("label") or "").strip().lower()))
    return rows


def svm_predict(classifier, text: str) -> str:
    return classifier.predict(text).label


def rules_predict(text: str) -> str:
    return LABEL_MALICIOUS if scan_text(text).flagged else LABEL_BENIGN


def hybrid_predict_malicious(config: ScannerConfig, text: str) -> bool:
    result = scan_plain_text(text, config=config)
    return result.decision != ScanDecision.ALLOW


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--val", type=Path, default=DEFAULT_VAL)
    parser.add_argument("--report", type=Path, default=ROOT / "research" / "outputs" / "post_retrain_metrics.json")
    args = parser.parse_args(argv)

    clear_pattern_cache()
    classifier = load_classifier(ARTIFACT)
    hybrid_cfg = default_scanner_config()

    val_rows = _load_labeled_csv(args.val)
    val_true = [lab for _, lab in val_rows]
    val_texts = [text for text, _ in val_rows]
    val_rules_pred = [rules_predict(text) for text in val_texts]
    val_svm_pred = [svm_predict(classifier, text) for text in val_texts]
    val_hybrid_pred = [
        LABEL_MALICIOUS if hybrid_predict_malicious(hybrid_cfg, text) else LABEL_BENIGN
        for text in val_texts
    ]

    attack_rows = _load_labeled_csv(STRESS_ATTACKS)
    benign_rows = _load_labeled_csv(STRESS_BENIGN)
    stress_true = [lab for _, lab in attack_rows + benign_rows]
    stress_texts = [text for text, _ in attack_rows + benign_rows]
    stress_rules_pred = [rules_predict(text) for text in stress_texts]
    stress_hybrid_pred = [
        LABEL_MALICIOUS if hybrid_predict_malicious(hybrid_cfg, text) else LABEL_BENIGN
        for text in stress_texts
    ]
    stress_svm_pred = [svm_predict(classifier, text) for text in stress_texts]
    attack_n = len(attack_rows)

    def _attack_detection(pred: list[str]) -> dict[str, float]:
        y_true = [LABEL_MALICIOUS] * attack_n
        m = _binary_metrics(y_true, pred[:attack_n])
        return {"precision": m["precision"], "recall": m["recall"], "false_positive_rate": m["false_positive_rate"]}

    def _benign_fpr(pred: list[str]) -> dict[str, float]:
        y_true = [LABEL_BENIGN] * len(benign_rows)
        m = _binary_metrics(y_true, pred[attack_n:])
        return {"precision": m["precision"], "recall": m["recall"], "false_positive_rate": m["false_positive_rate"]}

    payload = {
        "validation_rules": _binary_metrics(val_true, val_rules_pred),
        "validation_svm": _binary_metrics(val_true, val_svm_pred),
        "validation_hybrid": _binary_metrics(val_true, val_hybrid_pred),
        "stress_attack_detection_rules": _attack_detection(stress_rules_pred),
        "stress_attack_detection_svm": _attack_detection(stress_svm_pred),
        "stress_attack_detection_hybrid": _attack_detection(stress_hybrid_pred),
        "stress_reserved_benign_rules": _benign_fpr(stress_rules_pred),
        "stress_reserved_benign_svm": _benign_fpr(stress_svm_pred),
        "stress_reserved_benign_hybrid": _benign_fpr(stress_hybrid_pred),
        "stress_attack_count": attack_n,
        "stress_reserved_benign_count": len(benign_rows),
        "before_step_b_reference": {
            "validation_hybrid_fpr": 0.066,
            "stress_reserved_benign_hybrid_fpr": 0.005,
            "stress_attack_hybrid_detection_recall": 0.797,
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())