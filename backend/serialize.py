"""Map engine results to API payloads without storing document text."""

from __future__ import annotations

from typing import Any

from security_engine.scanner import ChunkScanResult, DocumentScanResult

DISCLAIMER = (
    "Detection is not guaranteed. Prompt injection is adversarial; "
    "failed or unclear scans must not be treated as safe."
)


def public_scan_payload(result: DocumentScanResult) -> dict[str, Any]:
    extraction = None
    if result.extraction is not None:
        extraction = {
            "outcome": result.extraction.outcome.value,
            "reason": result.extraction.reason.value if result.extraction.reason else None,
            "format": result.extraction.format,
            "chunk_count": len(result.extraction.chunks),
            "warning_count": len(result.extraction.warnings),
        }
    return {
        "decision": result.decision.value,
        "risk_score": result.risk_score,
        "status": result.status.value,
        "strategy": result.strategy.value,
        "error": result.error,
        "riskiest_chunk_index": result.riskiest_chunk_index,
        "reasons_summary": {
            key: list(values) for key, values in (result.reasons_summary or {}).items()
        },
        "extraction": extraction,
        "chunks": [_public_chunk(chunk) for chunk in result.chunks],
        "disclaimer": DISCLAIMER,
    }


def assert_no_document_text(payload: dict[str, Any]) -> None:
    """Raise if a payload looks like it retained source text fields."""
    forbidden = {"text", "matched_text", "segments"}
    _walk_forbidden(payload, forbidden)


def _public_chunk(chunk: ChunkScanResult) -> dict[str, Any]:
    return {
        "chunk_index": chunk.chunk_index,
        "decision": chunk.decision.value,
        "risk_score": chunk.risk_score,
        "status": chunk.status.value,
        "error": chunk.error,
        "rules": {
            "risk_score": chunk.rules.risk_score,
            "reasons": list(chunk.rules.reasons),
            "matches": [
                {
                    "rule_id": match.rule_id,
                    "category": match.category,
                    "severity": match.severity.value,
                    "explanation": match.explanation,
                }
                for match in chunk.rules.matches
            ],
        },
        "ml": {
            "risk_score": chunk.ml.risk_score,
            "malicious_probability": chunk.ml.malicious_probability,
            "label": chunk.ml.label,
            "reasons": list(chunk.ml.reasons),
        },
    }


def _walk_forbidden(value: Any, forbidden: set[str]) -> None:
    if isinstance(value, dict):
        for key, inner in value.items():
            if key in forbidden:
                raise ValueError(f"Refusing to persist document field {key!r}")
            _walk_forbidden(inner, forbidden)
    elif isinstance(value, list):
        for inner in value:
            _walk_forbidden(inner, forbidden)
