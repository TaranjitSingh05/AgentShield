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
_STANDARD_PDF_META_KEYS = {
    "Producer",
    "Creator",
    "CreationDate",
    "ModDate",
    "Trapped",
}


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

    custom_metadata = {
        k: v
        for k, v in metadata.items()
        if k not in _STANDARD_PDF_META_KEYS and str(v).strip()
    }
    scan_metadata = custom_metadata or {}
    if scan_metadata:
        meta_text = "\n".join(f"{k}: {v}" for k, v in sorted(scan_metadata.items()) if str(v).strip())
        if meta_text.strip():
            segments.append(
                TextSegment(
                    text=meta_text,
                    location=DocumentLocation(
                        format="pdf",
                        extra={"kind": "metadata", "hidden_content": True},
                    ),
                )
            )
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.HIDDEN_CONTENT,
                    message="hidden content: PDF metadata",
                    location=DocumentLocation(
                        format="pdf",
                        extra={"kind": "metadata", "hidden_content": True},
                    ),
                )
            )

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
                    extra={"kind": "annotation", "hidden_content": True},
                ),
            )
        )
        warnings.append(
            VisibilityWarning(
                kind=VisibilitySignalKind.ANNOTATION,
                message="hidden content: PDF annotation",
                location=DocumentLocation(
                    format="pdf",
                    page_number=page_num,
                    annotation_index=annot_idx,
                    extra={"kind": "annotation", "hidden_content": True},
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
                page_text, page_warnings, hidden_bits = _page_text_and_warnings(page, page_num, chars)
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
                for hidden_text, kind in hidden_bits:
                    if hidden_text.strip():
                        segments.append(
                            TextSegment(
                                text=hidden_text,
                                location=DocumentLocation(
                                    format="pdf",
                                    page_number=page_num,
                                    extra={"kind": kind, "hidden_content": True},
                                ),
                            )
                        )
                if not page_text.strip() and not chars:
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

    if not any(s.text.strip() for s in segments):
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
) -> tuple[str, list[VisibilityWarning], list[tuple[str, str]]]:
    warnings: list[VisibilityWarning] = []
    hidden_bits: list[tuple[str, str]] = []
    if not chars:
        return "", warnings, hidden_bits

    ordered = sorted(chars, key=lambda c: (round(c.get("top", 0), 1), c.get("x0", 0)))
    text_parts: list[str] = []
    hidden_run: list[str] = []
    tiny_run: list[str] = []
    last_top: float | None = None

    def _flush_hidden() -> None:
        blob = "".join(hidden_run).strip()
        hidden_run.clear()
        if blob:
            hidden_bits.append((blob, "invisible_text"))
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.HIDDEN_CONTENT,
                    message="hidden content: PDF invisible text",
                    location=DocumentLocation(
                        format="pdf",
                        page_number=page_num,
                        extra={"kind": "invisible_text", "hidden_content": True},
                    ),
                )
            )

    def _flush_tiny() -> None:
        blob = "".join(tiny_run).strip()
        tiny_run.clear()
        if blob:
            hidden_bits.append((blob, "tiny_text"))
            warnings.append(
                VisibilityWarning(
                    kind=VisibilitySignalKind.HIDDEN_CONTENT,
                    message="hidden content: PDF tiny text",
                    location=DocumentLocation(
                        format="pdf",
                        page_number=page_num,
                        extra={"kind": "tiny_text", "hidden_content": True},
                    ),
                )
            )

    for ch in ordered:
        char = ch.get("text") or ""
        if not char:
            continue
        size = float(ch.get("size") or 0)
        render_mode = ch.get("render_mode")
        invisible = render_mode == _INVISIBLE_RENDER_MODE or _is_near_white(ch)
        tiny = 0 < size < EXTREMELY_SMALL_FONT_SIZE_PT
        if invisible:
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
                        extra={"char": char, "size": size, "hidden_content": True},
                    ),
                    details={"render_mode": render_mode},
                )
            )
            hidden_run.append(char)
        else:
            _flush_hidden()
        if tiny:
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
                        extra={"char": char, "size": size, "hidden_content": True},
                    ),
                )
            )
            tiny_run.append(char)
        else:
            _flush_tiny()

        top = float(ch.get("top", 0))
        if last_top is not None and abs(top - last_top) > 5:
            text_parts.append("\n")
        text_parts.append(char)
        last_top = top

    _flush_hidden()
    _flush_tiny()
    return "".join(text_parts), warnings, hidden_bits


def _is_near_white(ch: dict[str, Any]) -> bool:
    color = ch.get("non_stroking_color")
    if color is None:
        return False
    try:
        if isinstance(color, (int, float)):
            return float(color) >= 0.95
        if isinstance(color, (list, tuple)) and color:
            vals = [float(v) for v in color]
            return all(v >= 0.95 for v in vals)
    except (TypeError, ValueError):
        return False
    return False