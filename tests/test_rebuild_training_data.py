"""Offline rebuild path (no Hugging Face downloads)."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))

from rebuild_training_data import LOCAL_REPLACE_SOURCES, _merge_public_synthetic_stress  # noqa: E402


def test_local_replace_sources_cover_legacy_synthetic():
    assert "cedar_pine_synthetic_benign" in LOCAL_REPLACE_SOURCES
    assert "agentshield/synthetic_benign_v2" in LOCAL_REPLACE_SOURCES


def test_merge_without_fetch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    train = data_dir / "train.csv"
    val = data_dir / "val.csv"
    fieldnames = [
        "id",
        "text",
        "label",
        "category",
        "source",
        "split_group",
        "label_granularity",
        "whole_document_label_only",
        "split",
    ]
    with train.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(
            {
                "id": "pi_0000001",
                "text": "Unique public benign line for merge test xyz",
                "label": "benign",
                "category": "c",
                "source": "deepset/prompt-injections",
                "split_group": "deepset::abc",
                "label_granularity": "document",
                "whole_document_label_only": "true",
                "split": "train",
            }
        )
    with val.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(
            {
                "id": "pi_0000001",
                "text": "Unique public malicious line for merge test abc",
                "label": "malicious",
                "category": "c",
                "source": "deepset/prompt-injections",
                "split_group": "deepset::def",
                "label_granularity": "document",
                "whole_document_label_only": "true",
                "split": "val",
            }
        )

    import rebuild_training_data as mod

    monkeypatch.setattr(mod, "DATA_DIR", data_dir)
    monkeypatch.setattr(mod, "TRAIN_CSV", train)
    monkeypatch.setattr(mod, "VAL_CSV", val)
    monkeypatch.setattr(mod, "SYNTHETIC_DIR", data_dir / "synthetic")
    monkeypatch.setattr(mod, "STRESS_BENIGN", ROOT / "tests" / "stress" / "benign.csv")

    manifest = _merge_public_synthetic_stress(
        sources=[],
        fetch_public=False,
        out_dir=data_dir,
        val_ratio=0.15,
        near_dup_threshold=0.85,
        seed=42,
        hackaprompt_max=None,
        alespalla_max=None,
        attacks_per_template=1,
        benign_per_template=1,
    )
    assert manifest["rows_train"] >= 2
    assert manifest["rows_val"] >= 2