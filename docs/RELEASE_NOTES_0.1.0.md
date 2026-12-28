# Draft GitHub release notes — v0.1.0

Paste into the GitHub Release description when you tag `v0.1.0`. Replace the checksum with the real hash from `AgentShield-0.1.0-setup.exe.sha256`.

---

## AgentShield 0.1.0

**AgentShield** scans pasted text and supported documents (**txt**, **pdf**, **docx**) **on your PC** before AI tools read them. It **reduces risk** from known prompt-injection patterns. Detection is **not guaranteed**. Failed or unclear scans must **not** be treated as safe.

Protect only documents read through AgentShield tools. **Disable or restrict** other file, shell, and browser tools in Cursor or Claude Desktop, or the model can bypass the guard.

### Download (Windows 10/11, 64-bit)

- `AgentShield-0.1.0-setup.exe`
- `AgentShield-0.1.0-setup.exe.sha256`

SHA-256:

```
<PASTE HASH FROM THE .sha256 FILE>
```

The installer is **not code-signed**. If SmartScreen appears: **More info → Run anyway** after you have checked the hash. About **2 GB** disk for a full install.

### In this release

- Desktop dashboard and local API (loopback only)
- Setup wizard for approved folders; API key created in `%APPDATA%\AgentShield`
- Rules + calibrated SVM hybrid (allow / flag / block)
- One-click MCP setup for **Cursor** and **Claude Desktop**
- Folder watch and local quarantine
- No document-body upload; scan DB stores findings, not source text

### Not in this release

- macOS / Linux packages
- Code signing / SmartScreen reputation
- A guarantee of detection, including paraphrased and multilingual attacks

### Docs

- [Install](https://github.com/TaranjitSingh05/AgentShield/blob/main/docs/INSTALL.md)
- [Limitations](https://github.com/TaranjitSingh05/AgentShield/blob/main/docs/LIMITATIONS.md)
- [Privacy](https://github.com/TaranjitSingh05/AgentShield/blob/main/PRIVACY.md)
- [Security reports](https://github.com/TaranjitSingh05/AgentShield/blob/main/SECURITY.md)

### Verify the installer (PowerShell)

```powershell
Get-FileHash .\AgentShield-0.1.0-setup.exe -Algorithm SHA256
```
