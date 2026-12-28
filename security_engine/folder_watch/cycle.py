from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from time import sleep as default_sleep
from typing import Callable, Mapping, Sequence
from uuid import uuid4

from security_engine.folder_watch.fingerprint import FileFingerprint, fingerprints_match, snapshot_file
from security_engine.folder_watch.policy import WatchAction, action_for_scan
from security_engine.folder_watch.quarantine import move_to_quarantine
from security_engine.folder_watch.walk import WalkLimits, iter_supported_files
from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus

logger = logging.getLogger("agentshield.watcher")


@dataclass(frozen=True)
class WatchSettings:
    allowed_suffixes: frozenset[str]
    max_file_bytes: int
    max_files_per_walk: int = 2500
    max_files_per_tick: int = 8
    max_depth: int = 16
    settle_seconds: float = 0.35
    skip_dir_names: frozenset[str] = frozenset(
        {".git", "node_modules", "__pycache__", ".venv", "quarantine"}
    )


@dataclass
class WatchEvent:
    path: str
    filename: str
    action: str
    decision: str
    status: str
    error: str | None = None
    skip_reason: str | None = None
    scan_result: DocumentScanResult | None = None
    quarantine_id: str | None = None
    stored_path: str | None = None
    original_path: str | None = None


@dataclass
class WatchTickResult:
    events: list[WatchEvent] = field(default_factory=list)
    scans: int = 0
    skipped_unchanged: int = 0
    skipped_unstable: int = 0
    truncated_walk: bool = False
    cursor: str | None = None


ScanFile = Callable[[Path], DocumentScanResult]
SleepFn = Callable[[float], None]


def log_watch_event(event: WatchEvent) -> None:
    """Log metadata only — never file contents or secrets."""

    logger.info(
        "watcher event action=%s decision=%s status=%s filename=%s skip=%s",
        event.action,
        event.decision,
        event.status,
        event.filename,
        event.skip_reason or "-",
    )


def failed_scan_result(*, strategy: str = "weighted", error: str) -> DocumentScanResult:
    from security_engine.scanner import ScanStrategy

    parsed = ScanStrategy.WEIGHTED
    try:
        parsed = ScanStrategy(strategy)
    except ValueError:
        parsed = ScanStrategy.WEIGHTED
    return DocumentScanResult(
        decision=ScanDecision.BLOCK,
        risk_score=100.0,
        status=ScanStatus.FAILED,
        strategy=parsed,
        error=error,
        reasons_summary={"rules": [], "ml": [], "system": [error]},
    )


def run_watch_tick(
    roots: Sequence[Path],
    *,
    fingerprints: Mapping[str, FileFingerprint],
    settings: WatchSettings,
    scan_file: ScanFile,
    quarantine_root: Path,
    skip_roots: Sequence[Path] = (),
    start_after: str | None = None,
    sleep: SleepFn = default_sleep,
) -> WatchTickResult:
    """Scan a bounded batch of new or changed supported files.

    Unchanged fingerprints are skipped. Files whose size or mtime change during
    the settle window are treated as still being written and are left for a
    later tick. Oversized, failed, and blocked files are quarantined (moved,
    never deleted).
    """

    result = WatchTickResult()
    walk = iter_supported_files(
        roots,
        limits=WalkLimits(
            allowed_suffixes=settings.allowed_suffixes,
            max_depth=settings.max_depth,
            max_files=settings.max_files_per_walk,
            skip_dir_names=settings.skip_dir_names,
        ),
        skip_roots=skip_roots,
        start_after=start_after,
    )
    result.truncated_walk = walk.truncated
    result.cursor = walk.cursor if walk.truncated else None
    last_completed = start_after

    for path in walk.paths:
        if result.scans >= settings.max_files_per_tick:
            result.truncated_walk = True
            result.cursor = last_completed
            break
        try:
            key = str(path.resolve())
        except OSError:
            key = str(path)
        first = snapshot_file(path)
        if first is None:
            continue
        previous = fingerprints.get(key) or fingerprints.get(str(path))
        if fingerprints_match(previous, first):
            result.skipped_unchanged += 1
            last_completed = key
            continue
        if settings.settle_seconds > 0:
            sleep(settings.settle_seconds)
            second = snapshot_file(path)
            if not fingerprints_match(first, second):
                result.skipped_unstable += 1
                event = WatchEvent(
                    path=key,
                    filename=path.name,
                    action="skip",
                    decision="",
                    status="",
                    skip_reason="unstable",
                    original_path=key,
                )
                result.events.append(event)
                log_watch_event(event)
                last_completed = key
                continue
            first = second or first

        event = _scan_and_act(
            path,
            path_key=key,
            fingerprint=first,
            settings=settings,
            scan_file=scan_file,
            quarantine_root=quarantine_root,
        )
        if event.scan_result is not None:
            result.scans += 1
        result.events.append(event)
        log_watch_event(event)
        last_completed = key
    return result


def _scan_and_act(
    path: Path,
    *,
    path_key: str,
    fingerprint: FileFingerprint,
    settings: WatchSettings,
    scan_file: ScanFile,
    quarantine_root: Path,
) -> WatchEvent:
    key = path_key
    filename = path.name
    if fingerprint.size > settings.max_file_bytes:
        scan = failed_scan_result(error="File exceeds the size limit; it was not sent to the model.")
        return _quarantine_event(
            path, path_key=key, scan=scan, quarantine_root=quarantine_root, reason="too_large"
        )

    try:
        scan = scan_file(path)
    except Exception:
        logger.warning("watcher scan failed filename=%s error_type=Exception", filename)
        scan = failed_scan_result(error="Scan failed; document was not allowed.")

    action = action_for_scan(status=scan.status, decision=scan.decision)
    if action is WatchAction.QUARANTINE:
        return _quarantine_event(
            path, path_key=key, scan=scan, quarantine_root=quarantine_root, reason="policy"
        )

    return WatchEvent(
        path=key,
        filename=filename,
        action=action.value,
        decision=scan.decision.value,
        status=scan.status.value,
        error=scan.error,
        scan_result=scan,
        original_path=key,
    )


def _quarantine_event(
    path: Path,
    *,
    path_key: str,
    scan: DocumentScanResult,
    quarantine_root: Path,
    reason: str,
) -> WatchEvent:
    item_id = str(uuid4())
    filename = path.name
    original = path_key
    stored: str | None = None
    error = scan.error
    try:
        stored_path = move_to_quarantine(path, quarantine_root=quarantine_root, item_id=item_id)
        stored = str(stored_path)
    except OSError:
        logger.warning("watcher quarantine move failed filename=%s reason=%s", filename, reason)
        error = error or "Quarantine move failed; the file was not deleted."
        item_id = None  # type: ignore[assignment]
    return WatchEvent(
        path=original,
        filename=filename,
        action=WatchAction.QUARANTINE.value,
        decision=scan.decision.value,
        status=scan.status.value,
        error=error,
        scan_result=scan,
        quarantine_id=item_id,
        stored_path=stored,
        original_path=original,
    )
