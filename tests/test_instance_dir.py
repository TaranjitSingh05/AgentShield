from pathlib import Path

from agentshield_paths import USER_DATA_DIR_ENV, instance_dir
from backend.config import default_database_path


def test_database_path_uses_instance_dir_override(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AGENTSHIELD_INSTANCE_DIR", str(tmp_path))
    assert default_database_path() == tmp_path / "scans.sqlite"


def test_database_path_ignores_blank_override(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("AGENTSHIELD_INSTANCE_DIR", "   ")
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(tmp_path / "userdata"))
    assert default_database_path() == instance_dir() / "scans.sqlite"


def test_database_path_default(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("AGENTSHIELD_INSTANCE_DIR", raising=False)
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(tmp_path / "userdata"))
    assert default_database_path() == instance_dir() / "scans.sqlite"