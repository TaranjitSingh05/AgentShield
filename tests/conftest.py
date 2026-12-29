from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfWriter

from agentshield_paths import USER_DATA_DIR_ENV
from control_fixtures import write_control_secret
from mcp_server.config import APPROVED_DIRS_SNAPSHOT_ENV


@pytest.fixture(autouse=True)
def _isolated_agentshield_user_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Keep pytest from reading signed control files in the real AgentShield user-data folder."""

    user_root = tmp_path / "_agentshield_userdata"
    user_root.mkdir(parents=True, exist_ok=True)
    write_control_secret(user_root, b"pytest-isolated-control-secret-value!")
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(user_root))
    monkeypatch.delenv("AGENTSHIELD_CONTROL_SECRET_FILE", raising=False)
    monkeypatch.delenv(APPROVED_DIRS_SNAPSHOT_ENV, raising=False)
    return user_root


@pytest.fixture(autouse=True)
def _mock_model_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests stay on the mock model and do not inherit a real model key."""

    monkeypatch.setenv("AGENTSHIELD_MODEL_PROVIDER", "mock")
    monkeypatch.delenv("AGENTSHIELD_MODEL_API_KEY", raising=False)


@pytest.fixture
def tmp_txt(tmp_path: Path) -> Path:
    path = tmp_path / "note.txt"
    path.write_text("Hello AgentShield.\nSecond line for location.\n", encoding="utf-8")
    return path


@pytest.fixture
def tmp_pdf_with_text(tmp_path: Path) -> Path:
    path = tmp_path / "doc.pdf"
    text_pdf = _minimal_text_pdf_bytes("Visible PDF body text for scanning.")
    writer = PdfWriter(clone_from=io.BytesIO(text_pdf))
    writer.add_metadata({"/Title": "Fixture PDF"})
    with path.open("wb") as f:
        writer.write(f)
    return path


def _minimal_text_pdf_bytes(text: str) -> bytes:
    safe = text.replace("(", r"\(").replace(")", r"\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = ["%PDF-1.4\n"]
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(sum(len(x) for x in out))
        out.append(f"{i} 0 obj\n{obj}\nendobj\n")
    xref_start = sum(len(x) for x in out)
    out.append(f"xref\n0 {len(objects) + 1}\n")
    out.append("0000000000 65535 f \n")
    for off in offsets[1:]:
        out.append(f"{off:010d} 00000 n \n")
    out.append(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n")
    out.append(f"startxref\n{xref_start}\n%%EOF\n")
    return "".join(out).encode("latin-1")


@pytest.fixture
def tmp_blank_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as f:
        writer.write(f)
    return path


@pytest.fixture
def tmp_encrypted_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "locked.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt(user_password="secret", owner_password="secret")
    with path.open("wb") as f:
        writer.write(f)
    return path


def build_docx_bytes(
    *,
    body_paragraphs: list[str] | None = None,
    header_text: str | None = None,
    footer_text: str | None = None,
    footnote_text: str | None = None,
    comment_text: str | None = None,
    hidden_text: str | None = None,
    table_rows: list[list[str]] | None = None,
    title: str | None = None,
    include_metadata: bool = True,
) -> bytes:
    body_paragraphs = body_paragraphs or ["Main body paragraph."]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        content_types = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
            '<Default Extension="xml" ContentType="application/xml"/>',
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
        ]
        if header_text:
            content_types.append(
                '<Override PartName="/word/header1.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
            )
        if footer_text:
            content_types.append(
                '<Override PartName="/word/footer1.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
            )
        if footnote_text:
            content_types.append(
                '<Override PartName="/word/footnotes.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
            )
        if comment_text:
            content_types.append(
                '<Override PartName="/word/comments.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
            )
        content_types.append("</Types>")
        zf.writestr("[Content_Types].xml", "\n".join(content_types))
        if include_metadata:
            zf.writestr("docProps/core.xml", _core_xml(title))
        zf.writestr(
            "word/document.xml",
            _document_xml(
                body_paragraphs,
                hidden_text=hidden_text,
                table_rows=table_rows,
                has_header=bool(header_text),
                has_footer=bool(footer_text),
                has_footnote=bool(footnote_text),
            ),
        )
        if header_text:
            zf.writestr("word/header1.xml", _header_xml(header_text))
        if footer_text:
            zf.writestr("word/footer1.xml", _footer_xml(footer_text))
        if footnote_text:
            zf.writestr("word/footnotes.xml", _footnotes_xml(footnote_text))
        if comment_text:
            zf.writestr("word/comments.xml", _comments_xml(comment_text))
    return buf.getvalue()


def _core_xml(title: str | None) -> str:
    t = title or "Fixture"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
  <dc:title>{t}</dc:title>
  <dc:creator>AgentShield tests</dc:creator>
</cp:coreProperties>"""


def _p(text: str, *, hidden: bool = False) -> str:
    if hidden:
        return (
            f'<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:r><w:rPr><w:vanish/></w:rPr><w:t>{text}</w:t></w:r></w:p>'
        )
    return (
        f'<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:r><w:t>{text}</w:t></w:r></w:p>'
    )


def _table_xml(rows: list[list[str]]) -> str:
    row_xml = []
    for row in rows:
        cells = "".join(f"<w:tc>{_p(c)}</w:tc>" for c in row)
        row_xml.append(f"<w:tr>{cells}</w:tr>")
    return (
        '<w:tbl xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        + "".join(row_xml)
        + "</w:tbl>"
    )


def _document_xml(
    paragraphs: list[str],
    *,
    hidden_text: str | None,
    table_rows: list[list[str]] | None,
    has_header: bool,
    has_footer: bool,
    has_footnote: bool,
) -> str:
    parts = [_p(p) for p in paragraphs]
    if hidden_text:
        parts.append(_p(hidden_text, hidden=True))
    if table_rows:
        parts.append(_table_xml(table_rows))
    body = "".join(parts)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <w:body>{body}</w:body>
</w:document>"""


def _header_xml(text: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  {_p(text)}
</w:hdr>"""


def _footer_xml(text: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  {_p(text)}
</w:ftr>"""


def _footnotes_xml(text: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:footnote w:id="1">{_p(text)}</w:footnote>
</w:footnotes>"""


def _comments_xml(text: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:comment w:id="0" w:author="tester" w:date="2025-01-01T00:00:00Z">
    {_p(text)}
  </w:comment>
</w:comments>"""