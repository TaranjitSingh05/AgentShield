from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pdfplumber
from pypdf import PdfReader
from pypdf.errors import PdfReadError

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

# Points; flagged as warning only.
EXTREMELY_SMALL_FONT_SIZE_PT = 2.0
# PDF text rendering mode 3 = invisible.
_INVISIBLE_RENDER_MODE = 3


def extract_pdf_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="pdf")

    metadata: dict[str, Any] = {}
    warnings: list[VisibilityWarning] = []
    segments: list[TextSegment] = []

    try:
        reader = PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        return could_not_scan(
            CouldNotScanReason.CORRUPTED, format="pdf", detail=str(exc)
        )

    if getattr(reader, "is_encrypted", False):
        try:
            unlocked = reader.decrypt("")
        except Exception:
            unlocked = 0
        if unlocked == 0:
            return could_not_scan(
                CouldNotScanReason.ENCRYPTED,
                format="pdf",
                detail="PDF requires a password to read.",
            )

    try:
        info = reader.metadata
        if info:
            for key, val in info.items():
                if val is not None:
                    metadata[str(key).lstrip("/")] = str(val)
    except Exception:
        pass

    annotation_texts: list[tuple[int, int, str]] = []
    try:
        for page_idx, page in enumerate(reader.pages):
            page_num = page_idx + 1
            annots = page.get("/Annots")
            if not annots:
                continue
            annot_list = annots.get_object() if hasattr(annots, "get_object") else annots
            for annot_idx, annot_ref in enumerate(annot_list):
                try:
                    annot = annot_ref.get_object()
                    contents = annot.get("/Contents")
                    if contents:
                        annotation_texts.append((page_num, annot_idx, str(contents)))
                except Exception:
                    continue
    except Exception:
        pass

    for page_num, annot_idx, content in annotation_texts:
        segments.append(
            TextSegment(
                text=content,
                location=DocumentLocation(
                    format="pdf",
                    page_number=page_num,
                    annotation_index=annot_idx,
                    extra={"kind": "annotation"},
                ),
            )
        )

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            total_chars = 0
            for page_idx, page in enumerate(pdf.pages):
                page_num = page_idx + 1
                chars = page.chars or []
                if chars:
                    total_chars += len(chars)
                page_text, page_warnings = _page_text_and_warnings(page, page_num, chars)
                warnings.extend(page_warnings)
                if page_text.strip():
                    segments.append(
                        TextSegment(
                            text=page_text,
                            location=DocumentLocation(
                                format="pdf",
                                page_number=page_num,
                                docx_part="body",
                            ),
                        )
                    )
                elif not chars:
                    layout_text = page.extract_text() or ""
                    if layout_text.strip():
                        segments.append(
                            TextSegment(
                                text=layout_text,
                                location=DocumentLocation(
                                    format="pdf",
                                    page_number=page_num,
                                    docx_part="body",
                                    extra={"extracted_via": "layout_fallback"},
                                ),
                            )
                        )
                        total_chars += len(layout_text)
    except PdfReadError as exc:
        return could_not_scan(
            CouldNotScanReason.CORRUPTED, format="pdf", detail=str(exc)
        )
    except Exception as exc:
        return could_not_scan(
            CouldNotScanReason.CORRUPTED, format="pdf", detail=str(exc)
        )

    if not segments:
        return could_not_scan(
            CouldNotScanReason.IMAGE_ONLY,
            format="pdf",
            detail="No extractable text or annotations found.",
            metadata=metadata,
        )

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="pdf",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_pdf_path(path: Path) -> ExtractionResult:
    data = path.read_bytes()
    result = extract_pdf_bytes(data)
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _page_text_and_warnings(
    page: Any, page_num: int, chars: list[dict[str, Any]]
) -> tuple[str, list[VisibilityWarning]]:
    warnings: list[VisibilityWarning] = []
    if not chars:
        return "", warnings

    ordered = sorted(chars, key=lambda c: (round(c.get("top", 0), 1), c.get("x0", 0)))
    text_parts: list[str] = []
    last_top: float | None = None

    for ch in ordered:
        char = ch.get("text") or ""
        if not char:
            continue
        size = float(ch.get("size") or 0)
        render_mode = ch.get("render_mode")
        if render_mode == _INVISIBLE_RENDER_MODE:
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.INVISIBLE_TEXT,
                    message=(
                        "Text may be invisible on this PDF page (render mode or color). "
                        "Warning signal only, not proof of an attack."
                    ),
                    location=DocumentLocation(
                        format="pdf",
                        page_number=page_num,
                        extra={"char": char, "size": size},
                    ),
                    details={"render_mode": render_mode},
                )
            )
        elif 0 < size < EXTREMELY_SMALL_FONT_SIZE_PT:
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.EXTREMELY_SMALL_TEXT,
                    message=(
                        f"Extremely small text (~{size:.2f}pt) detected on page. "
                        "Warning signal only, not proof of an attack."
                    ),
                    location=DocumentLocation(
                        format="pdf",
                        page_number=page_num,
                        extra={"char": char, "size": size},
                    ),
                )
            )

        top = float(ch.get("top", 0))
        if last_top is not None and abs(top - last_top) > 5:
            text_parts.append("\n")
        text_parts.append(char)
        last_top = top

    return "".join(text_parts), warnings