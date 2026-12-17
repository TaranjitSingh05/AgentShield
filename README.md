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