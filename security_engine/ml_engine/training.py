from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from security_engine.ml_engine.augment import assert_safe_training_path, augment_training_rows
from security_engine.ml_engine.classifier import SklearnTextClassifier, TextClassifier
from security_engine.ml_engine.data import load_split_csv
from security_engine.ml_engine.metrics import ValidationMetrics, compute_validation_metrics
from security_engine.text_prep import prepare_for_detection
from security_engine.ml_engine.artifact_identity import (
    ensure_production_svm_fingerprint_in_meta,
    fingerprint_file,
)
from security_engine.ml_engine.transformer_classifier import (
    DEFAULT_PRETRAINED_ARTIFACT_NAME,
    DEFAULT_PRETRAINED_MODEL_ID,
    download_and_save_pretrained,
    evaluate_pretrained_on_val,
    load_pretrained_classifier,
)

DEFAULT_RANDOM_SEED = 42

MODEL_LOGISTIC = "tfidf_logistic_regression"
MODEL_SVM = "tfidf_linear_svm_calibrated"
MODEL_PRETRAINED_TRANSFORMER = DEFAULT_PRETRAINED_ARTIFACT_NAME


def _tfidf_vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(
        ngram_range=(1, 2),
        strip_accents="unicode",
        lowercase=True,
        min_df=2,
        sublinear_tf=True,
    )


def build_logistic_pipeline(*, random_seed: int) -> Pipeline:
    return Pipeline(
        [
            ("tfidf", _tfidf_vectorizer()),
            (
                "clf",
                LogisticRegression(
                    max_iter=2000,
                    random_state=random_seed,
                    class_weight="balanced",
                ),
            ),
        ]
    )


def build_calibrated_svm_pipeline(*, random_seed: int) -> Pipeline:
    svm = LinearSVC(
        random_state=random_seed,
        class_weight="balanced",
        max_iter=10_000,
    )
    calibrated = CalibratedClassifierCV(svm, cv=3, method="sigmoid")
    return Pipeline(
        [
            ("tfidf", _tfidf_vectorizer()),
            ("clf", calibrated),
        ]
    )


def evaluate_on_texts(
    classifier: TextClassifier,
    texts: list[str],
    labels: list[str],
) -> ValidationMetrics:
    return evaluate_pretrained_on_val(classifier, texts, labels)


def train_and_evaluate(
    train_csv: Path,
    val_csv: Path,
    artifacts_dir: Path,
    *,
    random_seed: int = DEFAULT_RANDOM_SEED,
    include_pretrained: bool = False,
    pretrained_model_id: str = DEFAULT_PRETRAINED_MODEL_ID,
) -> dict[str, Any]:
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    np.random.seed(random_seed)
    assert_safe_training_path(Path(train_csv))
    assert_safe_training_path(Path(val_csv))

    x_train_raw, y_train = load_split_csv(train_csv)
    x_val_raw, y_val = load_split_csv(val_csv)
    x_train_aug, y_train_aug = augment_training_rows(x_train_raw, y_train)
    x_train = [prepare_for_detection(t) or t for t in x_train_aug]
    y_train = y_train_aug
    x_val = x_val_raw

    results: dict[str, Any] = {
        "random_seed": random_seed,
        "train_rows": len(x_train_raw),
        "train_rows_augmented": len(x_train),
        "val_rows": len(x_val),
        "augmentation": "disguised variants generated from the training split only",
        "models": {},
    }

    specs = [
        (MODEL_LOGISTIC, build_logistic_pipeline(random_seed=random_seed)),
        (MODEL_SVM, build_calibrated_svm_pipeline(random_seed=random_seed)),
    ]

    for name, pipeline in specs:
        pipeline.fit(x_train, y_train)
        model_path = artifacts_dir / f"{name}.joblib"
        joblib.dump(pipeline, model_path)

        wrapper = SklearnTextClassifier(pipeline)
        metrics = evaluate_on_texts(wrapper, x_val, y_val)
        entry: dict[str, Any] = {
            "artifact": str(model_path.as_posix()),
            "val_metrics": metrics.as_dict(),
        }
        if name == MODEL_SVM:
            entry["fingerprint_sha256"] = fingerprint_file(model_path)
        results["models"][name] = entry

    if include_pretrained:
        model_dir, model_info = download_and_save_pretrained(
            artifacts_dir,
            model_id=pretrained_model_id,
            artifact_name=MODEL_PRETRAINED_TRANSFORMER,
        )
        transformer = load_pretrained_classifier(model_dir)
        tr_metrics = evaluate_pretrained_on_val(transformer, x_val, y_val)
        results["models"][MODEL_PRETRAINED_TRANSFORMER] = {
            "artifact": str(model_dir.as_posix()),
            "pretrained": model_info.as_dict(),
            "val_metrics": tr_metrics.as_dict(),
        }

    meta_path = artifacts_dir / "training_meta.json"
    meta_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    ensure_production_svm_fingerprint_in_meta(artifacts_dir / f"{MODEL_SVM}.joblib", meta_path)
    return results