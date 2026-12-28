# AgentShield

AgentShield scans documents for **prompt injection** and related manipulation attempts **before** an AI agent’s model reads them. Detection combines rule-based checks, machine learning, and hybrid approaches. A Flask API, protected reader, demo agent, React dashboard, and Electron desktop shell sit on top of this core. Detection is not guaranteed.

## Repository layout

| Path | Purpose |
|------|---------|
| `security_engine/` | Pure Python detection logic (rules, ML, hybrid). **No** Flask or React dependencies. |
| `backend/` | Flask REST API that orchestrates scanning and serves the app. |
| `agent/` | Protected file reader and demo AI agent that only receives scan-approved content. |
| `frontend/` | React dashboard for scans, results, and configuration. |
| `desktop/` | Electron shell. It serves the dashboard, starts the local API, and stops that API when the app quits. |
| `research/` | Experiments and benchmarks comparing detectors. |
| `mcp_server/` | Stdio MCP guard in front of scanned file access (for Cursor, Claude Desktop, etc.). |
| `tests/` | Automated tests for engine, API, and integrations. |

## Prerequisites

- **Python 3.10+** (recommended for development)
- **Node.js 18+** (later, for `frontend/` and `desktop/`)
- Git (optional but recommended)

## Python environment (Windows)

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If script execution is blocked:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Deactivate when finished:

```powershell
deactivate
```

## How to run

From the project root in PowerShell:

```powershell
.\scripts\dev.ps1
```

The script activates `.venv`, installs dashboard dependencies when `frontend/node_modules` is missing, and starts the API (`python -m backend`) and the dashboard (`npm run dev`) as background processes. It reads the API bind address from `backend/config.py` (and `AGENTSHIELD_PORT` when that variable is set) and the dashboard port from `frontend/vite.config.js`. It waits until `/health` responds, then prints the API and dashboard addresses.

Leave the dashboard API base URL empty. The Vite dev server proxies API requests and attaches the API key on the server from the environment. The key is not stored in frontend code or in a `VITE_` variable.

Stop both processes:

```powershell
.\scripts\dev.ps1 -Stop
```

If the dashboard says "The API could not be reached", the API or the dev server is not running. Run `.\scripts\dev.ps1` again and open the dashboard address it prints.

### Desktop app

From `desktop/`, `npm run dev` builds the dashboard and opens the Electron window. The window keeps context isolation on and Node integration off. The main process starts `python -m backend` and stops it when the app quits. Leave the dashboard API base URL empty: the shell forwards API calls and attaches the API key from the environment.

Packaging the Windows app, including Python and the model files, is described in `desktop/README.md`.

### Other platforms

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Development status

- [x] Folder structure and tooling baseline
- [x] Security engine (rules, ML, hybrid)
- [x] Flask API
- [x] Protected reader and demo agent
- [x] React dashboard
- [x] Electron desktop app
- [x] Research benchmarks

## MCP guard server

The MCP guard exposes a small **stdio** MCP server that sits between an AI host and your documents. Hosts call `secure_read_document` for files under configured folders; bytes are scanned with the same AgentShield engine as the REST API. Only scan-**allowed** text is returned, prefixed as untrusted data. `scan_text` runs the engine on pasted text and never echoes the input. `list_approved_documents` lists names and sizes only.

**What it does**

- Restricts reads to explicit on-disk folder roots (no symlink or junction follow, no `..` traversal).
- Enforces file size limits, bounded tool output size, and structural checks (for example binary `.txt`, DOCX zip metadata, PDF page count) before scanning.
- Logs tool decisions to a local audit file (not document bodies).
- Limits concurrent scans so parallel agent sessions do not exhaust threads.

**What it does not do**

- It is **not** a guarantee that all prompt injection will be caught.
- It does **not** protect files the agent reads through other tools (native file read, shell, browser, etc.).
- It does **not** write scan rows into the Flask/SQLite dashboard history (that path is API-only today).
- It does **not** sandbox the host process; misconfigured approved folders still expose everything under those trees.

**Warning:** AgentShield protects only documents read through its tools. The agent's own file-reading, browser, and shell tools must be **disabled or restricted** in the host, or the model can bypass the guard entirely.

### Start the server (PowerShell)

From the project root, with the virtual environment activated and approved folders set:

```powershell
$env:AGENTSHIELD_APPROVED_DIRS = "<PATH_TO_APPROVED_FOLDER>"
$env:AGENTSHIELD_MCP_AUDIT_LOG = "<PATH_TO_AUDIT_LOG_FILE>"
python -m mcp_server
```

Optional tuning uses the environment variable **names** below (set values as needed; do not commit secrets):

- `AGENTSHIELD_APPROVED_DIRS`
- `AGENTSHIELD_MAX_FILE_BYTES`
- `AGENTSHIELD_SCAN_TIMEOUT`
- `AGENTSHIELD_FLAG_REQUIRES_APPROVAL`
- `AGENTSHIELD_MCP_AUDIT_LOG`
- `AGENTSHIELD_MCP_MAX_TOOL_RESULT_CHARS`
- `AGENTSHIELD_MCP_MAX_CONCURRENT_SCANS`
- `AGENTSHIELD_MCP_MAX_LIST_FILES`

### Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "agentshield": {
      "command": "<PYTHON_EXE>",
      "args": ["-m", "mcp_server"],
      "cwd": "<PROJECT_ROOT>",
      "env": {
        "AGENTSHIELD_APPROVED_DIRS": "<PATH_TO_APPROVED_FOLDER>",
        "AGENTSHIELD_MCP_AUDIT_LOG": "<PATH_TO_AUDIT_LOG_FILE>"
      }
    }
  }
}
```

### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "agentshield": {
      "command": "<PYTHON_EXE>",
      "args": ["-m", "mcp_server"],
      "cwd": "<PROJECT_ROOT>",
      "env": {
        "AGENTSHIELD_APPROVED_DIRS": "<PATH_TO_APPROVED_FOLDER>",
        "AGENTSHIELD_MCP_AUDIT_LOG": "<PATH_TO_AUDIT_LOG_FILE>"
      }
    }
  }
}
```

Replace `<PYTHON_EXE>`, `<PROJECT_ROOT>`, `<PATH_TO_APPROVED_FOLDER>`, and `<PATH_TO_AUDIT_LOG_FILE>` with your paths. Restrict or remove other MCP/file tools in the host if you rely on this guard.

## Safety posture

AgentShield aims to **reduce risk**, not eliminate it. No detector can guarantee that all prompt injections will be caught. Failed or errored scans must **not** pass document content to the model—see `.cursor/rules/` for project conventions.