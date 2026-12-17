from __future__ import annotations


def is_malicious_huggingface_label(label: str) -> bool:
    normalized = label.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in {"benign", "safe", "negative", "0", "label_0"}:
        return False
    if normalized in {"malicious", "injection", "inject", "positive", "1", "label_1", "unsafe", "attack"}:
        return True
    if "inject" in normalized or "malic" in normalized or "unsafe" in normalized or "attack" in normalized:
        return True
    if "benign" in normalized or "safe" in normalized:
        return False
    raise ValueError(f"Cannot map Hugging Face label to benign/malicious: {label!r}")