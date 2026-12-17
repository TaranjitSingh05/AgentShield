from __future__ import annotations

from dataclasses import dataclass

LABEL_BENIGN = "benign"
LABEL_MALICIOUS = "malicious"
VALID_LABELS = frozenset({LABEL_BENIGN, LABEL_MALICIOUS})


@dataclass(frozen=True)
class Prediction:
    """Classifier output: discrete label and maliciousness score in [0, 1]."""

    label: str
    score: float