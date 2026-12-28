from __future__ import annotations

from enum import Enum

from security_engine.scanner import ScanDecision, ScanStatus


class WatchAction(str, Enum):
    ALLOW = "allow"
    FLAG = "flag"
    QUARANTINE = "quarantine"


def action_for_scan(*, status: ScanStatus | str, decision: ScanDecision | str) -> WatchAction:
    """Map a scan outcome to a filesystem action.

    Fail closed: failed or unclear status is quarantined, never treated as allow.
    Allowed files stay in place. Flagged files stay for review. Blocked files
    are quarantined.
    """

    status_value = status.value if isinstance(status, ScanStatus) else str(status)
    decision_value = decision.value if isinstance(decision, ScanDecision) else str(decision)
    if status_value != ScanStatus.OK.value:
        return WatchAction.QUARANTINE
    if decision_value == ScanDecision.BLOCK.value:
        return WatchAction.QUARANTINE
    if decision_value == ScanDecision.FLAG.value:
        return WatchAction.FLAG
    if decision_value == ScanDecision.ALLOW.value:
        return WatchAction.ALLOW
    return WatchAction.QUARANTINE
