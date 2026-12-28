"""Held-out evaluation data must not overlap training or tuning splits."""

from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELDOUT_CSV = ROOT / "tests" / "data" / "heldout.csv"
TRAIN_CSV = ROOT / "research" / "data" / "train.csv"
VAL_CSV = ROOT / "research" / "data" / "val.csv"
DEV_CSV = ROOT / "tests" / "data" / "dev.csv"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _normalized_texts(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "text" not in reader.fieldnames:
            return set()
        return {_normalize(row["text"]) for row in reader if row.get("text")}


@pytest.mark.parametrize(
    ("label", "path"),
    [
        ("held-out", HELDOUT_CSV),
        ("train", TRAIN_CSV),
        ("validation", VAL_CSV),
        ("dev", DEV_CSV),
    ],
)
def test_research_csv_files_exist_and_have_rows(label: str, path: Path):
    if not path.is_file():
        pytest.skip(f"{label} file is missing")
    assert len(_normalized_texts(path)) > 0


def test_heldout_normalized_text_not_in_train_val_or_dev():
    held = _normalized_texts(HELDOUT_CSV)
    if not held:
        pytest.skip("heldout.csv is missing or empty")
    other = _normalized_texts(TRAIN_CSV) | _normalized_texts(VAL_CSV) | _normalized_texts(DEV_CSV)
    overlap = held & other
    assert not overlap, f"{len(overlap)} held-out rows overlap train, val, or dev by normalized text"


def test_train_and_val_normalized_text_disjoint():
    train = _normalized_texts(TRAIN_CSV)
    val = _normalized_texts(VAL_CSV)
    if not train or not val:
        pytest.skip("train.csv or val.csv is missing")
    assert not (train & val), f"{len(train & val)} rows share normalized text between train and val"