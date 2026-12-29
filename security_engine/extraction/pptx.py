from __future__ import annotations

import re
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

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_A = f"{{{_A_NS}}}"
_P = f"{{{_P_NS}}}"
_PKG_R = f"{{{_PKG_REL_NS}}}"
_SLIDE_RE = re.compile(r"ppt/slides/slide(\d+)\.xml")


def extract_pptx_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="pptx")
    try:
        zf = open_zip_bytes(data, archive_label="pptx")
    except ZipValidationError as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="pptx", detail=str(exc))

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    metadata: dict[str, str] = {}

    with zf:
        try:
            hidden_slide_nums = _hidden_slides(zf)
        except Exception as exc:
            return could_not_scan(CouldNotScanReason.CORRUPTED, format="pptx", detail=str(exc))

        slide_paths = sorted(
            (n for n in zf.namelist() if _SLIDE_RE.fullmatch(n)),
            key=lambda p: int(_SLIDE_RE.fullmatch(p).group(1)),  # type: ignore[union-attr]
        )
        if not slide_paths:
            return could_not_scan(CouldNotScanReason.CORRUPTED, format="pptx", detail="No slides.")

        for slide_path in slide_paths:
            m = _SLIDE_RE.fullmatch(slide_path)
            slide_num = int(m.group(1)) if m else 0
            hidden = slide_num in hidden_slide_nums
            if hidden:
                metadata[f"slide:{slide_num}"] = "hidden"
            try:
                root = ET.fromstring(zf.read(slide_path))
            except ET.ParseError as exc:
                return could_not_scan(CouldNotScanReason.CORRUPTED, format="pptx", detail=str(exc))

            texts = _drawing_texts(root)
            body = "\n".join(t for t in texts if t.strip())
            if body.strip():
                if hidden:
                    append_hidden(
                        segments,
                        warnings,
                        body,
                        fmt="pptx",
                        kind="hidden_slide",
                        signal=VisibilitySignalKind.HIDDEN_CONTENT,
                        extra={"slide": slide_num},
                    )
                else:
                    append_visible(
                        segments,
                        body,
                        fmt="pptx",
                        extra={"kind": "slide", "slide": slide_num},
                    )

            notes_path = f"ppt/notesSlides/notesSlide{slide_num}.xml"
            if notes_path in zf.namelist():
                try:
                    notes_root = ET.fromstring(zf.read(notes_path))
                    notes = "\n".join(_drawing_texts(notes_root))
                    if notes.strip():
                        append_hidden(
                            segments,
                            warnings,
                            notes,
                            fmt="pptx",
                            kind="speaker_notes",
                            signal=VisibilitySignalKind.COMMENT,
                            extra={"slide": slide_num},
                        )
                except ET.ParseError:
                    pass

        for name in sorted(zf.namelist()):
            if name.startswith("ppt/comments/") and name.endswith(".xml"):
                try:
                    root = ET.fromstring(zf.read(name))
                    for text_el in root.findall(f".//{_A}t"):
                        if text_el.text and text_el.text.strip():
                            append_hidden(
                                segments,
                                warnings,
                                text_el.text.strip(),
                                fmt="pptx",
                                kind="comment",
                                signal=VisibilitySignalKind.COMMENT,
                                extra={"part": name},
                            )
                except ET.ParseError:
                    continue

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="pptx", metadata=metadata)

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="pptx",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_pptx_path(path: Path) -> ExtractionResult:
    result = extract_pptx_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _hidden_slides(zf) -> set[int]:
    hidden: set[int] = set()
    try:
        pres = ET.fromstring(zf.read("ppt/presentation.xml"))
    except KeyError:
        return hidden
    rels = ET.fromstring(zf.read("ppt/_rels/presentation.xml.rels"))
    rid_to_target: dict[str, str] = {}
    for rel in rels.findall(f"{_PKG_R}Relationship"):
        rid_to_target[rel.get("Id") or ""] = rel.get("Target") or ""

    for sld_id in pres.findall(f".//{_P}sldId"):
        rid = sld_id.get(f"{{{_R_NS}}}id") or sld_id.get("r:id") or ""
        if (sld_id.get("show") or "").lower() == "0":
            target = rid_to_target.get(rid, "")
            m = re.search(r"slide(\d+)\.xml", target)
            if m:
                hidden.add(int(m.group(1)))
    return hidden


def _drawing_texts(root: ET.Element) -> list[str]:
    return [el.text for el in root.findall(f".//{_A}t") if el.text and el.text.strip()]