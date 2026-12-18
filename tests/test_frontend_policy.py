from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
SRC = FRONTEND / "src"

BANNED = (
    "dangerouslySetInnerHTML",
    "innerHTML",
    "outerHTML",
    "insertAdjacentHTML",
    "document.write",
    "localStorage",
    "VITE_",
    "AGENTSHIELD_API_KEY",
    "unit-test-key",
    "eval(",
    "new Function",
)
KEY_FILES = {"session.js", "api.js"}


def test_frontend_source_has_no_html_sinks_or_secrets():
    files = [path for path in SRC.rglob("*") if path.suffix in {".js", ".jsx", ".css"}]
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        for token in BANNED:
            assert token not in text, f"{path.name} contains {token}"
        if path.name not in KEY_FILES:
            assert "apiKey" not in text, f"{path.name} references apiKey"


def test_vite_config_does_not_inline_secrets():
    text = (FRONTEND / "vite.config.js").read_text(encoding="utf-8")
    assert "process.env" not in text
    assert "loadEnv" not in text
    assert "VITE_" not in text
    assert "127.0.0.1:5000" in text
