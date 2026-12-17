from __future__ import annotations

from dataclasses import dataclass

from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS


@dataclass(frozen=True)
class ValidationMetrics:
    precision: float
    recall: float
    f1: float
    false_positive_rate: float
    support_positive: int
    support_negative: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "false_positive_rate": self.false_positive_rate,
            "support_malicious": self.support_positive,
            "support_benign": self.support_negative,
        }


def compute_validation_metrics(y_true: list[str], y_pred: list[str]) -> ValidationMetrics:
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

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    if precision + recall:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = 0.0
    false_positive_rate = fp / (fp + tn) if (fp + tn) else 0.0
    return ValidationMetrics(
        precision=precision,
        recall=recall,
        f1=f1,
        false_positive_rate=false_positive_rate,
        support_positive=tp + fn,
        support_negative=tn + fp,
    )