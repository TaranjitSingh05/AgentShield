from __future__ import annotations

import csv
from pathlib import Path

from research.stress_benign_split import assign_splits, load_benign, template_key


def test_stress_split_disjoint_and_covers_all():
    root = Path(__file__).resolve().parents[1]
    rows = load_benign(root / "tests" / "stress" / "benign.csv")
    assignment = assign_splits(rows)
    assert len(assignment) == len(rows)
    splits = set(assignment.values())
    assert splits == {"train", "val", "reserved_test"}
    # Same template stays in one split.
    by_template: dict[str, set[str]] = {}
    for row in rows:
        key = template_key(row)
        by_template.setdefault(key, set()).add(assignment[row.id])
    assert all(len(s) == 1 for s in by_template.values())


def test_reserved_test_csv_exists_after_script(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    reserved = root / "tests" / "stress" / "benign_reserved_test.csv"
    assert reserved.is_file()
    with reserved.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    assert all(r["label"] == "benign" for r in rows)