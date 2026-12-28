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
a663660b24a616ebdeddd18a93089e5c2003606a49c5344d1db411b87f4986e2
```

Installer size: about **173 MB** (compressed NSIS, `compression: normal`). Unpacked install is about **645 MB** on disk.

The installer is **not code-signed**. If SmartScreen appears: **More info → Run anyway** after you have checked the hash.

**Detector in this build:** rules + calibrated TF-IDF SVM only. DistilBERT is a **research experiment** in the GitHub source; it is **not** bundled and does **not** run in production. Licensed under **Apache-2.0**; see `NOTICE` and `docs/THIRD_PARTY.md` in the install tree.

### In this release

- Desktop dashboard and local API (loopback only)
- Setup wizard for approved folders; API key created in `%APPDATA%\AgentShield`
- Rules + calibrated SVM hybrid (allow / flag / block); no DistilBERT / PyTorch in the installer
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
