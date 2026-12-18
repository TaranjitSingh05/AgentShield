from pathlib import Path

from backend.config import DEFAULT_INSTANCE_DIR, default_database_path


def test_database_path_uses_instance_dir_override(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AGENTSHIELD_INSTANCE_DIR", str(tmp_path))
    assert default_database_path() == tmp_path / "scans.sqlite"


def test_database_path_ignores_blank_override(monkeypatch):
    monkeypatch.setenv("AGENTSHIELD_INSTANCE_DIR", "   ")
    assert default_database_path() == DEFAULT_INSTANCE_DIR / "scans.sqlite"


def test_database_path_default(monkeypatch):
    monkeypatch.delenv("AGENTSHIELD_INSTANCE_DIR", raising=False)
    assert default_database_path() == DEFAULT_INSTANCE_DIR / "scans.sqlite"
