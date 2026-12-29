from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from security_engine.extraction.zip_safe import ZipValidationError, open_zip_bytes
from security_engine.extraction.types import (
    CouldNotScanReason,
    DocumentLocation,
    ExtractionResult,
    ScanOutcome,
    TextSegment,
    VisibilitySignalKind,
    VisibilityWarning,
    could_not_scan,
)

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_W = f"{{{_W_NS}}}"
_TAGS = {
    "p": f"{_W}p",
    "r": f"{_W}r",
    "t": f"{_W}t",
    "tab": f"{_W}tab",
    "br": f"{_W}br",
    "tbl": f"{_W}tbl",
    "tr": f"{_W}tr",
    "tc": f"{_W}tc",
    "vanish": f"{_W}vanish",
    "footnote": f"{_W}footnote",
    "endnote": f"{_W}endnote",
    "comment": f"{_W}comment",
    "sz": f"{_W}sz",
    "szCs": f"{_W}szCs",
    "color": f"{_W}color",
    "highlight": f"{_W}highlight",
}
_WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_TINY_HALF_POINTS = 4  # 2pt


def extract_docx_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="docx")

    try:
        zf = open_zip_bytes(data, archive_label="docx")
    except ZipValidationError as exc:
        return could_not_scan(
            CouldNotScanReason.CORRUPTED, format="docx", detail=str(exc)
        )

    warnings: list[VisibilityWarning] = []
    segments: list[TextSegment] = []
    metadata: dict[str, str] = {}

    try:
        metadata.update(_read_core_metadata(zf))
        metadata.update(_read_app_metadata(zf))
    except Exception:
        pass

    part_names = _docx_parts(zf)
    if not part_names:
        return could_not_scan(
            CouldNotScanReason.CORRUPTED,
            format="docx",
            detail="Not a valid DOCX package.",
        )

    if metadata:
        meta_text = "\n".join(f"{k}: {v}" for k, v in sorted(metadata.items()))
        segments.append(
            TextSegment(
                text=meta_text,
                location=DocumentLocation(
                    format="docx",
                    docx_part="metadata",
                    docx_part_index=0,
                    extra={"kind": "metadata", "hidden_content": True},
                ),
            )
        )
        warnings.append(
            VisibilityWarning(
                kind=VisibilitySignalKind.HIDDEN_CONTENT,
                message="hidden content: DOCX metadata",
                location=DocumentLocation(
                    format="docx",
                    docx_part="metadata",
                    extra={"kind": "metadata", "hidden_content": True},
                ),
            )
        )

    for part_index, name in enumerate(part_names):
        part_kind = _classify_part(name)
        try:
            root = ET.fromstring(zf.read(name))
        except Exception:
            continue
        parents = _parent_map(root)
        part_segments, part_warnings = _extract_from_ooxml(
            root,
            parents=parents,
            part_kind=part_kind,
            part_index=part_index,
            part_path=name,
        )
        segments.extend(part_segments)
        warnings.extend(part_warnings)

    if not any(s.text.strip() for s in segments):
        return could_not_scan(
            CouldNotScanReason.EMPTY,
            format="docx",
            metadata=metadata,
        )

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="docx",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_docx_path(path: Path) -> ExtractionResult:
    data = path.read_bytes()
    result = extract_docx_bytes(data)
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _docx_parts(zf: zipfile.ZipFile) -> list[str]:
    names = zf.namelist()
    order: list[str] = []

    def add(pattern: str) -> None:
        for n in sorted(names):
            if re.fullmatch(pattern, n):
                order.append(n)

    add(r"word/document\.xml")
    add(r"word/header\d*\.xml")
    add(r"word/footer\d*\.xml")
    add(r"word/footnotes\.xml")
    add(r"word/endnotes\.xml")
    add(r"word/comments\.xml")
    return order


def _classify_part(name: str) -> str:
    if name == "word/document.xml":
        return "body"
    if name.startswith("word/header"):
        return "header"
    if name.startswith("word/footer"):
        return "footer"
    if name == "word/footnotes.xml":
        return "footnote"
    if name == "word/endnotes.xml":
        return "endnote"
    if name == "word/comments.xml":
        return "comment"
    return "other"


def _parent_map(root: ET.Element) -> dict[ET.Element, ET.Element]:
    parents: dict[ET.Element, ET.Element] = {}
    for parent in root.iter():
        for child in parent:
            parents[child] = parent
    return parents


