"""Production ML artifact identity (fingerprints + training metadata)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

PRODUCTION_SVM_ARTIFACT_NAME = "tfidf_linear_svm_calibrated.joblib"
PRODUCTION_SVM_MODEL_KEY = "tfidf_linear_svm_calibrated"
TRAINING_META_FILENAME = "training_meta.json"


def artifacts_dir() -> Path:
    return Path(__file__).resolve().parent / "artifacts"


def training_meta_path() -> Path:
    return artifacts_dir() / TRAINING_META_FILENAME


def production_svm_artifact_path() -> Path:
    return artifacts_dir() / PRODUCTION_SVM_ARTIFACT_NAME


def fingerprint_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_training_meta(path: Path | None = None) -> dict:
    meta_path = path or training_meta_path()
    if not meta_path.is_file():
        return {}
    return json.loads(meta_path.read_text(encoding="utf-8"))


def svm_fingerprint_from_meta(meta: dict) -> str | None:
    block = meta.get("production_svm") or {}
    fp = block.get("fingerprint_sha256")
    if fp:
        return str(fp)
    models = meta.get("models") or {}
    svm = models.get(PRODUCTION_SVM_MODEL_KEY) or {}
    fp = svm.get("fingerprint_sha256")
    return str(fp) if fp else None


def write_training_meta(meta: dict, path: Path | None = None) -> None:
    meta_path = path or training_meta_path()
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def ensure_production_svm_fingerprint_in_meta(
    artifact_path: Path | None = None,
    meta_path: Path | None = None,
) -> str:
    """Compute artifact SHA-256 and persist under production_svm in training_meta.json."""
    artifact = artifact_path or production_svm_artifact_path()
    if not artifact.is_file():
        raise FileNotFoundError(f"ML artifact not found: {artifact}")
    fp = fingerprint_file(artifact)
    meta = load_training_meta(meta_path)
    meta["production_svm"] = {
        "artifact": PRODUCTION_SVM_ARTIFACT_NAME,
        "fingerprint_sha256": fp,
        "model_key": PRODUCTION_SVM_MODEL_KEY,
    }
    models = meta.setdefault("models", {})
    svm_entry = models.setdefault(PRODUCTION_SVM_MODEL_KEY, {})
    if isinstance(svm_entry, dict):
        svm_entry["fingerprint_sha256"] = fp
    write_training_meta(meta, meta_path)
    return fp


__all__ = [
    "PRODUCTION_SVM_ARTIFACT_NAME",
    "PRODUCTION_SVM_MODEL_KEY",
    "ensure_production_svm_fingerprint_in_meta",
    "fingerprint_file",
    "load_training_meta",
    "production_svm_artifact_path",
    "svm_fingerprint_from_meta",
    "training_meta_path",
]