from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

from security_engine.extraction.segment_helpers import append_hidden, append_visible
from security_engine.extraction.types import (
    CouldNotScanReason,
    ExtractionResult,
    ScanOutcome,
    TextSegment,
    VisibilitySignalKind,
    VisibilityWarning,
    could_not_scan,
)
from security_engine.extraction.zip_safe import ZipValidationError, open_zip_bytes

_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_M = f"{{{_MAIN_NS}}}"
_R = f"{{{_REL_NS}}}"
_PKG_R = f"{{{_PKG_REL_NS}}}"


def extract_xlsx_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="xlsx")
    try:
        zf = open_zip_bytes(data, archive_label="xlsx")
    except ZipValidationError as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="xlsx", detail=str(exc))

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    metadata: dict[str, str] = {}

    with zf:
        try:
            shared = _read_shared_strings(zf)
            sheets = _workbook_sheets(zf)
        except Exception as exc:
            return could_not_scan(CouldNotScanReason.CORRUPTED, format="xlsx", detail=str(exc))

        if not sheets:
            return could_not_scan(CouldNotScanReason.CORRUPTED, format="xlsx", detail="No worksheets.")

        for sheet_name, sheet_path, hidden_sheet in sheets:
            if hidden_sheet:
                metadata[f"sheet:{sheet_name}"] = "hidden"
            try:
                root = ET.fromstring(zf.read(sheet_path))
            except KeyError:
                continue
            except ET.ParseError as exc:
                return could_not_scan(CouldNotScanReason.CORRUPTED, format="xlsx", detail=str(exc))

            for row_el in root.findall(f".//{_M}sheetData/{_M}row"):
                row_hidden = _truthy(row_el.get("hidden"))
                row_num = row_el.get("r") or "?"
                row_cells: list[str] = []
                for cell in row_el.findall(f"{_M}c"):
                    col_hidden = _truthy(cell.get("hidden"))
                    value = _cell_value(cell, shared)
                    if not value.strip():
                        continue
                    loc_extra = {"sheet": sheet_name, "row": row_num}
                    if hidden_sheet or row_hidden or col_hidden:
                        append_hidden(
                            segments,
                            warnings,
                            value,
                            fmt="xlsx",
                            kind="hidden_row" if row_hidden else "hidden_content",
                            signal=VisibilitySignalKind.HIDDEN_CONTENT,
                            extra=loc_extra,
                        )
                    else:
                        row_cells.append(value)
                if row_cells:
                    line = "\t".join(row_cells)
                    if hidden_sheet:
                        append_hidden(
                            segments,
                            warnings,
                            line,
                            fmt="xlsx",
                            kind="hidden_sheet",
                            signal=VisibilitySignalKind.HIDDEN_CONTENT,
                            extra={"sheet": sheet_name},
                        )
                    else:
                        append_visible(
                            segments,
                            line,
                            fmt="xlsx",
                            extra={"kind": "row", "sheet": sheet_name, "row": row_num},
                        )

            comment_path = _comments_path_for_sheet(zf, sheet_path)
            if comment_path:
                _extract_comments(zf, comment_path, sheet_name, segments, warnings)

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="xlsx", metadata=metadata)

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="xlsx",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_xlsx_path(path: Path) -> ExtractionResult:
    result = extract_xlsx_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _read_shared_strings(zf) -> list[str]:
    try:
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    out: list[str] = []
    for si in root.findall(f"{_M}si"):
        parts = [t.text or "" for t in si.findall(f".//{_M}t")]
        out.append("".join(parts))
    return out


def _workbook_sheets(zf) -> list[tuple[str, str, bool]]:
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rid_to_target: dict[str, str] = {}
    for rel in rels.findall(f"{_PKG_R}Relationship"):
        rid = rel.get("Id") or ""
        target = rel.get("Target") or ""
        if target.startswith("/"):
            path = target.lstrip("/")
        else:
            path = f"xl/{target}" if not target.startswith("xl/") else target
        rid_to_target[rid] = path

    sheets: list[tuple[str, str, bool]] = []
    for sheet in wb.findall(f".//{_M}sheet"):
        name = sheet.get("name") or "Sheet"
        rid = sheet.get(f"{_R}id") or sheet.get("r:id") or ""
        state = (sheet.get("state") or "").lower()
        hidden = state in {"hidden", "veryhidden"}
        target = rid_to_target.get(rid)
        if target:
            sheets.append((name, target, hidden))
    return sheets


def _cell_value(cell: ET.Element, shared: list[str]) -> str:
    cell_type = cell.get("t")
    v_el = cell.find(f"{_M}v")
    if v_el is None or v_el.text is None:
        is_el = cell.find(f"{_M}is")
        if is_el is not None:
            parts = [t.text or "" for t in is_el.findall(f".//{_M}t")]
            return "".join(parts)
        return ""
    raw = v_el.text
    if cell_type == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError):
            return raw
    return raw


def _comments_path_for_sheet(zf, sheet_path: str) -> str | None:
    # xl/worksheets/_rels/sheet1.xml.rels -> comments
    rel_path = sheet_path.replace("worksheets/", "worksheets/_rels/") + ".rels"
    try:
        rels = ET.fromstring(zf.read(rel_path))
    except KeyError:
        return None
    for rel in rels.findall(f"{_PKG_R}Relationship"):
        if "comments" in (rel.get("Type") or ""):
            target = rel.get("Target") or ""
            if target.startswith("/"):
                return target.lstrip("/")
            return f"xl/{target}" if not target.startswith("xl/") else target
    return None


def _extract_comments(
    zf,
    comment_path: str,
    sheet_name: str,
    segments: list[TextSegment],
    warnings: list[VisibilityWarning],
) -> None:
    try:
        root = ET.fromstring(zf.read(comment_path))
    except (KeyError, ET.ParseError):
        return
    for text_el in root.findall(f".//{_M}t"):
        if text_el.text and text_el.text.strip():
            append_hidden(
                segments,
                warnings,
                text_el.text.strip(),
                fmt="xlsx",
                kind="comment",
                signal=VisibilitySignalKind.COMMENT,
                extra={"sheet": sheet_name},
            )


def _truthy(val: str | None) -> bool:
    if not val:
        return False
    return val.lower() in {"1", "true", "hidden"}