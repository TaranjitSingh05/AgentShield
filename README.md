# AgentShield

AgentShield scans documents for **prompt injection** and related manipulation attempts **before** an AI agent’s model reads them. Detection combines rule-based checks, machine learning, and hybrid approaches; a Flask API, protected reader, demo agent, React dashboard, Electron desktop shell, and research comparisons will sit on top of this core.

This repository currently contains **project scaffolding only**—no detection or UI features are implemented yet.

## Repository layout

| Path | Purpose |
|------|---------|
| `security_engine/` | Pure Python detection logic (rules, ML, hybrid). **No** Flask or React dependencies. |
| `backend/` | Flask REST API that orchestrates scanning and serves the app. |
| `agent/` | Protected file reader and demo AI agent that only receives scan-approved content. |
| `frontend/` | React dashboard for scans, results, and configuration. |
| `desktop/` | Electron wrapper around the dashboard and local services. |
| `research/` | Experiments and benchmarks comparing detectors. |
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
- [ ] Security engine (rules, ML, hybrid)
- [ ] Flask API
- [ ] Protected reader and demo agent
- [ ] React dashboard
- [ ] Electron desktop app
- [ ] Research benchmarks

## Safety posture

AgentShield aims to **reduce risk**, not eliminate it. No detector can guarantee that all prompt injections will be caught. Failed or errored scans must **not** pass document content to the model—see `.cursor/rules/` for project conventions.