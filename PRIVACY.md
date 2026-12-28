# Privacy

AgentShield is designed to scan documents **on your computer**. There is no AgentShield cloud account and **no telemetry** to the project maintainers in version 0.1.0.

This describes the **desktop app and local API** as shipped. If you run extra software (Cursor, Claude Desktop, your own scripts), those products have their own policies.

## Documents are scanned locally

- File bytes and pasted text are processed by the security engine in the local Python process.
- The HTTP API binds to **`127.0.0.1` only**.
- AgentShield **does not** upload your documents, scan text, or API key to a project server.

Connecting Cursor or Claude Desktop still means **those hosts** may send allowed text to **their** model providers. AgentShield cannot stop that after an **allow**. Restrict other tools in the host so files are not read around the guard.

## What is stored on disk

All of the following stay under your Windows user profile unless you change paths.

| Data | Location | Contents |
|------|----------|----------|
| Settings | `%APPDATA%\AgentShield\config.json` | Approved folders, setup flag |
| API key | `%APPDATA%\AgentShield\credentials.json` | Auto-generated secret; do not share |
| Scan history | `%APPDATA%\AgentShield\instance\` (SQLite) | Decision, scores, rule ids, filename, timestamps — **not** document bodies or `matched_text` |
| Folder-watch index | same instance directory | Paths and scan metadata for watched folders |
| Quarantine copies | `%APPDATA%\AgentShield\instance\quarantine\` (default) | **Full file bytes** of items the watcher moved aside |
| Optional overrides | `%APPDATA%\AgentShield\.env` | Advanced; not created by default |
| API log | `%APPDATA%\AgentShield\logs\backend.log` | Operational lines; values that look like secrets are redacted |
| MCP session log | `%APPDATA%\AgentShield\logs\mcp.log` | Timestamps of MCP sessions when configured |
| MCP audit log | `%APPDATA%\AgentShield\logs\mcp_audit.log` | Timestamp, tool name, **file name**, decision, risk score |

Uninstalling the program does **not** delete `%APPDATA%\AgentShield`. Delete that folder yourself for a full wipe.

## What is logged

- **MCP audit:** tool, file name, decision, risk score. **Not** document bodies or secrets.
- **Folder watcher:** action, decision, status, file name. **Not** file contents.
- **Backend log:** process and request diagnostics with simple secret redaction. Treat the file as private; it can still contain paths and error strings.
- **Dashboard session:** pasted document text may appear on the threat report **in the current UI session**. Stored scan records keep detector findings only, not the source text.

## What is never stored (by AgentShield)

AgentShield does **not**:

- Send documents or prompts to the maintainers
- Write full document text or `matched_text` into the scan SQLite database
- Put your API key into the dashboard JavaScript bundle or the installer
- Require an online account

The installer and GitHub download are ordinary HTTPS downloads from GitHub (or whatever host you used). GitHub’s own logs apply to that download.

## Third-party models

The default detector is a local scikit-learn SVM plus on-disk rules. Optional DistilBERT weights, if installed, also run **offline**. They are not a network API.

## Your choices

- Pick **approved folders** narrowly.
- Delete `%APPDATA%\AgentShield` to erase history, logs, key, and quarantine.
- Do not commit `.env` or `credentials.json`.
