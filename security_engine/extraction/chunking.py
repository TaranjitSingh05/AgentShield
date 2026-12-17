from __future__ import annotations

from security_engine.extraction.types import DocumentLocation, TextChunk, TextSegment


def segments_to_full_text(segments: list[TextSegment]) -> tuple[str, list[tuple[int, int, DocumentLocation]]]:
    """Concatenate segments; return mapping (global_start, global_end, location) per segment."""
    parts: list[str] = []
    mapping: list[tuple[int, int, DocumentLocation]] = []
    offset = 0
    for seg in segments:
        if not seg.text:
            continue
        start = offset
        parts.append(seg.text)
        offset += len(seg.text)
        if len(segments) > 1:
            parts.append("\n")
            offset += 1
        end = offset
        mapping.append((start, end, seg.location))
    return "".join(parts), mapping


def chunk_text(
    segments: list[TextSegment],
    *,
    chunk_size: int,
    overlap: int,
) -> list[TextChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be in [0, chunk_size)")

    full_text, seg_map = segments_to_full_text(segments)
    if not full_text.strip():
        return []

    chunks: list[TextChunk] = []
    step = chunk_size - overlap
    index = 0
    pos = 0
    while pos < len(full_text):
        end = min(pos + chunk_size, len(full_text))
        chunk_text_slice = full_text[pos:end]
        locs = _locations_for_range(pos, end, seg_map)
        chunks.append(
            TextChunk(
                index=index,
                text=chunk_text_slice,
                global_char_start=pos,
                global_char_end=end,
                locations=tuple(locs),
            )
        )
        index += 1
        if end >= len(full_text):
            break
        pos += step

    return chunks


def _locations_for_range(
    start: int,
    end: int,
    seg_map: list[tuple[int, int, DocumentLocation]],
) -> list[DocumentLocation]:
    found: list[DocumentLocation] = []
    for seg_start, seg_end, loc in seg_map:
        if seg_end <= start or seg_start >= end:
            continue
        found.append(loc)
    return found