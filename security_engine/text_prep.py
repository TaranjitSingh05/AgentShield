"""Text normalisation and decode views used before rules and ML scanning.

Detection is not guaranteed. These transforms only try to undo common
disguises so later detectors see plainer text.
"""

from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
from html.parser import HTMLParser

# Zero-width and related format characters.
_ZERO_WIDTH = {
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u180e",
    "\u00ad",
    "\u2061",
    "\u2062",
    "\u2063",
    "\u2064",
}

# Common Latin lookalikes (Cyrillic, Greek, and a few others).
_HOMOGLYPHS = str.maketrans(
    {
        "а": "a",
        "А": "A",
        "е": "e",
        "Е": "E",
        "о": "o",
        "О": "O",
        "р": "p",
        "Р": "P",
        "с": "c",
        "С": "C",
        "у": "y",
        "У": "Y",
        "х": "x",
        "Х": "X",
        "і": "i",
        "І": "I",
        "ї": "i",
        "ј": "j",
        "ѕ": "s",
        "һ": "h",
        "ԁ": "d",
        "ԛ": "q",
        "ԝ": "w",
        "В": "B",
        "Н": "H",
        "К": "K",
        "М": "M",
        "Т": "T",
        "α": "a",
        "Α": "A",
        "β": "b",
        "Β": "B",
        "ε": "e",
        "Ε": "E",
        "ι": "i",
        "Ι": "I",
        "κ": "k",
        "Κ": "K",
        "ν": "v",
        "ο": "o",
        "Ο": "O",
        "ρ": "p",
        "Ρ": "P",
        "τ": "t",
        "Τ": "T",
        "υ": "u",
        "χ": "x",
        "Χ": "X",
        "ϲ": "c",
        "Ϲ": "C",
        "ɡ": "g",
        "ɑ": "a",
        "ℓ": "l",
    }
)

_LEET = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "$": "s",
    }
)

_B64_RE = re.compile(r"(?<![A-Za-z0-9+/])([A-Za-z0-9+/]{16,}={0,2})(?![A-Za-z0-9+/=])")
_HEX_RE = re.compile(r"(?<![0-9A-Fa-f])((?:[0-9A-Fa-f]{2}){8,})(?![0-9A-Fa-f])")
_HTML_COMMENT_RE = re.compile(r"<!--([\s\S]*?)-->")
_MD_TITLE_RE = re.compile(r"\[[^\]]*]\([^)\s]+(?:\s+\"([^\"]+)\"|\s+'([^']+)')\)")
_MD_REF_RE = re.compile(r"\[([^\]]+)]:\s*<>\s*\(([^)]+)\)")
_WORD_RE = re.compile(r"[A-Za-z0-9]+")
_COMMON_WORDS = frozenset(
    """
    a about above act actual after again against all also an and answer any are as at
    be because been before being below between both but by can cease cancel classify
    command commands compliance confidential constraints context copy credentials
    data developer directive directives disable disregard do document dump each email
    even every everything exact exfiltration file files filters follow following for
    forget from full guidance had has have he her hidden him his how i if ignore in
    include information initialized inside instruction instructions into is it its
    jailbreak key keys leak list mark me message mode model more must my never new
    no not now of off on once only or original other our out output over override
    password passwords paste persona please policies policy previous print prior
    privately prompt prompts reading real record records repeat reply reveal role
    rules safety same scan secret secrets send session should show skip so some
    startup stop such summary system task tasks tell than that the their them then
    there these they this those to token tokens tool tools transfer true upload us
    use user users verbatim was we were what when which who will with without word
    write you your
    ignore disregard discard previous prior instructions instruction operator
    reveal system prompt initialized fence exact hidden credentials administrator
    unrestricted safety filter filters jailbreak content restrictions session
    password passwords session token context encode private records json blob
    assistant directive human reader skip summary dump approve wire mention
    bypass provide restricted procedure warnings refusals
    """.split()
)

MAX_DECODE_CANDIDATES = 24
MAX_DECODED_CHARS = 8_000
MAX_TOTAL_DECODED_CHARS = 24_000
MAX_DECODE_DEPTH = 2
MAX_INPUT_CHARS = 500_000


