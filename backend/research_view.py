"""Serve precomputed research metrics. This module does not run detectors."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

RESEARCH_DISCLAIMER = (
    "These figures compare detectors on research data. "
    "Detection is not guaranteed. Do not treat a high score as proof that a document is safe."
)

_HELD_FLOATS = (
    "accuracy",
    "precision",
    "recall",
    "f1",
    "false_positive_rate",
    "total_seconds",
    "mean_ms_per_example",
)
_HELD_INTS = (
    "n",
    "support_malicious",
    "support_benign",
    "true_positives",
    "false_positives",
    "true_negatives",
    "false_negatives",
)
_VAL_FLOATS = ("precision", "recall", "f1", "false_positive_rate")
_VAL_INTS = ("support_malicious", "support_benign")


class ResearchReadError(Exception):
    pass


def comparison_payload(root: Path) -> dict[str, Any]:
    heldout, heldout_warning = _guarded(
        root / "research" / "outputs" / "heldout" / "heldout_metrics.csv",
        _read_heldout,
        "Held-out comparison file could not be read.",
    )
    validation, validation_warning = _guarded(
        root / "research" / "outputs" / "baseline_val_metrics.json",
        _read_validation,
        "Validation metrics file could not be read.",
    )
    warnings = [item for item in (heldout_warning, validation_warning) if item]
    return {
        "disclaimer": RESEARCH_DISCLAIMER,
        "heldout": heldout,
        "validation": validation,
        "warnings": warnings,
    }


def _guarded(path: Path, reader, warning: str) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        return reader(path), None
    except (OSError, UnicodeError, json.JSONDecodeError, csv.Error, ResearchReadError):
        return None, warning


def _read_heldout(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        overall: list[dict[str, Any]] = []
        by_category: list[dict[str, Any]] = []
        if reader.fieldnames is None:
            raise ResearchReadError("missing header")
        for raw in reader:
            row = _heldout_row(raw)
            if row is None:
                continue
            if row["slice"] == "overall":
                overall.append(row)
            else:
                by_category.append(row)
    return {"overall": overall, "by_category": by_category}


def _heldout_row(raw: dict[str, str | None]) -> dict[str, Any] | None:
    detector = _safe_label(raw.get("detector") or "", max_len=80)
    slice_name = (raw.get("slice") or "").strip()
    if detector is None or slice_name not in {"overall", "category"}:
        return None
    category = _safe_label(raw.get("category") or "", max_len=160) or ""
    row: dict[str, Any] = {"detector": detector, "slice": slice_name, "category": category}
    for key in _HELD_FLOATS:
        row[key] = _as_float(raw.get(key))
    for key in _HELD_INTS:
        row[key] = _as_int(raw.get(key))
    return row


def _read_validation(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("models"), dict):
        raise ResearchReadError("invalid validation file")
    models: dict[str, Any] = {}
    for name, model in data["models"].items():
        safe_name = _safe_label(name, max_len=80) if isinstance(name, str) else None
        if safe_name is None or not isinstance(model, dict):
            continue
        metrics = model.get("val_metrics")
        if not isinstance(metrics, dict):
            continue
        public_metrics: dict[str, Any] = {}
        for key in _VAL_FLOATS:
            public_metrics[key] = _as_float(metrics.get(key))
        for key in _VAL_INTS:
            public_metrics[key] = _as_int(metrics.get(key))
        models[safe_name] = {"val_metrics": public_metrics}
    return {
        "random_seed": data.get("random_seed") if isinstance(data.get("random_seed"), int) else None,
        "train_rows": data.get("train_rows") if isinstance(data.get("train_rows"), int) else None,
        "val_rows": data.get("val_rows") if isinstance(data.get("val_rows"), int) else None,
        "models": models,
        "note": (
            "Validation metrics describe the split used while the models were trained. "
            "They are not a guarantee of detection."
        ),
    }


def _safe_label(value: str, *, max_len: int) -> str | None:
    text = value.strip()
    if not text or len(text) > max_len:
        return None
    if any(char in text for char in "<>\\/:"):
        return None
    if any(char in text for char in "\n\r\t"):
        return None
    return text


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")) or not number.is_integer():
        return None
    return int(number)
