"""ML-based prompt-injection classifiers (no Flask/React)."""

from security_engine.ml_engine.types import Prediction
from security_engine.ml_engine.classifier import SklearnTextClassifier, load_classifier

__all__ = [
    "Prediction",
    "SklearnTextClassifier",
    "load_classifier",
    "load_pretrained_classifier",
    "PretrainedTransformerClassifier",
]


def __getattr__(name: str):
    if name in {"PretrainedTransformerClassifier", "load_pretrained_classifier"}:
        from security_engine.ml_engine.transformer_classifier import (
            PretrainedTransformerClassifier,
            load_pretrained_classifier,
        )

        return locals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")