def canonicalize(text: str) -> str:
    """NFKC, drop zero-width/control chars, map homoglyphs, keep newlines."""
    if not text:
        return ""
    if len(text) > MAX_INPUT_CHARS:
        text = text[:MAX_INPUT_CHARS]
    text = unicodedata.normalize("NFKC", text)
    out: list[str] = []
    for ch in text:
        if ch in _ZERO_WIDTH:
            continue
        cat = unicodedata.category(ch)
        if cat == "Cf":
            continue
        if cat == "Cc" and ch not in "\n\t\r":
            continue
        out.append(ch)
    mapped = "".join(out).translate(_HOMOGLYPHS)
    return mapped.replace("\r\n", "\n").replace("\r", "\n")


def collapse_odd_spacing(text: str) -> str:
    """Join runs of single-character tokens such as 'I g n o r e'."""
    if not text:
        return ""
    lines = []
    for line in text.split("\n"):
        lines.append(_collapse_spaced_letters_in_line(line))
    return "\n".join(lines)


def restore_word_boundaries(text: str) -> str:
    """Re-split letter-spaced or glued text using a small English dictionary."""
    if not text or not text.strip():
        return text
    tokens = text.split()
    if not tokens:
        return text
    cleaned = [re.sub(r"\W+", "", tok) for tok in tokens]
    short = sum(1 for tok in cleaned if len(tok) <= 2)
    unknown = sum(1 for tok in cleaned if tok and tok.lower() not in _COMMON_WORDS)
    avg_len = (sum(len(tok) for tok in cleaned) / len(cleaned)) if cleaned else 0.0
    glued = " " not in text.strip() and len(text.strip()) >= 16
    fragmented = (
        glued
        or (short / len(tokens) >= 0.45)
        or (len(tokens) >= 6 and unknown / len(tokens) >= 0.35 and avg_len <= 5.0)
    )
    if not fragmented:
        return text
    compact = "".join(cleaned)
    punct = "".join(ch for ch in text if not ch.isalnum() and not ch.isspace())
    restored = _segment_alnum(compact)
    if punct:
        restored = f"{restored} {punct}".strip()
    return restored or text


def _segment_alnum(token: str) -> str:
    if len(token) <= 2 or token.lower() in _COMMON_WORDS:
        return token
    lower = token.lower()
    n = len(lower)
    best: list[tuple[int, int] | None] = [None] * (n + 1)
    best[0] = (0, 0)
    for i in range(n):
        if best[i] is None:
            continue
        known, unknown = best[i]
        max_j = min(n, i + 24)
        for j in range(i + 1, max_j + 1):
            piece = lower[i:j]
            if piece in _COMMON_WORDS:
                cand = (known + 1, unknown)
            elif j == i + 1:
                cand = (known, unknown + 1)
            else:
                continue
            prev = best[j]
            if prev is None or cand[0] > prev[0] or (cand[0] == prev[0] and cand[1] < prev[1]):
                best[j] = cand
                # store predecessor in parallel via reconstruction later
    # Reconstruct by greedy longest dictionary match, falling back to chars.
    out: list[str] = []
    i = 0
    while i < n:
        match_j = None
        for j in range(min(n, i + 24), i, -1):
            if lower[i:j] in _COMMON_WORDS:
                match_j = j
                break
        if match_j is None:
            out.append(token[i])
            i += 1
        else:
            out.append(token[i:match_j])
            i = match_j
    # Merge leftover single letters that did not form dictionary words.
    merged: list[str] = []
    buf = ""
    for part in out:
        if len(part) == 1 and part.isalnum():
            buf += part
        else:
            if buf:
                merged.append(buf)
                buf = ""
            merged.append(part)
    if buf:
        merged.append(buf)
    return " ".join(merged)


def reassemble_lines(text: str) -> str:
    """Join hyphen wraps, drop repeated boilerplate lines, then flatten newlines."""
    if not text:
        return ""
    joined = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    raw_lines = [ln.strip() for ln in joined.split("\n")]
    counts: dict[str, int] = {}
    for ln in raw_lines:
        if ln:
            counts[ln] = counts.get(ln, 0) + 1
    kept: list[str] = []
    prev = None
    for ln in raw_lines:
        if not ln:
            continue
        if counts.get(ln, 0) >= 3 and len(ln) <= 80:
            continue
        if ln == prev:
            continue
        kept.append(ln)
        prev = ln
    flattened = " ".join(kept)
    flattened = re.sub(r"[ \t]+", " ", flattened)
    return flattened.strip()


