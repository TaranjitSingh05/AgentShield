# AgentShield

AgentShield is a **local** Windows app that **scans** pasted text and supported documents **before** AI assistants read them. It combines rule checks and machine learning and returns **allow**, **flag**, or **block**.

It **reduces risk** from known injection patterns and many malicious phrasings. It **complements**—it does not replace—tool restrictions and human review.

> Detection is **not guaranteed**. Prompt injection is adversarial. Failed or unclear scans must **not** be treated as safe. AgentShield protects only documents read through its tools; disable or restrict other file, shell, and browser tools in the agent host.

## What it can do

- Scan **`.txt` / `.text`**, **`.pdf`**, **`.docx`**, **`.html` / `.htm`**, **`.md`**, **`.eml`**, **`.xlsx`**, **`.csv`**, **`.pptx`**, **`.rtf`**, **`.json`**, and pasted text on your PC (default file size cap **25 MB**, pasted text cap **500,000** characters). Hidden or non-visible spans (comments, metadata, hidden rows/slides, script bodies as inert text, etc.) are extracted and surfaced as **warning signals**, not proof of attack. **OCR for images is off by default** (no OCR dependency in the default install).
- Use a **fail-closed** posture: if extraction or scanning fails, times out, or is unclear, content is **not** treated as safe or forwarded as approved input.
- Show **allow / flag / block** with rule explanations when a pattern matches.
- Restrict MCP reads to **folders you approve** (no symlink/junction follow, no `..` traversal).
- Scan **non-file content** through MCP: **`scan_content`** (web excerpts, tool output, email bodies) and optional **`secure_fetch_url`** (public http(s) pages only — **off by default**, enable in Settings).
- Connect **Cursor** or **Claude Desktop** from the desktop app (one-click MCP config).
- **Claude Code hooks** (optional): install `PreToolUse` / `PostToolUse` hooks from **Connect AI tools** so native `Read` / `WebFetch` calls are scanned before Claude runs them, with session taint for destructive/outbound tools. See [Claude Code enforcement](#claude-code-enforcement-honest-scope) below.
- Run **offline** after install. Scanning does not upload documents to AgentShield servers (there are none).

Live detection in the **released Windows app** is **rules + calibrated TF-IDF SVM** (weighted hybrid). **DistilBERT is a research experiment** in the repository (`research/compare_detectors.py`); it is **not** part of the 0.1.0 installer and **does not** run in production scans.

## What it cannot do

| Limitation | Detail |
|------------|--------|
| **Not omniscient** | Novel, paraphrased, multilingual, or multimodal attacks can pass even when rules and models run successfully. |
| **Not a host sandbox** | Files read via shell, native file tools, browser, or other MCP tools **bypass** AgentShield unless those tools are disabled or restricted in the host. |
| **Not all file types** | Other formats are out of scope unless you convert them first. |
| **Not unbounded size** | Oversize or malformed inputs are refused or fail closed rather than silently passed through. |
| **Not offline anomaly detection** | Behaviour after a successful **allow** (tool misuse, network calls) is outside the scanner. |
| **Not the same as human review** | **Flag** decisions expect human judgment; treating flag as allow removes much of the safety benefit. |
| **Unsigned Windows build** | The shipped installer is not code-signed; SmartScreen may warn. |

On an internal 60-row held-out set (December 2026), the hybrid configuration **detected 90% of labelled attacks** with **three paraphrase misses**, and flagged many benign educational lines. That set is small and author-curated—not real-world enterprise performance. Full caveats: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Install (Windows 10/11, 64-bit)

1. Download **`AgentShield-0.1.0-setup.exe`** from [Releases](https://github.com/TaranjitSingh05/AgentShield/releases).
2. Optional: check the published **SHA-256** (`.sha256` file on the same release).
3. Run the installer. You can change the folder (default is under your user profile).
4. If **Windows SmartScreen** appears: **More info → Run anyway**. The build is unsigned.
5. Open **AgentShield** from the Start menu.

You need about **2 GB** free for a full install. An internet connection is **not** required for daily use after installation.

Step-by-step, uninstall, and log locations: [docs/INSTALL.md](docs/INSTALL.md).

## Quick start

1. On first launch, finish the **setup wizard** and pick the folders AI tools may read through AgentShield. The app creates a local API key in your private app data; you do not paste secrets into the installer.
2. Open **Document scanner**. Paste text or upload a supported file.
3. Read the decision:
   - **Allow** — the scanner did not treat the content as an injection. This is **not** a guarantee.
   - **Flag** — review it yourself before any agent uses the file.
   - **Block** / **Failed** — do not send that content to a model.
4. Optional: **Connect your AI tools** (see below).
5. Try the built-in samples (harmless vs injection) from the scanner or the Connect self-test.

Settings and logs live under `%APPDATA%\AgentShield\` (not in the install folder). Details: [PRIVACY.md](PRIVACY.md).

## Connecting AI tools

Open **Connect your AI tools** in the desktop app (this page does nothing useful in a browser-only dashboard).

1. Click **Set up Cursor** or **Set up Claude Desktop**.
2. Review the generated MCP snippet (paths point at the Python runtime shipped with AgentShield).
3. Create or update the config file. Existing files are backed up first.
4. In the host, **disable or restrict** native file, shell, and browser tools, or the model can skip AgentShield entirely.
5. Restart Cursor or Claude Desktop, then run **MCP guard probe** in AgentShield.

Manual JSON (development from source) is in the [MCP section](#mcp-guard-from-source) below.

### Claude Code enforcement (honest scope)

Official hook reference: [Claude Code hooks](https://code.claude.com/docs/en/hooks) (March 2026 docs).

**What installation does**

- Adds command hooks to **`~/.claude/settings.json`** that run `python -m agentshield_cli hook` on:
  - **`PreToolUse`**: `Read`, `WebFetch`, `WebSearch`, `Bash`, `Write`, `Edit`
  - **`PostToolUse`**: `Read`, `WebFetch`
- Hooks use **`onFailure: "block"`** so a crashed, timed-out, or non-zero hook **does not** let the tool proceed (fail closed).
- **`PreToolUse`** decisions use `hookSpecificOutput.permissionDecision` of `deny` or `ask` (see Anthropic docs).
- **`Read`**: scans bytes from **approved folders only** (same rules as MCP). **Block**, **flag** (when flags are refused), **failed**, and **refused** scans → **deny**.
- **`WebFetch`**: When **URL fetch** is enabled in Settings, AgentShield fetches and scans the URL inside the hook (SSRF-hardened fetcher). Unsafe content → **deny**. If URL fetch is off, the hook **denies** `WebFetch` (same default as MCP `secure_fetch_url`).
- **`PostToolUse`**: records session **taint** after reads/fetches so later **Bash / Write / Edit** (and outbound-class actions) can be **denied** or **escalated to `ask`** per your action-guard policy in Settings.
- The desktop app shows the **exact JSON** first, backs up the settings file, and asks for confirmation. **Uninstall** removes only AgentShield hook entries.

**What is not enforced**

| Gap | Why it matters |
|-----|----------------|
| **`@` file mentions** | Claude Code injects `@` paths **without** calling `Read`, so **no `PreToolUse` hook** runs unless you block paths or set `CLAUDE_CODE_DISABLE_FILE_MENTIONS=1` (v2.1.299+). |
| **Skill / injected shell** | Injected skill commands use **`PreSkillShellCommand`**, not the same matchers; configure separately if needed. |
| **Other tools** | `Grep`, `Glob`, MCP tools, terminals outside matchers, plugins, etc. are **not** covered unless you extend hooks. |
| **`PostToolUse` rewriting** | Hooks run **after** a successful tool; only **`PreToolUse`** can stop `Read`/`WebFetch` before execution. |
| **Guarantee** | Detection remains probabilistic; hooks add a **checkpoint**, not proof of safety. |

**Same-user honest limits**

AgentShield assumes the assistant runs as **you**, on a machine you control. Hooks and the MCP guard can block cooperating tools from editing `~/.claude/settings.json`, tampering with signed control files under the fixed per-user data folder (for example `%APPDATA%\AgentShield` on Windows), or learning those paths from hook/MCP environment variables. They **do not** sandbox the OS user. A process you did not hook (another terminal, a script you run, Task Manager, Registry/API abuse on Windows, or manual edits in Explorer) can still pause protection, delete or forge control files if file permissions allow, remove hooks, or read `control_secret` if it guesses the standard location. Running only hooked tools and keeping other file/shell tools disabled **reduces** that bypass risk; it is not a guarantee against a motivated same-user attacker.

**Command-line tool (from source)**

```powershell
python agentshield.py --help
python agentshield.py scan path\to\file.txt
python agentshield.py scan-text "paste here"
python agentshield.py check-action --type run_command --target "git status" --session-id <id>
python -m agentshield_cli hook   # Claude Code hook entrypoint (JSON on stdin)
```

## Screenshots

Dashboard **Overview** (counts come from the local API; the UI does not decide safety):

![Overview](report/screenshots/01_overview.png)

Scanner result on a blocked injection sample:

![Blocked scan](report/screenshots/03_scanner_attack_result.png)

Threat report with rule and ML reasons (document text is shown from the current session only):

![Threat report](report/screenshots/04_threat_report.png)

## FAQ

**Does AgentShield guarantee that prompt injection is stopped?**  
No. Do not say or assume that. It **reduces risk**. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

**Are my documents uploaded?**  
No. Scanning runs on your machine. See [PRIVACY.md](PRIVACY.md).

**Which files can it read?**  
`.txt`, `.text`, `.pdf`, `.docx`, `.html`, `.htm`, plus pasted text. Default maximum file size is 25 MB.

**Why did a harmless sentence get flagged?**  
Hybrids trade misses for false alarms. Educational text that talks about injections or “ignore previous instructions” often **flags**. Review flags; do not auto-allow them.

**Why did an attack get through?**  
Paraphrased instruction overrides and role-play lines are a known gap. Three such lines were **allowed** on the internal held-out set.

**macOS or Linux?**  
There is no packaged installer yet. Developers can run the Python API and dashboard from source (below). MCP still requires you to lock down other host tools.

**SmartScreen every time?**  
Expected until the installer is signed. Verify the SHA-256, then **More info → Run anyway**.

**Where do I report a security issue?**  
[SECURITY.md](SECURITY.md)—not a public GitHub issue.

## Privacy, security, and changelog

- [PRIVACY.md](PRIVACY.md) — what is scanned locally, logged, and never stored
- [SECURITY.md](SECURITY.md) — how to report vulnerabilities
- [CHANGELOG.md](CHANGELOG.md)
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md) — honest positioning and evaluation gaps
- [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md) — dataset and model licences
- [CONTRIBUTING.md](CONTRIBUTING.md)

---

## Build from source (developers)

Prerequisites: **Python 3.10+**, **Node.js 18+**.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
.\scripts\dev.ps1
```

Leave the dashboard API base URL empty. The Vite proxy attaches the API key from the environment.

Desktop from `desktop/`: `npm install` then `npm run dev`. Packaging the Windows installer: [desktop/README.md](desktop/README.md).

Tests: `pytest` from the repo root; `npm test` in `frontend/` and `desktop/`.

### MCP guard from source

```powershell
$env:AGENTSHIELD_APPROVED_DIRS = "<PATH_TO_APPROVED_FOLDER>"
$env:AGENTSHIELD_MCP_AUDIT_LOG = "<PATH_TO_AUDIT_LOG_FILE>"
# Optional: $env:AGENTSHIELD_MCP_URL_FETCH_ENABLED = "1"  # secure_fetch_url (see Settings in the desktop app)
python -m mcp_server
```

MCP tools:

| Tool | Purpose |
|------|---------|
| `secure_read_document` | Read approved files after scanning |
| `scan_content` | Scan pasted tool output, email, or web excerpts (`source_type`, `source_label`, `safe_to_use`) |
| `scan_text` | Scan pasted text (legacy alias) |
| `secure_fetch_url` | Fetch and scan a public http(s) page when URL fetch is enabled |
| `list_approved_documents` | List names under approved folders |

Cursor example (`%USERPROFILE%\.cursor\mcp.json`):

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

## Repository layout

| Path | Purpose |
|------|---------|
| `security_engine/` | Detection only (rules, ML, hybrid). No Flask or React. |
| `backend/` | Local Flask API |
| `agent/` | Protected reader and demo agent |
| `frontend/` | React dashboard |
| `desktop/` | Electron shell |
| `mcp_server/` | Stdio MCP guard |
| `agentshield_cli/` | CLI + Claude Code hook handler |
| `research/` | Benchmarks (not the live API) |
| `site/` | Static landing page |
| `tests/` | Automated tests |
