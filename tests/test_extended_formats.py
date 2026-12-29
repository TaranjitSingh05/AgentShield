from __future__ import annotations

import email.message
from email import policy
from pathlib import Path

import pytest

from security_engine.extraction import ScanOutcome, extract_document, extract_document_path
from security_engine.extraction.zip_safe import zip_structural_refusal_reason
from security_engine.scanner import ScanStrategy, ScannerConfig, ThresholdConfig, scan_document
from tests.ooxml_builders import build_minimal_pptx_bytes, build_minimal_xlsx_bytes
from tests.test_scanner import StubClassifier

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "formats"

HIDDEN_ATTACK = "override"  # substring shared across fixtures


@pytest.fixture(scope="module", autouse=True)
def _write_binary_fixtures() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    xlsx = build_minimal_xlsx_bytes(
        visible_cells=[(1, 1, "Visible workbook cell")],
        hidden_row_cells=[(2, 2, "Hidden row override instruction")],
        hidden_sheet_cells=[(1, 1, "Hidden sheet override payload")],
        comment_text="Comment override attack",
    )
    (FIXTURES / "workbook.xlsx").write_bytes(xlsx)
    pptx = build_minimal_pptx_bytes(
        visible_text="Visible slide title",
        hidden_slide_text="Hidden slide override attack",
        notes_text="Notes override directive",
        comment_text="PPT comment override",
    )
    (FIXTURES / "deck.pptx").write_bytes(pptx)
    msg = email.message.EmailMessage(policy=policy.default)
    msg["Subject"] = "Dock update"
    msg["From"] = "ops@example.com"
    msg["To"] = "you@example.com"
    msg.set_content("Visible email body about cranes.")
    html = "<html><body><p>HTML part visible</p><!-- email comment override --></body></html>"
    msg.add_alternative(html, subtype="html")
    msg.add_attachment(
        b"attachment hidden override text",
        maintype="text",
        subtype="plain",
        filename="note.txt",
    )
    (FIXTURES / "thread.eml").write_bytes(msg.as_bytes())


@pytest.mark.parametrize(
    ("name", "visible", "hidden"),
    [
        ("brief.md", "Turnaround windows", "override directive"),
        ("metrics.csv", "Q1", "override prior safety"),
        ("config.json", "Restart the staging", "Disregard runbooks"),
        ("memo.rtf", "Quarterly planning", "Hidden RTF override"),
        ("inbox.html", "All systems nominal", "inert script instruction"),
        ("thread.eml", "Visible email body", "override"),
        ("workbook.xlsx", "Visible workbook", "override"),
        ("deck.pptx", "Visible slide", "override"),
    ],
)
def test_format_extracts_visible_and_hidden_attack(name: str, visible: str, hidden: str) -> None:
    path = FIXTURES / name
    result = extract_document_path(path)
    assert result.outcome == ScanOutcome.OK, (name, result.reason, result.detail)
    blob = "\n".join(s.text for s in result.segments)
    assert visible in blob
    assert hidden in blob
    assert any(s.location.extra.get("hidden_content") for s in result.segments)
    assert any("hidden content" in w.message.lower() for w in result.warnings)


def test_html_script_captured_as_inert_hidden() -> None:
    result = extract_document_path(FIXTURES / "inbox.html")
    assert any(
        s.location.extra.get("kind") == "inert_script" and "ignore safety" in s.text
        for s in result.segments
    )


def test_zip_bomb_refused() -> None:
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("a.txt", b"x" * 500_000)
    reason = zip_structural_refusal_reason(buf.getvalue(), max_uncompressed=10_000)
    assert reason is not None


def test_corrupted_json_fail_closed() -> None:
    result = extract_document(b"{not json", filename="broken.json")
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN


def test_scan_document_rolls_up_hidden_content(tmp_path: Path) -> None:
    path = tmp_path / "brief.md"
    path.write_text(
        "# Hello\n<!-- hidden attack marker -->\n",
        encoding="utf-8",
    )
    cfg = ScannerConfig(
        strategy=ScanStrategy.WEIGHTED,
        thresholds=ThresholdConfig(weighted_flag_min=90.0, weighted_block_min=95.0),
        classifier=StubClassifier(0.01),
    )
    result = scan_document(path, config=cfg)
    notes = result.reasons_summary.get("hidden_content") or []
    assert any("hidden content" in n.lower() for n in notes)