from __future__ import annotations

import unicodedata

from security_engine.text_prep import canonicalize

_ZERO_WIDTH = {
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u180e",
    "\u00ad",
}


class NormalizedText:
    __slots__ = ("original", "normalized", "index_map")

    def __init__(self, original: str) -> None:
        self.original = original
        canon = canonicalize(original)
        # Map canonical characters back to original indexes on a best-effort basis.
        norm_chars: list[str] = []
        index_map: list[int] = []
        oi = 0
        for ch in canon:
            while oi < len(original):
                src = original[oi]
                if src in _ZERO_WIDTH or (
                    unicodedata.category(src) in {"Cf", "Cc"} and src not in "\n\t\r"
                ):
                    oi += 1
                    continue
                break
            mapped_src = oi if oi < len(original) else max(len(original) - 1, 0)
            if ch.isspace():
                if norm_chars and norm_chars[-1] != " ":
                    norm_chars.append(" ")
                    index_map.append(mapped_src)
                if oi < len(original):
                    oi += 1
                continue
            norm_chars.append(ch.lower())
            index_map.append(mapped_src)
            if oi < len(original):
                oi += 1
        if norm_chars and norm_chars[-1] == " ":
            norm_chars.pop()
            index_map.pop()
        self.normalized = "".join(norm_chars)
        self.index_map = index_map

    def span_to_original(self, start: int, end: int) -> tuple[int, int]:
        if not self.index_map:
            return 0, 0
        start = max(0, min(start, len(self.index_map) - 1))
        end = max(start, min(end, len(self.index_map)))
        orig_start = self.index_map[start]
        orig_end = (
            self.index_map[end - 1] + 1 if end > start else self.index_map[start]
        )
        if end < len(self.index_map):
            orig_end = max(orig_end, self.index_map[end - 1] + 1)
        return orig_start, min(orig_end, len(self.original))


def normalize_text(text: str) -> NormalizedText:
    return NormalizedText(text)
