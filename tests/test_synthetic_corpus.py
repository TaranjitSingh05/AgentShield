"""Tests for research/synthetic_corpus.py (no network)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))

from synthetic_corpus import generate_synthetic_rows  # noqa: E402


def test_synthetic_counts_and_split_leakage():
    rows = generate_synthetic_rows(attacks_per_template=2, benign_per_template=2, seed=0)
    assert len(rows) == (10 * 2) + (10 * 2)  # 10 attack + 10 benign templates
    train_groups = {r.split_group for r in rows if r.extra.get("split") == "train"}
    val_groups = {r.split_group for r in rows if r.extra.get("split") == "val"}
    assert not (train_groups & val_groups)


def test_synthetic_attack_and_benign_sources_separate():
    rows = generate_synthetic_rows(attacks_per_template=1, benign_per_template=1, seed=1)
    sources = {r.source for r in rows}
    assert "agentshield/synthetic_attacks_v2" in sources
    assert "agentshield/synthetic_benign_v2" in sources
    assert any(r.label == "malicious" for r in rows)
    assert any(r.label == "benign" for r in rows)