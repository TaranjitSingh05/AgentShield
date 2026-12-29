# Installing AgentShield on Windows

AgentShield is a **desktop app** that scans documents on your computer for prompt-injection and related risks **before** AI assistants read them. Detection is helpful but **not guaranteed**; see [LIMITATIONS.md](LIMITATIONS.md).

## What you need

- **Windows 10 or 11** (64-bit)
- About **700 MB** free disk space for a typical full install (embedded Python, scikit-learn SVM, and the dashboard; the 0.1.0 setup download is about **173 MB**)
- An internet connection is **not** required for daily use after installation

## Install from the setup program

1. Download **`AgentShield-0.1.0-setup.exe`** (or the version that matches your download).
2. Optional but recommended: compare the file to the published **SHA-256** checksum in `AgentShield-0.1.0-setup.exe.sha256`.
3. Double-click the setup file and follow the prompts.
4. You can change the install folder when the installer asks (default is under your user profile).
5. Launch **AgentShield** from the Start menu shortcut when setup finishes.

On first launch, the app runs a short **setup wizard**: choose which folders AI tools may read through AgentShield. You do **not** need to create an API key or edit config files; the app creates one automatically in your private app data folder.

**Action guard (`check_action`)** — optional MCP tool that pauses risky steps (email, uploads, shell commands, and similar) when the session has seen flagged, blocked, or untrusted content. Configure it under **Advanced → Settings**. It only applies when your AI client calls the tool; turn off or restrict the assistant’s built-in shell, browser, and file tools if you rely on this protection.

The installer ships the **rules + TF-IDF SVM** detector. **DistilBERT** appears only in local research tooling in the source repository; it is **not** included in the released app and is **not** used for scans.

## Windows SmartScreen (“Windows protected your PC”)

This build is **not code-signed**. Windows SmartScreen may show a blue warning for publishers that are “unknown.” That is expected for unsigned open-source installers.

To proceed:

1. On the SmartScreen dialog, click **More info** (not “Run” on the first screen).
2. Click **Run anyway**.

Signing the installer with a commercial certificate removes this extra step; that is a release-time choice, not something you configure on your PC.

If your organization blocks unsigned installers entirely, ask IT to allow the file after they verify the SHA-256 checksum, or run AgentShield from source using the developer instructions in the main [README](../README.md).

## Uninstall

1. Open **Settings → Apps → Installed apps** (or **Apps & features** on older Windows).
2. Find **AgentShield** and choose **Uninstall**.

Uninstalling removes the program files under the folder you chose during setup. It does **not** delete your personal data under `%APPDATA%\AgentShield` (scan history, settings, API key). Delete that folder yourself if you want a full wipe.

## Where settings and logs are stored

All paths below use your Windows user account. Replace `%USERNAME%` if you browse manually.

| What | Location |
|------|----------|
| **Settings** (approved folders, setup flag) | `%APPDATA%\AgentShield\config.json` |
| **API key** (auto-generated; do not share) | `%APPDATA%\AgentShield\credentials.json` |
| **Scan database** | `%APPDATA%\AgentShield\instance\` |
| **Optional overrides** | `%APPDATA%\AgentShield\.env` (advanced; not required) |
| **API log** | `%APPDATA%\AgentShield\logs\backend.log` |
| **MCP guard log** | `%APPDATA%\AgentShield\logs\mcp.log` |
| **MCP audit log** | `%APPDATA%\AgentShield\logs\mcp_audit.log` |

The install directory (for example `C:\Users\%USERNAME%\AppData\Local\Programs\AgentShield`) holds the application binaries only. It does not contain your API key.

## Optional: connect Cursor or Claude Desktop

After setup, open **Connect your AI tools** in the dashboard for one-click configuration. Those steps use absolute paths to the Python runtime shipped with AgentShield.

## Run the setup wizard again

The wizard runs only while `setupComplete` in `config.json` is `false`. If you already finished setup once, the app opens the Overview instead.

- In the app: **Settings → Run setup again** (your approved folders are kept).
- From a shortcut or terminal: add `--reset-setup` once (alias `--reset-first-run`), or set `AGENTSHIELD_RESET_SETUP=1` for a single launch.

## Troubleshooting

- **Setup wizard does not appear** — Check `%APPDATA%\AgentShield\config.json`; if `"setupComplete": true`, use **Run setup again** above or delete `config.json` to start fresh (you will need to pick approved folders again).
- **“API could not start”** — Another program may be using the same port, or antivirus may be blocking the embedded Python process. Restart AgentShield and check `%APPDATA%\AgentShield\logs\`.
- **Scans always fail** — Confirm the document is in an **approved folder** you chose in setup.
- **SmartScreen every time** — Expected until the installer is signed; use **More info → Run anyway** or verify the SHA-256 before running.

For development, tests, and building the installer yourself, see [desktop/README.md](../desktop/README.md).