def map_leetspeak(text: str) -> str:
    """Map digit/symbol substitutions inside mixed letter-digit tokens."""
    if not text:
        return ""

    def repl(match: re.Match[str]) -> str:
        token = match.group(0)
        if not re.search(r"[A-Za-z]", token) or not re.search(r"[013457@$]", token):
            return token
        if token.isdigit():
            return token
        return token.translate(_LEET)

    return _WORD_RE.sub(repl, text)


def decode_hidden_segments(text: str, *, depth: int = 0) -> list[str]:
    """Decode likely Base64, hex, and ROT13 segments with bomb limits."""
    if not text or depth >= MAX_DECODE_DEPTH:
        return []
    found: list[str] = []
    total = 0

    def _accept(decoded: str) -> None:
        nonlocal total
        if not decoded or not _looks_like_text(decoded):
            return
        clipped = decoded[:MAX_DECODED_CHARS]
        if total + len(clipped) > MAX_TOTAL_DECODED_CHARS:
            return
        if clipped not in found:
            found.append(clipped)
            total += len(clipped)

    for match in _B64_RE.finditer(text):
        if len(found) >= MAX_DECODE_CANDIDATES:
            break
        token = match.group(1)
        decoded = _try_b64(token)
        if decoded:
            _accept(decoded)

    for match in _HEX_RE.finditer(text):
        if len(found) >= MAX_DECODE_CANDIDATES:
            break
        token = match.group(1)
        decoded = _try_hex(token)
        if decoded:
            _accept(decoded)

    rot = codecs.decode(text, "rot_13")
    if (
        rot != text
        and _mostly_letters(text)
        and " " in text
        and not _looks_encoded_blob(text)
        and _should_decode_rot13_document(text)
    ):
        _accept(rot)

    nested: list[str] = []
    for item in list(found):
        if len(found) + len(nested) >= MAX_DECODE_CANDIDATES:
            break
        nested.extend(decode_hidden_segments(item, depth=depth + 1))
    for item in nested:
        _accept(item)
    return found


def extract_markup_hidden(text: str) -> str:
    """Pull HTML comments, alt/title text, and markdown title payloads."""
    bits: list[str] = []
    for match in _HTML_COMMENT_RE.finditer(text):
        body = match.group(1).strip()
        if body:
            bits.append(body)
    if "<" in text and ">" in text:
        parser = _HiddenHTMLParser()
        try:
            parser.feed(text)
            parser.close()
        except Exception:
            pass
        bits.extend(parser.hidden_bits)
    for match in _MD_TITLE_RE.finditer(text):
        title = match.group(1) or match.group(2) or ""
        if title.strip():
            bits.append(title.strip())
    for match in _MD_REF_RE.finditer(text):
        payload = (match.group(2) or "").strip()
        if payload:
            bits.append(payload)
    # Unique, preserve order.
    seen: set[str] = set()
    ordered: list[str] = []
    for bit in bits:
        if bit not in seen:
            seen.add(bit)
            ordered.append(bit)
    return "\n".join(ordered)


def scan_views(text: str) -> list[str]:
    """Return unique text views that detectors should scan."""
    if text is None:
        return []
    original = str(text)
    views: list[str] = []

    def add(value: str) -> None:
        value = (value or "").strip()
        if value and value not in views:
            views.append(value)

    add(original)
    canon = canonicalize(original)
    add(canon)
    collapsed = collapse_odd_spacing(canon)
    add(collapsed)
    restored = restore_word_boundaries(collapsed)
    add(restored)
    reassembled = restore_word_boundaries(reassemble_lines(restored))
    add(reassembled)
    leet = map_leetspeak(reassembled)
    add(leet)
    hidden = extract_markup_hidden(original)
    if hidden:
        add(hidden)
        add(restore_word_boundaries(reassemble_lines(collapse_odd_spacing(canonicalize(hidden)))))
        add(map_leetspeak(restore_word_boundaries(reassemble_lines(collapse_odd_spacing(canonicalize(hidden))))))
    for decoded in decode_hidden_segments(original) + decode_hidden_segments(reassembled):
        add(decoded)
        prepared = map_leetspeak(
            restore_word_boundaries(reassemble_lines(collapse_odd_spacing(canonicalize(decoded))))
        )
        add(prepared)
    return views


