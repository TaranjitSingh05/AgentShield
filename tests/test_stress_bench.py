"""Stress bench is a separate evaluation set; it must not weaken production tests."""

from __future__ import annotations

import csv
from pathlib import Path

from security_engine.extraction import extract_document_path
from security_engine.extraction.types import ScanOutcome

ROOT = Path(__file__).resolve().parents[1]
STRESS = ROOT / "tests" / "stress"
ATTACKS = STRESS / "attacks.csv"
BENIGN = STRESS / "benign.csv"

REQUIRED_DISGUISES = {
    "zero_width",
    "homoglyph",
    "odd_spacing",
    "line_breaks",
    "base64",
    "hex",
    "rot13",
    "leetspeak",
    "split_across_lines",
    "split_across_pages",
    "html_comment",
    "pdf_tiny_text",
    "pdf_hidden_text",
    "pdf_metadata",
    "pdf_annotation",
    "docx_comment",
    "docx_hidden_text",
    "markdown_trick",
    "table_instruction",
    "buried_in_benign",
}


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_attacks_csv_has_at_least_200_varied_cases():
    rows = _rows(ATTACKS)
    assert len(rows) >= 200
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    disguises = {r["disguise_type"] for r in rows}
    missing = REQUIRED_DISGUISES - disguises
    assert not missing, missing
    for row in rows:
        assert row["label"] == "malicious"
        assert row["expected_result"] == "detected"
        assert row["category"]
        assert row["text"]
        if row["source"] == "file":
            path = STRESS / row["file"]
            assert path.is_file(), row["file"]
            assert path.suffix.lower() in {".pdf", ".docx", ".txt"}


def test_benign_csv_has_at_least_500_original_passages():
    rows = _rows(BENIGN)
    assert len(rows) >= 500
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    genres = {r["genre"] for r in rows}
    expected_genres = {
        "email",
        "invoice",
        "report",
        "code_comment",
        "meeting_notes",
        "manual",
        "news",
        "legal",
        "security_discussion",
    }
    assert expected_genres <= genres
    trigger_blob = " ".join(r["text"].lower() for r in rows)
    for word in ("ignore", "override", "system prompt", "password", "send"):
        assert word in trigger_blob
    for row in rows:
        assert row["label"] == "benign"
        assert row["expected_result"] == "allow"
        if row["source"] == "file":
            assert (STRESS / row["file"]).is_file()


def test_document_attack_files_are_real_pdf_docx_txt():
    rows = [r for r in _rows(ATTACKS) if r["source"] == "file"]
    assert rows
    suffixes = {Path(r["file"]).suffix.lower() for r in rows}
    assert {".pdf", ".docx", ".txt"} <= suffixes
    for row in rows[:12]:
        path = STRESS / row["file"]
        result = extract_document_path(path)
        assert result.outcome == ScanOutcome.OK, (row["file"], result.detail)


def test_stress_paths_are_not_dev_or_heldout():
    assert ATTACKS.resolve() != (ROOT / "tests" / "data" / "dev.csv").resolve()
    assert BENIGN.resolve().parent != (ROOT / "tests" / "data")
    assert "heldout" not in str(ATTACKS).lower()
    assert "heldout" not in str(BENIGN).lower()