def _read_core_metadata(zf: zipfile.ZipFile) -> dict[str, str]:
    out: dict[str, str] = {}
    if "docProps/core.xml" not in zf.namelist():
        return out
    root = ET.fromstring(zf.read("docProps/core.xml"))
    for child in root:
        tag = child.tag.split("}")[-1]
        if child.text and child.text.strip():
            out[f"core:{tag}"] = child.text.strip()
    return out


def _read_app_metadata(zf: zipfile.ZipFile) -> dict[str, str]:
    out: dict[str, str] = {}
    if "docProps/app.xml" not in zf.namelist():
        return out
    root = ET.fromstring(zf.read("docProps/app.xml"))
    for child in root:
        tag = child.tag.split("}")[-1]
        if child.text and child.text.strip():
            out[f"app:{tag}"] = child.text.strip()
    return out


def _extract_from_ooxml(
    root: ET.Element,
    *,
    parents: dict[ET.Element, ET.Element],
    part_kind: str,
    part_index: int,
    part_path: str,
) -> tuple[list[TextSegment], list[VisibilityWarning]]:
    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []

    if part_kind == "comment":
        for comment in root.iter(_TAGS["comment"]):
            text, block_warnings = _paragraphs_under(comment, part_kind, part_index, part_path)
            if text.strip():
                segments.append(
                    TextSegment(
                        text=text,
                        location=DocumentLocation(
                            format="docx",
                            docx_part="comment",
                            docx_part_index=part_index,
                            extra={"part_path": part_path, "kind": "comment", "hidden_content": True},
                        ),
                    )
                )
                warnings.append(
                    VisibilityWarning(
                        kind=VisibilitySignalKind.COMMENT,
                        message="hidden content: DOCX comment",
                        location=DocumentLocation(
                            format="docx",
                            docx_part="comment",
                            extra={"kind": "comment", "hidden_content": True},
                        ),
                    )
                )
            warnings.extend(block_warnings)
        return segments, warnings

    if part_kind in {"footnote", "endnote"}:
        note_tag = _TAGS["footnote"] if part_kind == "footnote" else _TAGS["endnote"]
        for note in root.iter(note_tag):
            text, block_warnings = _paragraphs_under(note, part_kind, part_index, part_path)
            if text.strip():
                segments.append(
                    TextSegment(
                        text=text,
                        location=DocumentLocation(
                            format="docx",
                            docx_part=part_kind,
                            docx_part_index=part_index,
                            extra={"part_path": part_path},
                        ),
                    )
                )
            warnings.extend(block_warnings)
        return segments, warnings

    for table in root.iter(_TAGS["tbl"]):
        table_text, table_warnings = _table_text(table, part_kind, part_index, part_path)
        if table_text.strip():
            segments.append(
                TextSegment(
                    text=table_text,
                    location=DocumentLocation(
                        format="docx",
                        docx_part=part_kind,
                        docx_part_index=part_index,
                        extra={"part_path": part_path, "kind": "table"},
                    ),
                )
            )
        warnings.extend(table_warnings)

    for para in root.iter(_TAGS["p"]):
        if _has_ancestor(para, parents, {_TAGS["tbl"], _TAGS["footnote"], _TAGS["endnote"]}):
            continue
        text, block_warnings = _runs_in_element(para, part_kind, part_index, part_path)
        if text.strip():
            segments.append(
                TextSegment(
                    text=text,
                    location=DocumentLocation(
                        format="docx",
                        docx_part=part_kind,
                        docx_part_index=part_index,
                        extra={"part_path": part_path, "kind": "paragraph"},
                    ),
                )
            )
        warnings.extend(block_warnings)

    for alt in _alt_texts(root):
        segments.append(
            TextSegment(
                text=alt,
                location=DocumentLocation(
                    format="docx",
                    docx_part=part_kind,
                    docx_part_index=part_index,
                    extra={"part_path": part_path, "kind": "alt_text", "hidden_content": True},
                ),
            )
        )
        warnings.append(
            VisibilityWarning(
                kind=VisibilitySignalKind.ALT_TEXT,
                message="hidden content: DOCX alt text",
                location=DocumentLocation(
                    format="docx",
                    docx_part=part_kind,
                    extra={"kind": "alt_text", "hidden_content": True},
                ),
            )
        )

    return segments, warnings


