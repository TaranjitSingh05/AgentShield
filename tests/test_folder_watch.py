from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from security_engine.folder_watch.cycle import WatchSettings, run_watch_tick
from security_engine.folder_watch.fingerprint import snapshot_file
from security_engine.folder_watch.policy import WatchAction, action_for_scan
from security_engine.folder_watch.quarantine import move_to_quarantine, restore_from_quarantine
from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus, ScanStrategy

SECRET = "UNIQUE_WATCHER_BODY_DO_NOT_LOG"


def _settings(**overrides) -> WatchSettings:
    base = WatchSettings(
        allowed_suffixes=frozenset({".txt", ".text", ".pdf", ".docx"}),
        max_file_bytes=1024 * 1024,
        max_files_per_walk=100,
        max_files_per_tick=8,
        max_depth=8,
        settle_seconds=0,
    )
    return replace(base, **overrides) if overrides else base


def _scan(decision: ScanDecision, *, status: ScanStatus = ScanStatus.OK) -> DocumentScanResult:
    return DocumentScanResult(
        decision=decision,
        risk_score=12.0 if decision == ScanDecision.ALLOW else 80.0,
        status=status,
        strategy=ScanStrategy.WEIGHTED,
        error="scan failed" if status == ScanStatus.FAILED else None,
    )


def test_action_for_scan_is_fail_closed():
    assert action_for_scan(status=ScanStatus.OK, decision=ScanDecision.ALLOW) is WatchAction.ALLOW
    assert action_for_scan(status=ScanStatus.OK, decision=ScanDecision.FLAG) is WatchAction.FLAG
    assert action_for_scan(status=ScanStatus.OK, decision=ScanDecision.BLOCK) is WatchAction.QUARANTINE
    assert action_for_scan(status=ScanStatus.FAILED, decision=ScanDecision.ALLOW) is WatchAction.QUARANTINE


