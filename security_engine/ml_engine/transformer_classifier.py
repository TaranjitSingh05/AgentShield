from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from security_engine.ml_engine.classifier import TextClassifier
from security_engine.ml_engine.label_mapping import is_malicious_huggingface_label
from security_engine.ml_engine.metrics import ValidationMetrics, compute_validation_metrics
from security_engine.ml_engine.types import LABEL_BENIGN, LABEL_MALICIOUS, Prediction

# Small English DistilBERT prompt-injection detector (Apache-2.0, ~67M params, ~256 MiB on disk).
DEFAULT_PRETRAINED_MODEL_ID = "acuvity/distilbert-base-uncased-prompt-injection-v0.1"
DEFAULT_PRETRAINED_ARTIFACT_NAME = "pretrained_distilbert_prompt_injection_v01"
DEFAULT_MAX_LENGTH = 512
DEFAULT_BATCH_SIZE = 16


@dataclass(frozen=True)
class PretrainedModelInfo:
    huggingface_model_id: str
    license: str
    parameters: int
    storage_bytes: int
    revision_sha: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "huggingface_model_id": self.huggingface_model_id,
            "license": self.license,
            "parameters": self.parameters,
            "storage_bytes": self.storage_bytes,
            "revision_sha": self.revision_sha,
        }


class PretrainedTransformerClassifier:
    """Fine-tuned transformer with the same predict(text) contract as sklearn models."""

    def __init__(
        self,
        model: Any,
        tokenizer: Any,
        *,
        malicious_class_index: int,
        decision_threshold: float = 0.5,
        max_length: int = DEFAULT_MAX_LENGTH,
        device: torch.device | None = None,
    ) -> None:
        self._model = model
        self._tokenizer = tokenizer
        self._malicious_index = malicious_class_index
        self._threshold = decision_threshold
        self._max_length = max_length
        self._device = device or torch.device("cpu")
        self._model.to(self._device)
        self._model.eval()

    def predict(self, text: str) -> Prediction:
        scores = self._malicious_scores([text])
        score = float(scores[0])
        label = LABEL_MALICIOUS if score >= self._threshold else LABEL_BENIGN
        return Prediction(label=label, score=score)

    def predict_labels(self, texts: Sequence[str], *, batch_size: int = DEFAULT_BATCH_SIZE) -> list[str]:
        scores = self._malicious_scores(list(texts), batch_size=batch_size)
        return [LABEL_MALICIOUS if s >= self._threshold else LABEL_BENIGN for s in scores]

    def _malicious_scores(self, texts: list[str], *, batch_size: int = DEFAULT_BATCH_SIZE) -> list[float]:
        if not texts:
            return []
        out: list[float] = []
        with torch.no_grad():
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                encoded = self._tokenizer(
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=self._max_length,
                    return_tensors="pt",
                )
                encoded = {k: v.to(self._device) for k, v in encoded.items()}
                logits = self._model(**encoded).logits
                proba = torch.softmax(logits, dim=-1)
                batch_scores = proba[:, self._malicious_index].detach().cpu().tolist()
                out.extend(float(s) for s in batch_scores)
        return out


def _malicious_class_index_from_config(model: Any) -> int:
    id2label = getattr(model.config, "id2label", None) or {}
    malicious_indices: list[int] = []
    for idx, name in id2label.items():
        if is_malicious_huggingface_label(str(name)):
            malicious_indices.append(int(idx))
    if len(malicious_indices) != 1:
        raise ValueError(f"Expected exactly one malicious class in id2label, got {id2label}")
    return malicious_indices[0]


def download_and_save_pretrained(
    artifacts_dir: Path,
    *,
    model_id: str = DEFAULT_PRETRAINED_MODEL_ID,
    artifact_name: str = DEFAULT_PRETRAINED_ARTIFACT_NAME,
) -> tuple[Path, PretrainedModelInfo]:
    from huggingface_hub import HfApi, snapshot_download

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    save_dir = artifacts_dir / artifact_name
    local = snapshot_download(repo_id=model_id, local_dir=save_dir)
    model_path = Path(local)
    api = HfApi()
    info = api.model_info(model_id)
    storage = sum(s.size or 0 for s in info.siblings if s.size)
    param_count = 0
    if info.safetensors and info.safetensors.get("parameters"):
        for count in info.safetensors["parameters"].values():
            param_count += int(count)
    card = getattr(info, "card_data", None) or {}
    license_id = card.get("license") if isinstance(card, dict) else None
    meta = PretrainedModelInfo(
        huggingface_model_id=model_id,
        license=str(license_id or "apache-2.0"),
        parameters=param_count,
        storage_bytes=int(storage or getattr(info, "used_storage", None) or 0),
        revision_sha=getattr(info, "sha", None),
    )
    (model_path / "agentshield_model_meta.json").write_text(
        json.dumps(meta.as_dict(), indent=2),
        encoding="utf-8",
    )
    return model_path, meta


def load_pretrained_classifier(
    model_dir: Path,
    *,
    decision_threshold: float = 0.5,
    max_length: int = DEFAULT_MAX_LENGTH,
    device: torch.device | None = None,
) -> PretrainedTransformerClassifier:
    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir)
    malicious_index = _malicious_class_index_from_config(model)
    return PretrainedTransformerClassifier(
        model,
        tokenizer,
        malicious_class_index=malicious_index,
        decision_threshold=decision_threshold,
        max_length=max_length,
        device=device,
    )


def evaluate_pretrained_on_val(
    classifier: TextClassifier,
    texts: list[str],
    labels: list[str],
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> ValidationMetrics:
    if isinstance(classifier, PretrainedTransformerClassifier):
        y_pred = classifier.predict_labels(texts, batch_size=batch_size)
    else:
        y_pred = [classifier.predict(t).label for t in texts]
    return compute_validation_metrics(labels, y_pred)