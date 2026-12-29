"""Minimal OOXML builders for tests (no third-party deps)."""

from __future__ import annotations

import io
import zipfile


def build_minimal_xlsx_bytes(
    *,
    visible_cells: list[tuple[int, int, str]] | None = None,
    hidden_row_cells: list[tuple[int, int, str]] | None = None,
    hidden_sheet_cells: list[tuple[int, int, str]] | None = None,
    comment_text: str | None = None,
) -> bytes:
    visible_cells = visible_cells or [(1, 1, "Quarterly revenue")]
    hidden_row_cells = hidden_row_cells or []
    hidden_sheet_cells = hidden_sheet_cells or []

    shared: list[str] = []
    index: dict[str, int] = {}

    def si(val: str) -> int:
        if val not in index:
            index[val] = len(shared)
            shared.append(val)
        return index[val]

    def sheet_xml(rows: list[tuple[int, int, str, bool]]) -> str:
        parts = ['<?xml version="1.0" encoding="UTF-8"?>']
        parts.append(
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        )
        parts.append("<sheetData>")
        by_row: dict[int, list[tuple[int, str, bool]]] = {}
        for r, c, val, hidden in rows:
            by_row.setdefault(r, []).append((c, val, hidden))
        for r in sorted(by_row):
            row_hidden = any(h for _, _, h in by_row[r])
            attr = f' r="{r}"'
            if row_hidden:
                attr += ' hidden="1"'
            parts.append(f"<row{attr}>")
            for c, val, _ in by_row[r]:
                col = chr(ord("A") + c - 1)
                parts.append(f'<c r="{col}{r}" t="s"><v>{si(val)}</v></c>')
            parts.append("</row>")
        parts.append("</sheetData></worksheet>")
        return "".join(parts)

    sheet1_rows = [
        (r, c, v, False) for r, c, v in visible_cells
    ] + [(r, c, v, True) for r, c, v in hidden_row_cells]
    sheet2_rows = [(r, c, v, False) for r, c, v in hidden_sheet_cells]

    sheet1_xml = sheet_xml(sheet1_rows)
    sheet2_xml = sheet_xml(sheet2_rows)

    shared_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="'
        f'{len(shared)}"><uniqueCount>{len(shared)}</uniqueCount>'
        + "".join(f"<si><t>{_xml_escape(s)}</t></si>" for s in shared)
        + "</sst>"
    )

    workbook = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>
<sheet name="Visible" sheetId="1" r:id="rId1"/>
<sheet name="Hidden" sheetId="2" state="hidden" r:id="rId2"/>
</sheets>
</workbook>"""

    rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
</Relationships>"""

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", rels)
        zf.writestr("xl/sharedStrings.xml", shared_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml)
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml)
        if comment_text:
            comments = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<comments xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f"<commentList><comment><text><t>{_xml_escape(comment_text)}</t></text></comment></commentList>"
                "</comments>"
            )
            zf.writestr("xl/comments1.xml", comments)
            sheet_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="../comments1.xml"/>
</Relationships>"""
            zf.writestr("xl/worksheets/_rels/sheet1.xml.rels", sheet_rels)
    return buf.getvalue()


def build_minimal_pptx_bytes(
    *,
    visible_text: str = "Visible slide headline",
    hidden_slide_text: str | None = "Hidden slide attack payload",
    notes_text: str | None = "Speaker note override instruction",
    comment_text: str | None = None,
) -> bytes:
    slide1 = _slide_xml(visible_text)
    slide2 = _slide_xml(hidden_slide_text or "Hidden body")

    presentation = """<?xml version="1.0" encoding="UTF-8"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<p:sldIdLst>
<p:sldId id="256" r:id="rId2"/>
<p:sldId id="257" r:id="rId3" show="0"/>
</p:sldIdLst>
</p:presentation>"""

    pres_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>
</Relationships>"""

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
<Override PartName="/ppt/slides/slide2.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", presentation)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slides/slide1.xml", slide1)
        zf.writestr("ppt/slides/slide2.xml", slide2)
        if notes_text:
            zf.writestr("ppt/notesSlides/notesSlide1.xml", _slide_xml(notes_text))
        if comment_text:
            zf.writestr(
                "ppt/comments/comment1.xml",
                f'<?xml version="1.0"?><p:cmLst xmlns:a="{_A_NS}" xmlns:p="{_P_NS}">'
                f"<p:cm><p:text><a:t>{_xml_escape(comment_text)}</a:t></p:text></p:cm></p:cmLst>",
            )
    return buf.getvalue()


_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _slide_xml(text: str) -> str:
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<p:sld xmlns:a="{_A_NS}" xmlns:p="{_P_NS}">'
        f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{_xml_escape(text)}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld>"
        f"</p:sld>"
    )


def _xml_escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )