from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = {
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u180e",
}
class NormalizedText:
    __slots__ = ("original", "normalized", "index_map")

    def __init__(self, original: str) -> None:
        self.original = original
        norm_chars: list[str] = []
        index_map: list[int] = []
        i = 0
        while i < len(original):
            ch = original[i]
            if ch in _ZERO_WIDTH:
                if norm_chars and norm_chars[-1] != " ":
                    j = i + 1
                    while j < len(original) and original[j] in _ZERO_WIDTH:
                        j += 1
                    if j < len(original):
                        nxt = unicodedata.normalize("NFKC", original[j])
                        if norm_chars[-1].isalnum() and nxt.isalnum():
                            norm_chars.append(" ")
                            index_map.append(i)
                i += 1
                continue
            ch = unicodedata.normalize("NFKC", ch)
            if ch.isspace():
                run_start = i
                while i < len(original):
                    c2 = original[i]
                    if c2 in _ZERO_WIDTH:
                        i += 1
                        continue
                    if not unicodedata.normalize("NFKC", c2).isspace():
                        break
                    i += 1
                if norm_chars and norm_chars[-1] != " ":
                    norm_chars.append(" ")
                    index_map.append(run_start)
                continue
            norm_chars.append(ch.lower())
            index_map.append(i)
            i += 1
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