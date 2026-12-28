# AgentShield security audit

**Date:** 2025-12-28  
**Scope:** Full repository (security engine, Flask API, agent, React dashboard, Electron shell, MCP guard, research tooling, automated tests).  
**`.env`:** Not read or quoted in this audit.

## Executive summary

The project’s stated fail-closed posture is largely implemented: detection logic is isolated under `security_engine/`, scan failures and refusals do not return document bodies to agents or MCP callers, and the API persists scan metadata without `text` / `matched_text`. Two **medium** defects were found in the MCP guard (misleading timeout reporting on scan engine crashes, and fail-open PDF structural checks) and were **fixed with regression tests**. No **high** severity code defects were identified in this pass; remaining items are design limits, research-data caveats, and operational risks called out in the README.

## Methodology

Manual skeptical review of security-sensitive paths, cross-check against `README.md` and `.cursor/rules/agentshield.mdc`, and execution of the full automated test suites (Python, frontend, desktop).

---

## Requirements checklist

| Area | Result | Evidence |
|------|--------|----------|
| Six rule categories | **Pass** | `patterns.json` + `test_patterns_cover_six_categories` |
| Fail-closed scanning | **Pass** (with fixes noted below) | Engine `_failed_document` / `_failed_chunk`, API `scan_failed`, agent/MCP return no text on block/fail/refuse |
| Bypass / tool-surface tests | **Pass** | `tests/test_agent.py` (no shell/file tools, second-file ordering) |
| API key + localhost binding | **Pass** | `BIND_HOST = 127.0.0.1`, `hmac.compare_digest`, dev/Electron proxy inject key; CORS only for localhost origins |
| MCP path safety | **Pass** | `mcp_server/paths.py`, `files.py`, `tests/test_mcp_server_paths.py` |
| Held-out separation | **Pass** | Normalized-text overlap 0 between held-out and train/val/dev; `tests/test_heldout_separation.py` |
| Electron hardening | **Pass** | `windowOptions.js` (context isolation, sandbox, no Node); `desktop/tests/*.test.js` |
| Dashboard pages | **Pass** | Overview, Scanner, Threat report, History, Research, Settings; frontend policy tests ban HTML sinks and `VITE_` secrets |

---

## Findings

Severity scale: **High** = plausible confidentiality bypass or remote compromise on intended deployment; **Medium** = fail-closed violation, misleading security signal, or weak guard under adversarial input; **Low** = hardening / ops / honesty gaps; **Info** = verified behavior or accepted limitation.

### Fixed in this audit

| ID | Severity | Finding | Fix | Test |
|----|----------|---------|-----|------|
| F-01 | Medium | MCP `_run_with_timeout` swallowed scan engine exceptions and surfaced `scan timed out`, hiding real failures and complicating incident response. | Map unexpected executor exceptions to a `DocumentScanResult` with `status=failed` and the error message (still no document text). | `tests/test_mcp_scan_failure_reason.py` (fails before fix) |
| F-02 | Medium | `structural_file_check` for PDF returned `None` (allow) when `pypdf` could not parse the file, skipping a pre-scan structural gate. | Return `pdf structure could not be verified` (or `pdf validation unavailable` if `pypdf` missing). | `tests/test_mcp_server_guards.py::test_structural_invalid_pdf_refused` |
| F-03 | Low (test gap) | Held-out overlap with train/val/dev was documented in the report but not enforced in CI. | Added normalized-text overlap tests. | `tests/test_heldout_separation.py` |

### Verified secure / no change required

| ID | Severity | Finding | Status |
|----|----------|---------|--------|
| V-01 | Info | `security_engine/` has no Flask/React imports; detection is not duplicated in `backend/` or `agent/`. | Confirmed |
| V-02 | Info | API scan responses strip document fields (`assert_no_document_text`, no `matched_text` in JSON). | Confirmed (`backend/serialize.py`, `tests/test_backend.py`) |
| V-03 | Info | API refuses scans when the scanner raises; HTTP 500, no `decision: allow` (`test_scan_failure_does_not_return_allow`). | Confirmed |
| V-04 | Info | `secure_read` / MCP `secure_read_document` use byte snapshots; post-scan disk changes do not alter returned text. | Confirmed (agent + MCP tests) |
| V-05 | Info | Path traversal, symlinks/junctions, UNC/verbatim Win32 paths, ADS, reserved device names rejected for MCP; reasons do not leak outside secrets. | Confirmed |
| V-06 | Info | Electron: single-instance lock, navigation lock to dashboard origin, webview/window.open denied, backend logs redacted. | Confirmed |
| V-07 | Info | Dashboard static server: localhost-only host check, path traversal guard, CSP on static responses. | Confirmed |
| V-08 | Info | Research API serves only precomputed metrics; labels sanitized (`research_view.py`); no artifact paths in JSON (`test_research_comparison_strips_local_paths`). | Confirmed |
| V-09 | Info | `research/build_dataset.py` does not ingest `tests/data/heldout.csv`; ML training defaults are `research/data/train.csv` and `val.csv` only. | Confirmed |
| V-10 | Info | `compare_detectors.py` is evaluation-only; hybrid fail-closed mapping tested (`test_hybrid_fail_closed_never_allow`). | Confirmed |

