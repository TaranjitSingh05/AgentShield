"""Desktop package verification script (no secrets read)."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "desktop" / "scripts" / "verify-package-contents.ps1"


def _run_verify(root: Path) -> subprocess.CompletedProcess[str]:
    args = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(VERIFY),
        "-Roots",
        str(root),
    ]
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)


def test_verify_passes_on_minimal_staged_layout(tmp_path: Path):
    agentshield = tmp_path / "agentshield"
    svm = (
        agentshield
        / "security_engine"
        / "ml_engine"
        / "artifacts"
        / "tfidf_linear_svm_calibrated.joblib"
    )
    svm.parent.mkdir(parents=True)
    svm.write_bytes(b"stub")
    (agentshield / "docs").mkdir(parents=True)
    (agentshield / "docs" / "THIRD_PARTY.md").write_text("stub", encoding="utf-8")
    result = _run_verify(agentshield)
    assert result.returncode == 0, result.stdout + result.stderr


def test_verify_fails_when_distilbert_dir_present(tmp_path: Path):
    agentshield = tmp_path / "agentshield"
    bert = (
        agentshield
        / "security_engine"
        / "ml_engine"
        / "artifacts"
        / "pretrained_distilbert_prompt_injection_v01"
    )
    bert.mkdir(parents=True)
    (bert / "model.safetensors").write_bytes(b"x")
    svm = agentshield / "security_engine" / "ml_engine" / "artifacts" / "tfidf_linear_svm_calibrated.joblib"
    svm.parent.mkdir(parents=True, exist_ok=True)
    svm.write_bytes(b"stub")
    (agentshield / "docs").mkdir(parents=True)
    (agentshield / "docs" / "THIRD_PARTY.md").write_text("stub", encoding="utf-8")
    result = _run_verify(agentshield)
    assert result.returncode != 0
    assert "DistilBERT" in result.stdout + result.stderr or "safetensors" in result.stdout + result.stderr