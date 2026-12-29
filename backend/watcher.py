from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from backend.serialize import DISCLAIMER, assert_no_document_text, public_scan_payload
from backend.store import ScanStore
from backend.watch_store import WatchStore
from security_engine.folder_watch.cycle import WatchSettings, run_watch_tick
from security_engine.folder_watch.fingerprint import snapshot_file
from security_engine.folder_watch.quarantine import restore_from_quarantine
from protection_pause import is_protection_paused
from security_engine.scanner import DocumentScanResult, ScanStrategy

logger = logging.getLogger("agentshield.watcher")

MakeConfig = Callable[[ScanStrategy], Any]
ScanDocument = Callable[..., DocumentScanResult]


class WatcherRuntime:
    def __init__(
        self,
        *,
        scan_store: ScanStore,
        watch_store: WatchStore,
        quarantine_root: Path,
        settings: WatchSettings,
        scan_document_fn: ScanDocument,
        make_scanner_config: MakeConfig,
        poll_interval: float = 2.0,
    ) -> None:
        self.scan_store = scan_store
        self.watch_store = watch_store
        self.quarantine_root = quarantine_root
        self.settings = settings
        self.scan_document_fn = scan_document_fn
        self.make_scanner_config = make_scanner_config
        self.poll_interval = poll_interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._cursor: str | None = None
        self.last_tick_at: str | None = None
        self.last_scans = 0
        self.last_error: str | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="agentshield-watcher", daemon=True)
        self._thread.start()
        logger.info("watcher started poll_interval=%s", self.poll_interval)

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=5)
        self._thread = None
        logger.info("watcher stopped")

    def status(self) -> dict[str, Any]:
        folders = self.watch_store.list_folders()
        return {
            "running": self.running,
            "folder_count": len([item for item in folders if item.enabled]),
            "flagged_count": len(self.watch_store.list_flagged()),
            "quarantine_count": len(self.watch_store.list_quarantine()),
            "last_tick_at": self.last_tick_at,
            "last_scans": self.last_scans,
            "last_error": self.last_error,
            "disclaimer": DISCLAIMER,
        }

    def tick(self) -> dict[str, Any]:
        with self._lock:
            return self._tick_locked()

    def restore(self, item_id: str) -> dict[str, Any]:
        record = self.watch_store.get_quarantine(item_id)
        if record is None or record.restored_at:
            raise FileNotFoundError("quarantine item not found")
        stored = Path(record.stored_path)
        original = Path(record.original_path)
        restored = restore_from_quarantine(stored, original)
        updated = self.watch_store.mark_restored(item_id, str(restored))
        self.watch_store.delete_fingerprint(str(restored))
        self.watch_store.delete_fingerprint(record.original_path)
        logger.info("watcher restored filename=%s", record.filename)
        return {
            "id": item_id,
            "filename": record.filename,
            "restored_path": str(restored),
            "original_path": record.original_path,
            "restored_at": updated.restored_at if updated else None,
        }

    def _loop(self) -> None:
        while not self._stop.wait(self.poll_interval):
            try:
                self.tick()
            except Exception:
                logger.warning("watcher tick failed error_type=Exception")
                self.last_error = "tick_failed"

    def _tick_locked(self) -> dict[str, Any]:
        folders = [item for item in self.watch_store.list_folders() if item.enabled]
        roots = [Path(item.path) for item in folders]
        if not roots:
            self.last_tick_at = datetime.now(timezone.utc).isoformat()
            self.last_scans = 0
            self.last_error = None
            return {"scans": 0, "events": []}
        fingerprints = self.watch_store.fingerprints()
        tick = run_watch_tick(
            roots,
            fingerprints=fingerprints,
            settings=self.settings,
            scan_file=self._scan_path,
            quarantine_root=self.quarantine_root,
            skip_roots=(self.quarantine_root,),
            start_after=self._cursor,
        )
        self._cursor = tick.cursor
        persisted: list[dict[str, Any]] = []
        for event in tick.events:
            if event.skip_reason:
                continue
            payload_row = self._persist_event(event)
            if payload_row is not None:
                persisted.append(payload_row)
        self.last_tick_at = datetime.now(timezone.utc).isoformat()
        self.last_scans = tick.scans
        self.last_error = None
        return {
            "scans": tick.scans,
            "skipped_unchanged": tick.skipped_unchanged,
            "skipped_unstable": tick.skipped_unstable,
            "truncated_walk": tick.truncated_walk,
            "events": persisted,
        }

    def _scan_path(self, path: Path) -> DocumentScanResult:
        config = self.make_scanner_config(ScanStrategy.WEIGHTED)
        try:
            return self.scan_document_fn(path, filename=path.name, config=config)
        except Exception:
            logger.warning("watcher scan failed filename=%s error_type=Exception", path.name)
            from security_engine.folder_watch.cycle import failed_scan_result

            return failed_scan_result(error="Scan failed; document was not allowed.")

    def _persist_event(self, event: Any) -> dict[str, Any] | None:
        result: DocumentScanResult | None = event.scan_result
        if result is None:
            return None
        payload = public_scan_payload(result)
        payload["watcher"] = {
            "action": event.action,
            "path": event.original_path or event.path,
            "quarantine_id": event.quarantine_id,
        }
        assert_no_document_text(payload)
        record = self.scan_store.insert(
            source_type="watcher",
            filename=event.filename,
            payload=payload,
        )
        snap = snapshot_file(Path(event.path)) if event.action != "quarantine" else None
        if snap is not None:
            self.watch_store.save_fingerprint(
                event.path,
                snap,
                scan_id=record.id,
                decision=event.decision,
            )
        else:
            self.watch_store.delete_fingerprint(event.path)

        enforcement_off = is_protection_paused()
        if not enforcement_off:
            if event.action == "flag":
                self.watch_store.upsert_flagged(
                    path=event.path,
                    filename=event.filename,
                    scan_id=record.id,
                    risk_score=result.risk_score,
                )
            else:
                self.watch_store.clear_flagged(event.path)

        if (
            not enforcement_off
            and event.action == "quarantine"
            and event.quarantine_id
            and event.stored_path
        ):
            reason = "scan_failed" if event.status != "ok" else "block"
            self.watch_store.add_quarantine(
                item_id=event.quarantine_id,
                original_path=event.original_path or event.path,
                filename=event.filename,
                stored_path=event.stored_path,
                reason=reason,
                scan_id=record.id,
            )
        return {
            "scan_id": record.id,
            "filename": event.filename,
            "action": event.action,
            "decision": event.decision,
            "status": event.status,
        }
