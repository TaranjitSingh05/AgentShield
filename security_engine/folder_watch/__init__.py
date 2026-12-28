"""Folder watch helpers: fingerprints, bounded walks, quarantine moves, fail-closed actions.

Detection still happens only through ``security_engine.scanner``. This package
never depends on Flask or a UI stack.
"""

from security_engine.folder_watch.cycle import WatchSettings, WatchTickResult, run_watch_tick
from security_engine.folder_watch.fingerprint import FileFingerprint, fingerprints_match, snapshot_file
from security_engine.folder_watch.policy import WatchAction, action_for_scan
from security_engine.folder_watch.quarantine import move_to_quarantine, restore_from_quarantine

__all__ = [
    "FileFingerprint",
    "WatchAction",
    "WatchSettings",
    "WatchTickResult",
    "action_for_scan",
    "fingerprints_match",
    "move_to_quarantine",
    "restore_from_quarantine",
    "run_watch_tick",
    "snapshot_file",
]
