from __future__ import annotations

from typing import Any

from backend.reviews import ReviewStore, review_key
from backend.store import ScanStore
from backend.watch_store import WatchStore


def attention_snapshot(
    *,
    scan_store: ScanStore,
    watch_store: WatchStore,
    review_store: ReviewStore,
    watcher_error: str | None = None,
) -> dict[str, Any]:
    reviewed = review_store.reviewed_keys()
    items: list[dict[str, Any]] = []
    covered_scans: set[str] = set()

    if watcher_error:
        items.append(
            {
                "key": "watcher_error",
                "kind": "watcher_error",
                "id": "watcher",
                "review_kind": None,
                "filename": "",
                "reason": "The last folder check did not finish. AgentShield will try again.",
                "created_at": None,
                "scan_id": None,
                "href": "#/watched",
                "reviewable": False,
                "dismissible": False,
                "action_label": "Open watched folders",
            }
        )

    for record in watch_store.list_quarantine():
        if review_key("quarantine", record.id) in reviewed:
            if record.scan_id:
                covered_scans.add(record.scan_id)
            continue
        if record.scan_id and review_key("scan", record.scan_id) in reviewed:
            covered_scans.add(record.scan_id)
            continue
        name = record.filename or "this file"
        items.append(
            {
                "key": review_key("quarantine", record.id),
                "kind": "quarantine",
                "id": record.id,
                "review_kind": "quarantine",
                "filename": record.filename or "",
                "reason": (
                    f"{name} is being held so an assistant cannot read it. "
                    "Marking as reviewed only records that a person looked; it does not restore or allow the file."
                ),
                "created_at": record.created_at,
                "scan_id": record.scan_id,
                "href": "#/quarantine",
                "reviewable": True,
                "dismissible": True,
                "action_label": "Open quarantine",
            }
        )
        if record.scan_id:
            covered_scans.add(record.scan_id)

    for record in watch_store.list_flagged():
        if record.scan_id and (
            record.scan_id in covered_scans or review_key("scan", record.scan_id) in reviewed
        ):
            if record.scan_id:
                covered_scans.add(record.scan_id)
            continue
        if not record.scan_id and review_key("flagged", record.id) in reviewed:
            continue
        name = record.filename or "this file"
        items.append(
            {
                "key": review_key("flagged", record.id),
                "kind": "flagged",
                "id": record.id,
                "review_kind": "flagged",
                "filename": record.filename or "",
                "reason": f"{name} needs a look before you let an assistant use it.",
                "created_at": record.created_at,
                "scan_id": record.scan_id,
                "href": f"#/report/{record.scan_id}" if record.scan_id else "#/watched",
                "reviewable": True,
                "dismissible": True,
                "action_label": "Open result" if record.scan_id else "Open watched folders",
            }
        )
        if record.scan_id:
            covered_scans.add(record.scan_id)

    for row in scan_store.summary_rows():
        scan_id = row["id"]
        if scan_id in covered_scans or review_key("scan", scan_id) in reviewed:
            continue
        status = row.get("status")
        decision = row.get("decision")
        name = row.get("filename") or ("pasted text" if row.get("source_type") == "text" else "this document")
        if status == "failed":
            kind = "failed"
            reason = f"The check of {name} did not finish, so it should not go to an assistant."
        elif decision == "flag":
            kind = "flagged"
            reason = f"{name} needs a look before you let an assistant use it."
        elif decision == "block":
            kind = "blocked"
            reason = (
                f"{name} was blocked. Marking as reviewed only records that a person looked; "
                "it does not allow the file."
            )
        else:
            continue
        items.append(
            {
                "key": review_key("scan", scan_id),
                "kind": kind,
                "id": scan_id,
                "review_kind": "scan",
                "filename": row.get("filename") or "",
                "reason": reason,
                "created_at": row.get("created_at"),
                "scan_id": scan_id,
                "href": f"#/report/{scan_id}",
                "reviewable": True,
                "dismissible": True,
                "action_label": "Open result",
            }
        )

    counts = {
        "flagged": sum(1 for item in items if item["kind"] == "flagged"),
        "blocked": sum(1 for item in items if item["kind"] == "blocked"),
        "failed": sum(1 for item in items if item["kind"] == "failed"),
        "quarantine": sum(1 for item in items if item["kind"] == "quarantine"),
        "watcher_error": sum(1 for item in items if item["kind"] == "watcher_error"),
    }
    return {
        "items": items,
        "counts": counts,
        "unreviewed_count": len(items),
        "disclaimer": (
            "Detection is not guaranteed. Reviewing an item records that a person looked; "
            "it does not change the original scan decision or allow a blocked file."
        ),
    }


def review_targets_for_item(
    *,
    kind: str,
    item_id: str,
    watch_store: WatchStore,
    scan_store: ScanStore,
) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = [(kind, item_id)]
    scan_id: str | None = None
    if kind == "scan":
        scan_id = item_id
        if scan_store.get(item_id) is None:
            raise KeyError("not_found")
    elif kind == "quarantine":
        record = watch_store.get_quarantine(item_id)
        if record is None:
            raise KeyError("not_found")
        scan_id = record.scan_id
    elif kind == "flagged":
        record = next((item for item in watch_store.list_flagged() if item.id == item_id), None)
        if record is None:
            raise KeyError("not_found")
        scan_id = record.scan_id
    else:
        raise ValueError("invalid_kind")
    if scan_id:
        targets.append(("scan", scan_id))
        for flagged in watch_store.list_flagged():
            if flagged.scan_id == scan_id:
                targets.append(("flagged", flagged.id))
        for held in watch_store.list_quarantine():
            if held.scan_id == scan_id:
                targets.append(("quarantine", held.id))
    # Preserve order, drop duplicates.
    seen: set[tuple[str, str]] = set()
    unique: list[tuple[str, str]] = []
    for pair in targets:
        if pair in seen:
            continue
        seen.add(pair)
        unique.append(pair)
    return unique


def reviewable_targets(snapshot: dict[str, Any]) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in snapshot.get("items") or []:
        if not item.get("reviewable"):
            continue
        kind = item.get("review_kind")
        item_id = item.get("id")
        if not kind or not item_id:
            continue
        pair = (str(kind), str(item_id))
        if pair in seen:
            continue
        seen.add(pair)
        targets.append(pair)
        scan_id = item.get("scan_id")
        if scan_id:
            scan_pair = ("scan", str(scan_id))
            if scan_pair not in seen:
                seen.add(scan_pair)
                targets.append(scan_pair)
    return targets
