# AgentShield security audit

**Date:** 2025-12-29  
**Scope:** Full repository — security engine, Flask API, agent, React dashboard, Electron shell, MCP guard, Claude Code hooks/CLI, packaging scripts, docs/README/landing claims.  
**Excluded:** `.env` (not read or quoted); `tests/data/heldout.csv` (not read, edited, or used for tuning).

## Executive summary

AgentShield’s fail-closed posture is largely sound: detection stays in `security_engine/`, scan failures and refusals do not return document bodies to agents or MCP callers, the API stores scan metadata without `text` / `matched_text`, and the dashboard avoids HTML sinks for document content. This pass found **one high** and **three medium** defects in URL fetch / hook integration and agent-visible config validation; all were **fixed with regression tests**. Prior audit fixes (MCP scan exception mapping, PDF structural fail-closed, held-out overlap tests) remain in place. Remaining items are documented design limits, bypass surfaces, and operational caveats.

## Methodology

Skeptical manual review of security-sensitive paths, cross-check against `README.md`, `docs/LIMITATIONS.md`, and `.cursor/rules/agentshield.mdc`, plus full automated suites (Python, frontend, desktop). No dependency licence audit beyond confirming `docs/THIRD_PARTY.md` and installer forbid-list for shipped secrets.

---

## Requirements checklist (2025-12-29)

| Area | Result | Notes |
|------|--------|-------|
| Extended file types + zip-bomb limits | **Pass** | `security_engine/extraction/zip_safe.py`, `mcp_server/guards.py`, `tests/test_extended_formats.py`, `tests/test_mcp_server_guards.py` |
| `scan_content` / `secure_fetch_url` | **Pass** (after fixes) | SSRF validation, redirect re-check, size/time limits, fetch **off by default**; HTTPS now pins resolved IP (F-04) |
| Action guard + signed approvals | **Pass** | `security_engine/action_guard/`, signed control files via `control_integrity.py`, `tests/test_action_guard_*.py`, `tests/test_control_tamper_resistance.py` |
| Claude Code hooks + CLI | **Pass** (after F-05) | Pre/Post tool hooks; WebFetch respects Settings URL-fetch toggle |
| Pause protection + control signing | **Pass** | Signed `protection_pause.json`, max duration, tamper ignored |
| Notifications | **Pass** | Policy tests; no document text in notifier payloads |
| Connect AI tools (config backups, no secrets in MCP env) | **Pass** (after F-06) | `backupConfigFile` before overwrite; `validate_agent_visible_environ` / `validateAgentVisibleEnv` |
| Dashboard (no raw HTML for scan text, no keys in frontend source) | **Pass** | `frontend/tests/*`, `sanitize.js`, CSP on static server |
| API (key, localhost bind, no document storage) | **Pass** | `BIND_HOST = 127.0.0.1`, `assert_no_document_text`, SQLite payload JSON only |
| Electron security | **Pass** | `windowOptions.js`, sandbox, no Node in renderer, webview/window.open denied |
| Logs (no document text, redaction) | **Pass** | MCP audit fields capped/sanitized; `redactLine` for backend logs |
| Installer / packaging | **Pass** | `desktop/scripts/verify-package-contents.ps1` forbids `.env` and `credentials.json` in bundles |

---

## Findings

Severity: **High** = plausible confidentiality bypass on intended deployment; **Medium** = fail-closed violation, misleading security signal, or SSRF/guard weakness; **Low** = hardening / ops / honesty gaps; **Info** = verified behavior or accepted limitation.

### Fixed in this audit (2025-12-29)

