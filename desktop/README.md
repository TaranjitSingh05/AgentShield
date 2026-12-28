# AgentShield desktop

The Electron shell opens the React dashboard and owns the local Python API.

- Context isolation is on, Node integration is off, and the renderer sandbox is on.
- The preload script exposes no Node APIs.
- The window loads `http://127.0.0.1` only. That local server serves `frontend/dist` and forwards `/health`, `/meta`, `/stats`, `/results`, `/scan`, and `/research` to the API.
- The API key stays in the main process. It is added to forwarded requests when the page did not send one. It is not written into the dashboard bundle.
- The shell starts `python -m backend` after the app is ready and stops that process when the app quits. If `/health` does not succeed, the dashboard window is not opened.
- Scan results are stored under `%APPDATA%\AgentShield\instance`. The install folder is not used for that database.
- Detection is not guaranteed. A failed scan must not be treated as a clean document.

## Run from the repository (Windows)

Use the project virtual environment and a `.env` file at the repository root. `AGENTSHIELD_API_KEY` must be set. The model provider keys are only needed for the separate demo agent.

```powershell
cd desktop
npm install
npm run dev
```

`npm run dev` builds the dashboard, then starts Electron. Electron uses `.venv\Scripts\python.exe` when that interpreter exists.

`npm start` skips the dashboard rebuild and still requires `frontend/dist`.

Environment files are applied only for variables that are not already set, in this order:

1. The process environment
2. `%APPDATA%\AgentShield\.env`
3. The repository `.env` (this development layout only)

The backend log is `%APPDATA%\AgentShield\logs\backend.log`. Lines that look like secrets are redacted. The log can still contain operational detail, so treat it as private.

## Package for Windows

The packaged app is built on this machine for this machine's architecture (64-bit x64 or ARM64). It contains:

- Electron and the production dashboard
- Embeddable CPython 3.12.8 with the packages from `requirements.txt` (PyTorch is installed from the CPU wheel index first, so the runtime is not a CUDA build)
- The API and engine source needed at runtime: `backend/`, `security_engine/`, and `project_env.py`
- Model files copied from `security_engine/ml_engine/artifacts/`

The scan API loads `tfidf_linear_svm_calibrated.joblib` (under 1 MB). **DistilBERT / PyTorch / Transformers are not packaged** for 0.1.0; `pretrained_distilbert_prompt_injection_v01` is excluded and verification fails if it appears in staging. `docs/THIRD_PARTY.md`, `LICENSE`, and `NOTICE` are copied into `staging/agentshield`. `research/outputs` metrics are copied when present so the Research page can read precomputed CSV/JSON. `.env` is not copied.

From `desktop/`:

```powershell
npm install
npm run pack:win
```

`npm run pack:win` runs `scripts/pack-windows.ps1`, which:

1. Generates `desktop/build/icon.ico`.
2. Builds the dashboard with Vite and stages `desktop/staging` via `prepare-windows-resources.ps1` (embeddable CPython 3.12, `requirements-runtime.txt` without PyTorch, pruned site-packages, metrics-only research files, production SVM only).
3. Verifies the staged tree contains no `.env`, held-out error dumps, `tests/data`, or DistilBERT artifacts; requires `docs/THIRD_PARTY.md` and the SVM joblib.
4. Runs `electron-builder` to produce `desktop/release/win-unpacked` and an **NSIS** installer `AgentShield-<version>-setup.exe` (no portable zip; the zip target hung on large archives).
5. Writes `AgentShield-<version>-setup.exe.sha256`.

End-user install steps: [docs/INSTALL.md](../docs/INSTALL.md).

The build is unsigned (`signAndEditExecutable` is off). SmartScreen will warn until you sign the installer with your own certificate. The NSIS archive step can take **longer than a few minutes** on a ~1.5 GB payload; set `build.compression` to `normal` or `maximum` in `package.json` for a smaller download at the cost of a longer build. If `npm install` skips the `electron-winstaller` script, run `node .\script\select-7z-arch.js` from `desktop/node_modules/electron-winstaller` (must be the package root, not `desktop/`). The first package needs network access and several gigabytes of free disk. Later runs reuse `desktop/staging/python` when `python.exe` is already there and only refresh packages that changed.

Give the packaged app a key without putting it in the installer. Either set `AGENTSHIELD_API_KEY` before launch, or create a `.env` file that the shell can read. For an installed build the files are checked in this order, and an existing variable wins:

1. The process environment
2. `.env` next to `AgentShield.exe` in the install folder
3. `%APPDATA%\AgentShield\.env`

The same `.env` names as `.env.example` work. Do not place `.env` in `desktop/staging`.

The staged Python `._pth` file adds `..\agentshield` and `import site`, so `python.exe` can import `backend` and the installed packages. The packaged process also sets `AGENTSHIELD_INSTANCE_DIR` to the per-user instance folder and `PYTHONNOUSERSITE=1`.

`desktop/staging/` and `desktop/release/` are local build output. Do not commit them.
