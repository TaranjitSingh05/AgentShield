# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning follows [SemVer](https://semver.org/) where practical.

## [0.1.0] — 2026-12-29

First public desktop release under the **Apache License 2.0**. Detection **reduces risk**; it does **not** guarantee that prompt injection is caught.

### Added

- Local Windows app (Electron) with React dashboard: overview, scanner, threat report, history, research comparison, settings, setup wizard, Connect your AI tools
- Security engine isolated from the UI: rules, calibrated TF-IDF SVM, weighted / either-confident hybrids, fail-closed scan failures
- Flask API on `127.0.0.1` with API-key auth for scan routes; scan history without document bodies
- Stdio MCP guard (`secure_read_document`, `scan_text`, `list_approved_documents`) for Cursor and Claude Desktop
- Folder watch with metadata logging and local quarantine (full files only when quarantined)
- Windows NSIS installer `AgentShield-0.1.0-setup.exe` (unsigned) and SHA-256 sidecar from the pack script
- Held-out comparison artefacts under `research/results/` and limitations write-up in `docs/LIMITATIONS.md`

### Known limitations

- Unsigned installer; SmartScreen may warn
- MCP does not write dashboard history
- Other host file/shell/browser tools bypass the guard if left enabled
- Production detector is rules + SVM only; DistilBERT is research-only in source and is **not** in the Windows installer
- See [docs/LIMITATIONS.md](docs/LIMITATIONS.md)

[0.1.0]: https://github.com/TaranjitSingh05/AgentShield/releases/tag/v0.1.0