| ID | Severity | Finding | Fix | Test |
|----|----------|---------|-----|------|
| F-04 | **High** | `mcp_server/url_fetch.py` validated DNS to public IPs but **HTTPS** used `HTTPSConnection(hostname, …)`, so a resolver could return a public IP at validation time and a loopback/private IP at connect time (DNS rebinding). HTTP already connected to `ips[0]`. | Open TCP to the validated `ips[0]`, TLS with `server_hostname=host`, attach socket to `HTTPSConnection` (same Host/SNI semantics). | `tests/test_mcp_url_fetch.py::test_https_request_uses_resolved_ip_not_hostname` |
| F-05 | **Medium** | Claude Code `WebFetch` hook **forced** `AGENTSHIELD_MCP_URL_FETCH_ENABLED=1`, bypassing the desktop **Settings** toggle and README “off by default” for URL fetch. | Deny `WebFetch` when URL fetch is not enabled in the hook child environment; use parent `environ` unchanged. | `tests/test_agentshield_cli.py::test_hook_webfetch_denied_when_url_fetch_disabled` |
| F-06 | **Medium** | `desktop/src/agentVisibleEnv.js` `CONTROL_BASENAMES` omitted `credentials.json` while Python `agentshield_paths.py` treats it as sensitive — MCP env could reference that basename without a desktop-side violation. | Add `credentials.json` to `CONTROL_BASENAMES`. | `desktop/tests/agentVisibleEnv.test.js` |
| F-07 | **Medium** | SSRF URL allowlist accepted **decimal-encoded IPv4** hostnames (e.g. `http://2130706433/` → 127.0.0.1) without treating them as literal IPs. | Reject digit-only host labels; map integers in `0..2³²-1` through `_ip_blocked` before refusing other numeric hosts. | `tests/test_mcp_url_fetch.py::test_validate_public_http_url_blocks_unsafe_targets` (extended cases) |

### Fixed in prior audit (2025-12-28) — verified still present

| ID | Severity | Finding | Fix | Test |
|----|----------|---------|-----|------|
| F-01 | Medium | MCP `_run_with_timeout` mapped engine exceptions to `scan timed out`. | Surface `status=failed` with error message. | `tests/test_mcp_scan_failure_reason.py` |
| F-02 | Medium | PDF structural check allowed unparseable PDFs. | `pdf structure could not be verified`. | `tests/test_mcp_server_guards.py::test_structural_invalid_pdf_refused` |
| F-03 | Low | Held-out vs train/val/dev overlap not enforced in CI. | `tests/test_heldout_separation.py` | (same) |

### Verified secure / no change required

| ID | Severity | Topic | Status |
|----|----------|-------|--------|
| V-01 | Info | `security_engine/` isolated from Flask/React; no duplicated detection in `backend/` / `agent/` / `frontend/`. | Confirmed |
| V-02 | Info | API + `public_scan_payload` strip document fields; chunk rules omit `matched_text`. | Confirmed |
| V-03 | Info | MCP tools do not echo `scan_content` input; audit log has no bodies. | Confirmed |
| V-04 | Info | MCP path policy: traversal, UNC, ADS, symlinks, approved roots, protected control paths. | Confirmed |
| V-05 | Info | Approved-folder policy blocks home, drive root, repo roots, `.env`/keys in tree. | Confirmed |
| V-06 | Info | Protection pause: signed envelope, max 1 h, tamper/expiry ignored. | Confirmed |
| V-07 | Info | Dashboard server: localhost Host check, traversal guard, CSP on static assets. | Confirmed |
| V-08 | Info | Electron: context isolation, sandbox, preload bridge only (no raw `fs`/key in renderer). | Confirmed |
| V-09 | Info | Connect flows: JSON merge, backups before write, agent-visible env allowlist. | Confirmed |
| V-10 | Info | Action guard taint after `scan_content` block; approvals signed when written by desktop. | Confirmed |
| V-11 | Info | `secure_fetch_url` disabled unless env truthy; redirect targets re-validated. | Confirmed |
| V-12 | Info | Zip bomb limits on OOXML; extended formats covered in engine tests. | Confirmed |

### Known limitations (not fixed — by design or out of scope)