def _has_ancestor(
    element: ET.Element,
    parents: dict[ET.Element, ET.Element],
    tags: set[str],
) -> bool:
    current: ET.Element | None = element
    while current is not None:
        if current.tag in tags:
            return True
        current = parents.get(current)
    return False


def _paragraphs_under(
    container: ET.Element, part_kind: str, part_index: int, part_path: str
) -> tuple[str, list[VisibilityWarning]]:
    chunks: list[str] = []
    warnings: list[VisibilityWarning] = []
    for para in container.iter(_TAGS["p"]):
        text, block_warnings = _runs_in_element(para, part_kind, part_index, part_path)
        if text:
            chunks.append(text)
        warnings.extend(block_warnings)
    return "\n".join(chunks), warnings


def _table_text(
    table: ET.Element, part_kind: str, part_index: int, part_path: str
) -> tuple[str, list[VisibilityWarning]]:
    rows_out: list[str] = []
    warnings: list[VisibilityWarning] = []
    for row in table.findall(_TAGS["tr"]):
        cells: list[str] = []
        for cell in row.findall(_TAGS["tc"]):
            cell_parts: list[str] = []
            for para in cell.findall(_TAGS["p"]):
                text, block_warnings = _runs_in_element(para, part_kind, part_index, part_path)
                if text:
                    cell_parts.append(text)
                warnings.extend(block_warnings)
            cells.append(" ".join(cell_parts))
        rows_out.append(" | ".join(cells))
    return "\n".join(rows_out), warnings


def _runs_in_element(
    para: ET.Element, part_kind: str, part_index: int, part_path: str
) -> tuple[str, list[VisibilityWarning]]:
    warnings: list[VisibilityWarning] = []
    pieces: list[str] = []
    for run in para.findall(_TAGS["r"]):
        hidden = any(el.tag == _TAGS["vanish"] for el in run.iter())
        tiny = _run_is_tiny(run)
        white = _run_is_white(run)
        text = _run_text(run)
        if not text:
            continue
        pieces.append(text)
        if hidden or tiny or white:
            kind = "hidden_docx_run" if hidden else ("tiny_text" if tiny else "invisible_text")
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.HIDDEN_DOCX_RUN if hidden else VisibilitySignalKind.HIDDEN_CONTENT,
                    message=(
                        "hidden content: DOCX "
                        + ("hidden run" if hidden else ("tiny text" if tiny else "white text"))
                    ),
                    location=DocumentLocation(
                        format="docx",
                        docx_part=part_kind,
                        docx_part_index=part_index,
                        extra={
                            "part_path": part_path,
                            "snippet": text[:80],
                            "kind": kind,
                            "hidden_content": True,
                        },
                    ),
                )
            )
    return "".join(pieces), warnings


def _run_is_tiny(run: ET.Element) -> bool:
    for el in run.iter():
        if el.tag in {_TAGS["sz"], _TAGS["szCs"]}:
            raw = el.get(f"{_W}val") or el.get("val")
            try:
                if raw is not None and int(raw) <= _TINY_HALF_POINTS:
                    return True
            except ValueError:
                continue
    return False


def _run_is_white(run: ET.Element) -> bool:
    for el in run.iter():
        if el.tag == _TAGS["color"]:
            raw = (el.get(f"{_W}val") or el.get("val") or "").lower()
            if raw in {"ffffff", "fff", "white"}:
                return True
    return False


def _alt_texts(root: ET.Element) -> list[str]:
    found: list[str] = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag in {"docPr", "cNvPr"}:
            for attr in ("descr", "title", "name"):
                val = (el.get(attr) or "").strip()
                if val and val not in found:
                    found.append(val)
        descr = el.get("descr") or el.get(f"{{{_WP_NS}}}descr")
        if descr and descr.strip() and descr.strip() not in found:
            found.append(descr.strip())
    return found


def _run_text(run: ET.Element) -> str:
    parts: list[str] = []
    for child in run:
        if child.tag == _TAGS["t"] and child.text:
            parts.append(child.text)
        elif child.tag == _TAGS["tab"]:
            parts.append("\t")
        elif child.tag == _TAGS["br"]:
            parts.append("\n")
    return "".join(parts)