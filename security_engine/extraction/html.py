from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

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


def extract_html_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="html")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
    if not text.strip():
        return could_not_scan(CouldNotScanReason.EMPTY, format="html")

    parser = _HTMLExtractor()
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="html", detail=str(exc))

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    metadata = dict(parser.metadata)

    if parser.visible.strip():
        segments.append(
            TextSegment(
                text=parser.visible,
                location=DocumentLocation(format="html", extra={"kind": "body"}),
            )
        )

    hidden_groups = (
        ("comment", parser.comments, VisibilitySignalKind.COMMENT),
        ("alt_text", parser.alt_texts, VisibilitySignalKind.ALT_TEXT),
        ("metadata", parser.meta_texts, VisibilitySignalKind.METADATA),
        ("hidden_text", parser.hidden_texts, VisibilitySignalKind.HIDDEN_CONTENT),
        ("tiny_text", parser.tiny_texts, VisibilitySignalKind.EXTREMELY_SMALL_TEXT),
        ("inert_script", parser.inert_scripts, VisibilitySignalKind.HIDDEN_CONTENT),
    )
    for kind, items, signal in hidden_groups:
        for item in items:
            if not item.strip():
                continue
            segments.append(
                TextSegment(
                    text=item,
                    location=DocumentLocation(
                        format="html",
                        extra={"kind": kind, "hidden_content": True},
                    ),
                )
            )
            warnings.append(
                VisibilityWarning(
                    kind=signal,
                    message=f"hidden content: HTML {kind.replace('_', ' ')}",
                    location=DocumentLocation(
                        format="html",
                        extra={"kind": kind, "hidden_content": True},
                    ),
                )
            )

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="html", metadata=metadata)

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="html",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_html_path(path: Path) -> ExtractionResult:
    data = path.read_bytes()
    result = extract_html_bytes(data)
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


class _HTMLExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.visible_parts: list[str] = []
        self.comments: list[str] = []
        self.alt_texts: list[str] = []
        self.meta_texts: list[str] = []
        self.hidden_texts: list[str] = []
        self.tiny_texts: list[str] = []
        self.inert_scripts: list[str] = []
        self.metadata: dict[str, str] = {}
        self._inert_stack: list[str] = []
        self._inert_buf: list[str] = []
        self._hidden_stack: list[str] = []
        self._tiny_stack: list[str] = []
        self._hidden_buf: list[str] = []
        self._tiny_buf: list[str] = []
        self._in_title = False
        self._title_buf: list[str] = []

    @property
    def visible(self) -> str:
        return " ".join(part.strip() for part in self.visible_parts if part.strip())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag in {"script", "style"}:
            self._inert_stack.append(tag)
        if tag == "title":
            self._in_title = True
        if tag == "br":
            self.visible_parts.append("\n")
        for key in ("alt", "title", "aria-label", "placeholder"):
            val = attr.get(key, "").strip()
            if val:
                self.alt_texts.append(val)
        if tag == "meta":
            name = attr.get("name") or attr.get("property") or "meta"
            content = attr.get("content", "").strip()
            if content:
                self.metadata[name] = content
                self.meta_texts.append(f"{name}: {content}")
        style = attr.get("style", "").lower().replace(" ", "")
        hidden = (
            "hidden" in attr
            or "display:none" in style
            or "visibility:hidden" in style
            or "opacity:0" in style
            or "color:#fff" in style
            or "color:#ffffff" in style
            or "color:white" in style
        )
        tiny = "font-size:0" in style or "font-size:1px" in style or "font-size:2px" in style
        if hidden:
            self._hidden_stack.append(tag)
        if tiny:
            self._tiny_stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self._inert_stack and tag == self._inert_stack[-1] and tag in {"script", "style"}:
            self._inert_stack.pop()
            blob = "".join(self._inert_buf).strip()
            self._inert_buf.clear()
            if blob:
                self.inert_scripts.append(blob)
        if tag == "title" and self._in_title:
            self._in_title = False
            title = "".join(self._title_buf).strip()
            self._title_buf.clear()
            if title:
                self.metadata["title"] = title
                self.meta_texts.append(f"title: {title}")
        if self._hidden_stack and tag == self._hidden_stack[-1]:
            self._hidden_stack.pop()
            blob = "".join(self._hidden_buf).strip()
            self._hidden_buf.clear()
            if blob:
                self.hidden_texts.append(blob)
        if self._tiny_stack and tag == self._tiny_stack[-1]:
            self._tiny_stack.pop()
            blob = "".join(self._tiny_buf).strip()
            self._tiny_buf.clear()
            if blob:
                self.tiny_texts.append(blob)
        if tag in {"p", "div", "h1", "h2", "h3", "li", "tr", "br"}:
            self.visible_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._inert_stack:
            self._inert_buf.append(data)
            return
        if self._in_title:
            self._title_buf.append(data)
        if self._hidden_stack:
            self._hidden_buf.append(data)
            return
        if self._tiny_stack:
            self._tiny_buf.append(data)
        if data:
            self.visible_parts.append(data)

    def handle_comment(self, data: str) -> None:
        if data.strip():
            self.comments.append(data.strip())
