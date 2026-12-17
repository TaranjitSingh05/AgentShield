from __future__ import annotations

import csv
from pathlib import Path

from security_engine.ml_engine.types import VALID_LABELS


def load_split_csv(path: Path) -> tuple[list[str], list[str]]:
    texts: list[str] = []
    labels: list[str] = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or "text" not in reader.fieldnames or "label" not in reader.fieldnames:
            raise ValueError(f"CSV must include text and label columns: {path}")
        for row in reader:
            text = (row.get("text") or "").strip()
            label = (row.get("label") or "").strip().lower()
            if label not in VALID_LABELS:
                raise ValueError(f"Invalid label {label!r} in {path}")
            texts.append(text)
            labels.append(label)
    if not texts:
        raise ValueError(f"No rows in {path}")
    return texts, labels