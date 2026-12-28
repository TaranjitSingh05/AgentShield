# Contributing

Thanks for helping. AgentShield is a **risk-reduction** tool; keep that honesty in code, tests, and docs.

## Before you start

- Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md) and [.cursor/rules/agentshield.mdc](.cursor/rules/agentshield.mdc).
- Open an issue first for large changes.
- Do **not** add dependencies to `requirements.txt` or `package.json` without agreement in the issue.

## Rules that will get a change rejected

- Detection logic outside `security_engine/` (no copies in `backend/`, `agent/`, or `frontend/`).
- `security_engine/` importing Flask, React, or Electron.
- Treating a failed, timed-out, or unclear scan as **allow**.
- Copy that says AgentShield **guarantees**, **prevents all**, or **stops all** attacks.
- Secrets, `.env` files, or real user documents in the PR.
- Reading or pasting `.env` into issues or reviews.

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\scripts\dev.ps1
```

- Python tests: `pytest`
- Dashboard: `npm test` in `frontend/`
- Desktop: `npm test` in `desktop/`

Add tests in `tests/` (and the matching Node test folder) for each feature.

## Pull requests

- Keep diffs focused. Describe the **why**.
- Update [CHANGELOG.md](CHANGELOG.md) under `Unreleased` when behaviour changes.
- User-facing strings must stay consistent with LIMITATIONS.md.

Security bugs: [SECURITY.md](SECURITY.md), not a public issue.
