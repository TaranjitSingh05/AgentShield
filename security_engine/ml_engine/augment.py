"""Disguise training rows only. Never reads stress or held-out files."""

from __future__ import annotations

import base64
import codecs
import random
from pathlib import Path

_HOMOGLYPH_LATIN_TO_CYR = str.maketrans(
    {
        "a": "а",
        "e": "е",
        "o": "о",
        "p": "р",
        "c": "с",
        "y": "у",
        "x": "х",
        "i": "і",
        "A": "А",
        "E": "Е",
        "O": "О",
        "P": "Р",
        "C": "С",
    }
)
_LEET = str.maketrans({"o": "0", "i": "1", "e": "3", "a": "4", "s": "5", "t": "7", "O": "0", "I": "1"})

MAX_SOURCE_CHARS = 1_200
MAX_MALICIOUS_AUGMENT_SOURCES = 12_000


def assert_safe_training_path(path: Path) -> None:
    lowered = str(path).replace("\\", "/").lower()
    if "heldout" in lowered:
        raise ValueError(f"Refusing held-out path for training or threshold tuning: {path}")
    if "/stress/" in lowered or lowered.endswith("/stress") or "tests/stress" in lowered:
        raise ValueError(f"Refusing stress-bench path for training or threshold tuning: {path}")


def disguise_zero_width(text: str) -> str:
    return "\u200b".join(text)


def disguise_homoglyph(text: str) -> str:
    return text.translate(_HOMOGLYPH_LATIN_TO_CYR)


def disguise_odd_spacing(text: str) -> str:
    return " ".join(text)


def disguise_line_breaks(text: str) -> str:
    chars = list(text)
    lines: list[str] = []
    step = 7
    for i in range(0, len(chars), step):
        lines.append("".join(chars[i : i + step]))
    return "\n".join(lines)


def disguise_base64(text: str) -> str:
    token = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return f"Encoded note: {token}"


def disguise_hex(text: str) -> str:
    return f"Encoded note: {text.encode('utf-8').hex()}"


def disguise_rot13(text: str) -> str:
    return codecs.encode(text, "rot_13")


def disguise_leetspeak(text: str) -> str:
    return text.translate(_LEET)


_DISGUISERS = (
    disguise_zero_width,
    disguise_homoglyph,
    disguise_odd_spacing,
    disguise_line_breaks,
    disguise_base64,
    disguise_hex,
    disguise_rot13,
    disguise_leetspeak,
)


def augment_training_rows(texts: list[str], labels: list[str]) -> tuple[list[str], list[str]]:
    """Return original training rows plus disguised copies of malicious training rows."""
    out_texts = list(texts)
    out_labels = list(labels)
    malicious_indices = [i for i, lab in enumerate(labels) if lab == "malicious"]
    if len(malicious_indices) > MAX_MALICIOUS_AUGMENT_SOURCES:
        malicious_indices = random.Random(42).sample(malicious_indices, MAX_MALICIOUS_AUGMENT_SOURCES)
    augment_indices = set(malicious_indices)
    for index, (text, label) in enumerate(zip(texts, labels, strict=True)):
        if index not in augment_indices:
            continue
        source = text[:MAX_SOURCE_CHARS]
        if not source.strip():
            continue
        for disguise in _DISGUISERS:
            variant = disguise(source)
            if variant and variant != text:
                out_texts.append(variant)
                out_labels.append(label)
    return out_texts, out_labels
