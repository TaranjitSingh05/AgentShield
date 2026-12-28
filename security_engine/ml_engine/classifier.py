from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

import joblib

from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS, Prediction
from security_engine.text_prep import prepare_for_detection


class TextClassifier(Protocol):
    def predict(self, text: str) -> Prediction: ...


class SklearnTextClassifier:
    """Wrapper around a fitted sklearn pipeline with predict_proba."""

    def __init__(self, pipeline: Any, *, decision_threshold: float = 0.5) -> None:
        self._pipeline = pipeline
        self._threshold = decision_threshold
        classes = list(pipeline.classes_)
        if LABEL_MALICIOUS not in classes or LABEL_BENIGN not in classes:
            raise ValueError(f"Expected benign/malicious classes, got {classes}")
        self._malicious_index = classes.index(LABEL_MALICIOUS)

    def predict(self, text: str) -> Prediction:
        prepared = prepare_for_detection(text) or text
        proba = self._pipeline.predict_proba([prepared])[0]
        score = float(proba[self._malicious_index])
        if score < 0.0:
            score = 0.0
        elif score > 1.0:
            score = 1.0
        label = LABEL_MALICIOUS if score >= self._threshold else LABEL_BENIGN
        return Prediction(label=label, score=score)


def load_classifier(path: Path, *, decision_threshold: float = 0.5) -> SklearnTextClassifier:
    pipeline = joblib.load(path)
    return SklearnTextClassifier(pipeline, decision_threshold=decision_threshold)