def test_allow_stays_flag_lists_block_and_fail_quarantine(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    quarantine = tmp_path / "quarantine"
    (watched / "ok.txt").write_text("hello", encoding="utf-8")
    (watched / "flag.txt").write_text("maybe", encoding="utf-8")
    (watched / "bad.txt").write_text("BLOCK", encoding="utf-8")
    (watched / "broke.txt").write_text("FAIL", encoding="utf-8")

    def scan_file(path: Path) -> DocumentScanResult:
        text = path.read_text(encoding="utf-8")
        assert SECRET not in text
        if "BLOCK" in text:
            return _scan(ScanDecision.BLOCK)
        if "FAIL" in text:
            return _scan(ScanDecision.ALLOW, status=ScanStatus.FAILED)
        if "maybe" in text:
            return _scan(ScanDecision.FLAG)
        return _scan(ScanDecision.ALLOW)

    tick = run_watch_tick(
        [watched],
        fingerprints={},
        settings=_settings(),
        scan_file=scan_file,
        quarantine_root=quarantine,
    )
    actions = {event.filename: event.action for event in tick.events if not event.skip_reason}
    assert actions["ok.txt"] == "allow"
    assert actions["flag.txt"] == "flag"
    assert actions["bad.txt"] == "quarantine"
    assert actions["broke.txt"] == "quarantine"
    assert (watched / "ok.txt").is_file()
    assert (watched / "flag.txt").is_file()
    assert not (watched / "bad.txt").exists()
    assert not (watched / "broke.txt").exists()
    held = list(quarantine.rglob("*.txt"))
    assert len(held) == 2
    for item in held:
        assert item.is_file()


def test_unchanged_file_is_not_rescanned_until_it_changes(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    target = watched / "note.txt"
    target.write_text("first", encoding="utf-8")
    scans: list[str] = []

    def scan_file(path: Path) -> DocumentScanResult:
        scans.append(path.read_text(encoding="utf-8"))
        return _scan(ScanDecision.ALLOW)

    first = run_watch_tick(
        [watched],
        fingerprints={},
        settings=_settings(),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
    )
    assert first.scans == 1
    fingerprints = {str(target.resolve()): snapshot_file(target)}
    second = run_watch_tick(
        [watched],
        fingerprints=fingerprints,
        settings=_settings(),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
    )
    assert second.scans == 0
    assert second.skipped_unchanged == 1
    target.write_text("changed-after-scan", encoding="utf-8")
    third = run_watch_tick(
        [watched],
        fingerprints=fingerprints,
        settings=_settings(),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
    )
    assert third.scans == 1
    assert scans == ["first", "changed-after-scan"]


def test_flood_of_files_is_bounded_per_tick(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    for index in range(20):
        (watched / f"file-{index:02d}.txt").write_text(f"body-{index}", encoding="utf-8")
    scans: list[str] = []

    def scan_file(path: Path) -> DocumentScanResult:
        scans.append(path.name)
        return _scan(ScanDecision.ALLOW)

    settings = _settings(max_files_per_tick=5)
    fingerprints: dict = {}
    cursor = None
    ticks = 0
    while len(scans) < 20 and ticks < 10:
        tick = run_watch_tick(
            [watched],
            fingerprints=fingerprints,
            settings=settings,
            scan_file=scan_file,
            quarantine_root=tmp_path / "q",
            start_after=cursor,
        )
        assert tick.scans <= 5
        ticks += 1
        cursor = tick.cursor
        for name in scans[-tick.scans :]:
            path = watched / name
            fingerprints[str(path.resolve())] = snapshot_file(path)
    assert len(scans) == 20
    assert ticks >= 4
    assert len(set(scans)) == 20


def test_files_still_being_written_are_skipped(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    target = watched / "growing.txt"
    target.write_text("part-one", encoding="utf-8")
    scans: list[str] = []

    def scan_file(path: Path) -> DocumentScanResult:
        scans.append(path.name)
        return _scan(ScanDecision.ALLOW)

    def mutate(_seconds: float) -> None:
        target.write_text("part-one-and-two", encoding="utf-8")

    tick = run_watch_tick(
        [watched],
        fingerprints={},
        settings=_settings(settle_seconds=0.01),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
        sleep=mutate,
    )
    assert tick.scans == 0
    assert tick.skipped_unstable == 1
    assert scans == []
    assert (watched / "growing.txt").is_file()


def test_temp_and_unsupported_names_are_ignored(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    (watched / "~$draft.txt").write_text("temp", encoding="utf-8")
    (watched / "notes.txt.tmp").write_text("temp", encoding="utf-8")
    (watched / "image.png").write_text("nope", encoding="utf-8")
    (watched / "keep.txt").write_text("ok", encoding="utf-8")
    scans: list[str] = []

    def scan_file(path: Path) -> DocumentScanResult:
        scans.append(path.name)
        return _scan(ScanDecision.ALLOW)

    tick = run_watch_tick(
        [watched],
        fingerprints={},
        settings=_settings(),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
    )
    assert scans == ["keep.txt"]
    assert tick.scans == 1


def test_oversized_file_is_quarantined_without_scanning(tmp_path: Path):
    watched = tmp_path / "docs"
    watched.mkdir()
    huge = watched / "huge.txt"
    huge.write_text("x" * 64, encoding="utf-8")
    scans: list[str] = []

    def scan_file(path: Path) -> DocumentScanResult:
        scans.append(path.name)
        return _scan(ScanDecision.ALLOW)

    tick = run_watch_tick(
        [watched],
        fingerprints={},
        settings=_settings(max_file_bytes=16),
        scan_file=scan_file,
        quarantine_root=tmp_path / "q",
    )
    assert scans == []
    assert tick.events[0].action == "quarantine"
    assert not huge.exists()


def test_quarantine_move_never_deletes_and_restore_works(tmp_path: Path):
    original_dir = tmp_path / "docs"
    original_dir.mkdir()
    source = original_dir / "held.txt"
    source.write_text(SECRET, encoding="utf-8")
    stored = move_to_quarantine(source, quarantine_root=tmp_path / "q", item_id="item-1")
    assert not source.exists()
    assert stored.is_file()
    assert stored.read_text(encoding="utf-8") == SECRET
    restored = restore_from_quarantine(stored, source)
    assert restored.is_file()
    assert restored.read_text(encoding="utf-8") == SECRET
    assert not stored.exists()


def test_restore_does_not_overwrite_existing_file(tmp_path: Path):
    original_dir = tmp_path / "docs"
    original_dir.mkdir()
    original = original_dir / "held.txt"
    original.write_text("new-copy", encoding="utf-8")
    stored_dir = tmp_path / "q" / "item-2"
    stored_dir.mkdir(parents=True)
    stored = stored_dir / "held.txt"
    stored.write_text("quarantined", encoding="utf-8")
    restored = restore_from_quarantine(stored, original)
    assert original.read_text(encoding="utf-8") == "new-copy"
    assert restored != original
    assert restored.is_file()
    assert restored.read_text(encoding="utf-8") == "quarantined"


def test_watch_logs_omit_file_contents(tmp_path: Path, caplog: pytest.LogCaptureFixture):
    watched = tmp_path / "docs"
    watched.mkdir()
    (watched / "secret.txt").write_text(SECRET, encoding="utf-8")

    def scan_file(_path: Path) -> DocumentScanResult:
        return _scan(ScanDecision.ALLOW)

    with caplog.at_level("INFO", logger="agentshield.watcher"):
        run_watch_tick(
            [watched],
            fingerprints={},
            settings=_settings(),
            scan_file=scan_file,
            quarantine_root=tmp_path / "q",
        )
    text = caplog.text
    assert SECRET not in text
    assert "secret.txt" in text