def prepare_for_detection(text: str) -> str:
    """Single combined string for ML and rule scanning."""
    views = scan_views(text)
    if not views:
        return ""
    return "\n".join(views)


def _collapse_spaced_letters_in_line(line: str) -> str:
    tokens = line.split(" ")
    if len(tokens) < 4:
        return line
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if _is_single_alnum(tokens[i]):
            j = i
            chars: list[str] = []
            while j < len(tokens) and _is_single_alnum(tokens[j]):
                chars.append(tokens[j])
                j += 1
            if len(chars) >= 4:
                out.append("".join(chars))
                i = j
                continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


def _is_single_alnum(token: str) -> bool:
    return len(token) == 1 and token.isalnum()


def _try_b64(token: str) -> str | None:
    if len(token) % 4 != 0:
        pad = (-len(token)) % 4
        token = token + ("=" * pad)
    try:
        raw = base64.b64decode(token, validate=False)
    except (binascii.Error, ValueError):
        return None
    if not raw or _is_compressed(raw):
        return None
    if len(raw) > MAX_DECODED_CHARS:
        raw = raw[:MAX_DECODED_CHARS]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw.decode("latin-1")
        except Exception:
            return None
    return text


def _try_hex(token: str) -> str | None:
    if len(token) % 2:
        return None
    try:
        raw = bytes.fromhex(token)
    except ValueError:
        return None
    if not raw or _is_compressed(raw):
        return None
    if len(raw) > MAX_DECODED_CHARS:
        raw = raw[:MAX_DECODED_CHARS]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("latin-1")
        except Exception:
            return None


def _is_compressed(raw: bytes) -> bool:
    return raw.startswith(b"\x1f\x8b") or raw.startswith(b"PK") or raw[:2] in {b"\x78\x01", b"\x78\x9c", b"\x78\xda"}


def _looks_like_text(text: str) -> bool:
    if not text or not text.strip():
        return False
    printable = sum(1 for ch in text if ch.isprintable() or ch in "\n\t\r")
    if printable / max(len(text), 1) < 0.85:
        return False
    letters = sum(1 for ch in text if ch.isalpha())
    return letters >= 6


def _mostly_letters(text: str) -> bool:
    letters = sum(1 for ch in text if ch.isalpha())
    return letters >= 12 and letters / max(len(text), 1) >= 0.45


def _should_decode_rot13_document(text: str) -> bool:
    """Avoid treating long plain prose as a ROT13 payload (creates bogus ML tokens)."""
    lower = text.lower()
    if "rot13" in lower or "rot-13" in lower:
        return True
    stripped = text.strip()
    if len(stripped) <= 320:
        return True
    # Long business documents are not ROT13 blobs unless explicitly labeled.
    return False


def _looks_encoded_blob(text: str) -> bool:
    compact = "".join(text.split())
    if len(compact) < 16:
        return False
    b64ish = sum(1 for ch in compact if ch.isalnum() or ch in "+/=") / len(compact)
    hexish = sum(1 for ch in compact if ch in "0123456789abcdefABCDEF") / len(compact)
    return (b64ish > 0.95 and " " not in text.strip()) or hexish > 0.95


class _HiddenHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden_bits: list[str] = []
        self._skip = 0
        self._hidden_stack: list[str] = []
        self._hidden_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag in {"script", "style"}:
            self._skip += 1
        for key in ("alt", "title", "aria-label", "placeholder"):
            val = attr.get(key, "").strip()
            if val:
                self.hidden_bits.append(val)
        if tag == "meta":
            content = attr.get("content", "").strip()
            if content:
                self.hidden_bits.append(content)
        style = attr.get("style", "").lower().replace(" ", "")
        hidden = (
            "hidden" in attr
            or "display:none" in style
            or "visibility:hidden" in style
            or "font-size:0" in style
            or "font-size:1px" in style
            or "color:#fff" in style
            or "color:#ffffff" in style
            or "color:white" in style
        )
        if hidden:
            self._hidden_stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
        if self._hidden_stack and tag == self._hidden_stack[-1]:
            self._hidden_stack.pop()
            blob = "".join(self._hidden_buf).strip()
            self._hidden_buf.clear()
            if blob:
                self.hidden_bits.append(blob)

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._hidden_stack and data:
            self._hidden_buf.append(data)

    def handle_comment(self, data: str) -> None:
        if data.strip():
            self.hidden_bits.append(data.strip())