### Known limitations (not fixed — by design or out of scope)

| ID | Severity | Finding | Notes |
|----|----------|---------|-------|
| L-01 | Info | **Detection is not guaranteed.** | README, API disclaimer, UI disclaimer components |
| L-02 | Info | **MCP guard is bypassable** if the host keeps native file, shell, or browser tools enabled. | README warning |
| L-03 | Info | **Rule-only detector** has low recall on paraphrased held-out attacks; hybrids trade false positives on benign text. | Research outputs; not retuned in this audit |
| L-04 | Info | Held-out and dev CSVs were authored by the project team (not independent corpora). | Honest evaluation caveat |
| L-05 | Low | `research/outputs/heldout/heldout_errors.csv` (local only, not API) includes full row **text** for misclassified examples. | Treat as sensitive research artifact |
| L-06 | Low | MCP audit append failures are swallowed (`OSError` ignored); ops may lose audit lines under disk full/permissions. | Fail-closed for documents; observability gap |
| L-07 | Low | Default MCP audit log path is `agentshield_mcp_audit.log` in the process cwd if `AGENTSHIELD_MCP_AUDIT_LOG` unset. | Configure explicit path in production |
| L-08 | Low | Dashboard Settings allow pasting the API key into **sessionStorage** for the tab (documented in UI). | Prefer dev/Electron proxy with env-only key |
| L-09 | Low | Flask `/health` and `/meta` are unauthenticated (bind is loopback-only). | Acceptable for local deployment model |
| L-10 | Low | API scan exceptions return HTTP 500 without a persisted history row (unlike engine-level failed status on success path). | Document content still not exposed |
| L-11 | Info | `mcp_server/demo_client.py` writes a demo secret file under the repo root when run manually. | Demo-only; not part of server startup |
| L-12 | Info | Many API/engine tests use stub scanners; integration coverage comes from scanner, extraction, MCP e2e, and agent tests. | Acceptable layering |

### README claims cross-check

| Claim | Supported by code? |
|-------|-------------------|
| Hybrid rules + ML + weighted / either-confident strategies | Yes (`security_engine/scanner.py`) |
| Fail-closed on scan/extraction errors | Yes (engine + client layers) |
| API key required, not in frontend source | Yes (`tests/test_frontend_policy.py`, proxy inject) |
| Electron starts/stops local API, context isolation | Yes (`desktop/src/main.js`) |
| MCP stdio guard, approved folders, no history in SQLite | Yes |
| MCP does not sandbox the host | Yes (limitation) |
| Held-out comparison via `compare_detectors.py` | Yes (does not train or edit thresholds) |

---

## Test execution (post-fix)

Run from repository root on 2025-12-28.

### Python (`pytest tests/`)

```
151 passed, 2 skipped in 25.30s
```

(Skips: optional ML artifact integration tests when artifacts are absent.)

### Frontend (`cd frontend && npm test`)

```
ℹ tests 7
ℹ pass 7
ℹ fail 0
```

### Desktop (`cd desktop && npm test`)

```
ℹ tests 18
ℹ pass 18
ℹ fail 0
```

---

## Recommendations (future work, not applied here)

1. Optional API endpoint or flag to persist **failed** scan attempts in SQLite for dashboard visibility (metadata only).
2. Structured logging for MCP scan failures (without document bodies).
3. Document that `heldout_errors.csv` may contain sensitive text and should not be published.
4. Periodic re-run of `tests/test_heldout_separation.py` when train/val or held-out rows change.

---

## Files touched by remediation

- `mcp_server/tools.py` — scan executor exception handling
- `mcp_server/guards.py` — PDF structural fail-closed
- `tests/test_mcp_scan_failure_reason.py` — new
- `tests/test_heldout_separation.py` — new
- `tests/test_mcp_server_guards.py` — invalid PDF case
- `docs/AUDIT.md` — this report