| ID | Severity | Finding | Notes |
|----|----------|---------|-------|
| L-01 | Info | Detection is not guaranteed. | README, API disclaimer, UI copy |
| L-02 | Info | MCP guard is bypassable if the host keeps native file/shell/browser tools without hooks. | README; Connect warns on risky MCP servers |
| L-03 | Info | Protection **pause** (signed) deliberately allows blocked/flagged reads/scans until expiry. | User-initiated; audited as `paused_allow` |
| L-04 | Info | Flask API `/scan/file` allows fewer suffixes than MCP (`backend/app.py` vs `security_engine.extraction.formats`). | Dashboard scanner matches API; MCP is wider by design |
| L-05 | Low | MCP audit append failures swallowed (`OSError`); possible silent audit loss. | Documents still fail closed |
| L-06 | Low | Dashboard may store API key in `sessionStorage` for browser dev; Electron injects via proxy. | Documented in Settings |
| L-07 | Low | `/health` and `/meta` unauthenticated (bind is loopback-only). | Local deployment model |
| L-08 | Low | SSRF fetcher does not pin certificate public keys; relies on system CA + hostname verification. | Acceptable for public http(s) pages |
| L-09 | Low | Non-standard IP encodings in hostnames (hex octets, mixed encodings) not exhaustively blocked beyond literals and decimal hosts. | Rare; DNS still re-checked at connect |
| L-10 | Info | `research/outputs` may contain misclassification row text locally; not exposed via API. | Same as prior audit |
| L-11 | Info | Many API tests use stub scanners; integration covered by engine, MCP e2e, agent, and hook tests. | Layered testing |

### README / docs claims cross-check

| Claim | Supported? |
|-------|------------|
| URL fetch **off by default** (MCP + hooks when Settings off) | Yes (after F-05; README updated for WebFetch) |
| SSRF-hardened fetch (no credentials, size/time/redirect limits) | Yes (`mcp_server/url_fetch.py`) |
| No document text in API history | Yes |
| Signed control files for pause / approved-dir snapshot | Yes |
| Claude hooks block control-file mutation via Write/Edit/Bash | Yes (`agentshield_cli/hook.py`) |
| Installer excludes `.env` / `credentials.json` from payload | Yes (`verify-package-contents.ps1`) |
| Six rule categories | Yes (`tests/test_patterns_cover_six_categories` or equivalent) |

---

## Test execution (post-fix, 2025-12-29)

Run from repository root.

### Python (`python -m pytest tests/`)

```
291 passed, 3 skipped in 52.66s
```

(Skips: optional ML artifact integration when artifacts are absent.)

### Frontend (`cd frontend && npm test`)

```
ℹ tests 35
ℹ pass 35
ℹ fail 0
```

### Desktop (`cd desktop && npm test`)

```
ℹ tests 63
ℹ pass 63
ℹ fail 0
```

---

## Files touched by remediation (2025-12-29)

- `mcp_server/url_fetch.py` — HTTPS IP pinning; decimal hostname blocking
- `agentshield_cli/hook.py` — respect URL-fetch Settings for `WebFetch`
- `desktop/src/agentVisibleEnv.js` — `credentials.json` in control basename list
- `tests/test_mcp_url_fetch.py` — SSRF regression tests
- `tests/test_agentshield_cli.py` — hook URL-fetch policy test
- `desktop/tests/agentVisibleEnv.test.js` — credentials basename test
- `README.md` — WebFetch vs Settings alignment
- `docs/AUDIT.md` — this report

---

## Recommendations (future work, not applied here)

1. Optional structured MCP audit write failures (metrics only, no document bodies).
2. Expand hostname normalization tests for additional IP literal encodings if threat model requires it.
3. Document API vs MCP format list explicitly in `docs/LIMITATIONS.md` if users expect parity.
4. Persist API **failed** scan attempts as metadata-only rows for dashboard visibility.