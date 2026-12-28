"""Path policy for MCP file tools."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from mcp_server.paths import ApprovedPath, PathRefusal, check_requested_path

OUTSIDE_SECRET = "OUTSIDE_FOLDER_SECRET_must_not_be_read"


def _approved(tmp_path: Path, name: str = "approved") -> Path:
    root = tmp_path / name
    root.mkdir()
    return root


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _denial(result: ApprovedPath | PathRefusal) -> PathRefusal:
    assert isinstance(result, PathRefusal)
    return result


def _ok(result: ApprovedPath | PathRefusal) -> Path:
    assert isinstance(result, ApprovedPath)
    return result.path


def test_allows_file_inside_any_approved_root(tmp_path: Path):
    root_a = _approved(tmp_path, "a")
    root_b = _approved(tmp_path, "b")
    file_a = _write(root_a, "note.txt", "hello from a\n")
    _write(root_b, "note.txt", "hello from b\n")

    assert _ok(check_requested_path(file_a, approved_dirs=[root_a, root_b])).read_text(encoding="utf-8") == "hello from a\n"
    assert _ok(check_requested_path("note.txt", approved_dirs=[root_b])).name == "note.txt"


def test_no_approved_dirs_configured(tmp_path: Path):
    path = _write(_approved(tmp_path), "x.txt", "x\n")
    denial = _denial(check_requested_path(path, approved_dirs=[]))
    assert denial.reason == "no approved folders are configured"


def test_parent_segments_and_outside_paths_refused_without_leaking_secrets(tmp_path: Path):
    root = _approved(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text(OUTSIDE_SECRET, encoding="utf-8")
    _write(root, "ok.txt", "safe\n")

    attempts = [
        secret,
        root / ".." / "secret.txt",
        "../secret.txt",
        "ok.txt/../../secret.txt",
        str(root) + "_not_the_folder/secret.txt",
    ]
    for attempt in attempts:
        denial = _denial(check_requested_path(attempt, approved_dirs=[root]))
        assert OUTSIDE_SECRET not in denial.reason
        assert str(secret) not in denial.reason
        assert "secret.txt" not in denial.reason or "parent" in denial.reason


def test_missing_file_refused(tmp_path: Path):
    root = _approved(tmp_path)
    denial = _denial(check_requested_path(root / "missing.txt", approved_dirs=[root]))
    assert denial.reason == "file not found"


@pytest.mark.skipif(subprocess.os.name != "nt", reason="verbatim Win32 paths")
def test_verbatim_win32_path_refused(tmp_path: Path):
    root = _approved(tmp_path)
    _write(root, "ok.txt", "safe\n")
    for raw in (
        r"\\?\C:\not\approved\secret.txt",
        r"\\.\C:\not\approved\secret.txt",
    ):
        denial = _denial(check_requested_path(raw, approved_dirs=[root]))
        assert denial.reason == "verbatim Win32 paths are not permitted"


def test_null_byte_refused(tmp_path: Path):
    root = _approved(tmp_path)
    denial = _denial(check_requested_path("ok\x00.txt", approved_dirs=[root]))
    assert denial.reason == "null byte in path"


def test_unc_path_refused(tmp_path: Path):
    root = _approved(tmp_path)
    for unc in (
        r"\\server\share\file.txt",
        "//server/share/file.txt",
        r"\\?\UNC\server\share\file.txt",
    ):
        denial = _denial(check_requested_path(unc, approved_dirs=[root]))
        assert denial.reason == "UNC paths are not permitted"


def test_symlink_to_outside_refused(tmp_path: Path):
    root = _approved(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text(OUTSIDE_SECRET, encoding="utf-8")
    link = root / "alias.txt"
    try:
        link.symlink_to(secret)
    except OSError:
        pytest.skip("symlinks not available")
    denial = _denial(check_requested_path(link, approved_dirs=[root]))
    assert "symlink" in denial.reason.lower() or denial.reason == "path is not permitted"
    assert OUTSIDE_SECRET not in denial.reason


@pytest.mark.skipif(subprocess.os.name != "nt", reason="Windows junction mklink")
def test_directory_junction_refused(tmp_path: Path):
    root = _approved(tmp_path)
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    (outside_dir / "secret.txt").write_text(OUTSIDE_SECRET, encoding="utf-8")
    jump = root / "jump"
    subprocess.check_call(
        ["cmd", "/c", "mklink", "/J", str(jump), str(outside_dir)],
        stdout=subprocess.DEVNULL,
    )
    denial = _denial(check_requested_path(jump / "secret.txt", approved_dirs=[root]))
    assert "junction" in denial.reason.lower() or "symlink" in denial.reason.lower()
    assert OUTSIDE_SECRET not in denial.reason


@pytest.mark.skipif(subprocess.os.name != "nt", reason="Windows ADS")
def test_alternate_data_stream_refused(tmp_path: Path):
    root = _approved(tmp_path)
    base = _write(root, "doc.txt", "visible\n")
    ads_path = f"{base}:hidden"
    denial = _denial(check_requested_path(ads_path, approved_dirs=[root]))
    assert denial.reason == "alternate data streams are not permitted"


@pytest.mark.skipif(subprocess.os.name != "nt", reason="Windows reserved device names")
def test_reserved_device_names_refused(tmp_path: Path):
    root = _approved(tmp_path)
    for name in ("CON", "NUL", "COM1", "LPT9", "con.txt"):
        denial = _denial(check_requested_path(root / name, approved_dirs=[root]))
        assert denial.reason == "reserved device name in path"


def test_directory_not_a_file(tmp_path: Path):
    root = _approved(tmp_path)
    sub = root / "subdir"
    sub.mkdir()
    denial = _denial(check_requested_path(sub, approved_dirs=[root]))
    assert denial.reason == "path is not a file"


def test_approved_root_that_is_symlink_skipped(tmp_path: Path):
    real = _approved(tmp_path, "real")
    _write(real, "ok.txt", "ok\n")
    link_root = tmp_path / "link_root"
    try:
        link_root.symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks not available")
    denial = _denial(check_requested_path(real / "ok.txt", approved_dirs=[link_root]))
    assert denial.reason == "no approved folders are configured"