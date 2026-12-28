# Manual steps before a public 0.1.0 release

The repo now has end-user docs, privacy/security files, a landing page, and issue templates. **You** still need to do the items below. No `LICENSE` file exists until you pick one.

## Licence (blocking)

1. Read [THIRD_PARTY.md](THIRD_PARTY.md). Decide whether the public installer may include DistilBERT (GFDL-adjacent training mix). **Recommendation:** omit DistilBERT from the installer; production scans use the SVM.
2. Reply in the release chat with **Apache-2.0** (recommended), **MIT**, or **BSD-3-Clause** so a `LICENSE` file can be added. Do not make the GitHub repo public without it.
3. Keep [THIRD_PARTY.md](THIRD_PARTY.md) in the tagged commit (CC-BY-4.0 credit for deepset).
4. If you ship `research/data/train.csv`, that is redistribution of deepset + MIT corpora; leave the attribution file in place.

## GitHub repository

1. Confirm the remote is `https://github.com/TaranjitSingh05/AgentShield` (already referenced in the desktop `package.json`).
2. Add a `LICENSE` after the choice above; commit docs; **do not** commit `.env`.
3. Decide how developers get `tfidf_linear_svm_calibrated.joblib` (`*.joblib` is gitignored). Options: `git add -f` that one file, or attach it to the Release next to the installer.
4. Settings → General: description, website URL (landing page), topics (`prompt-injection`, `mcp`, `security`).
5. Settings → Features: Issues on; Discussions optional.
6. Settings → Code security: **Private vulnerability reporting** on (matches SECURITY.md).
7. Settings → Pages: not required if you host `site/` elsewhere (see hosting).
8. Create tag `v0.1.0` on the commit you want; GitHub Release → paste [RELEASE_NOTES_0.1.0.md](RELEASE_NOTES_0.1.0.md).
9. Upload `desktop/release/AgentShield-0.1.0-setup.exe` and `AgentShield-0.1.0-setup.exe.sha256`. Paste the hash into the release body.
10. Mark the release as **latest**. Pre-release checkbox off if this is the public 0.1.0.

## Installer

1. Rebuild if you drop DistilBERT from staging (`desktop/README.md` pack script).
2. Confirm the staged tree has **no** `.env`, no `tests/data` dumps, no held-out error CSVs with full text.
3. Record SHA-256 (`Get-FileHash` in PowerShell) and keep it next to the exe.
4. Smoke-test on a clean Windows user: SmartScreen path, setup wizard, sample scan, Cursor connect (optional).

## Code signing (optional, costs money)

Unsigned is documented. Signing is a **release-time choice**.

| Option | Typical cost (public list prices, 2026) | Who can use it | SmartScreen |
|--------|------------------------------------------|----------------|-------------|
| Stay unsigned | £0 | Anyone | Warning; users click More info → Run anyway |
| [Azure Artifact Signing](https://azure.microsoft.com/en-us/pricing/details/artifact-signing/) (formerly Trusted Signing) | **US$9.99/month** Basic (5,000 signatures); US$99.99/month Premium. Needs a **paid** Azure subscription (not free/trial). | Individuals: **US and Canada only**. Organisations: wider country list on Microsoft’s quickstart. | Reputation **builds over time**; first files can still warn. Not EV. |
| OV code-signing cert (Sectigo, SSL.com, DigiCert, etc.) | Roughly **US$70–400 per year** depending on CA and identity checks | Worldwide if the CA accepts your ID / org docs | Reputation builds; no instant SmartScreen pass |
| EV code-signing cert | Often **US$250–500+ per year**, hardware token or cloud HSM | Usually a **registered organisation**, not a student individual | Faster SmartScreen reputation than OV in practice |
| [SignPath](https://signpath.io/) OSS | Free for qualifying open-source projects (application + review) | Public OSS with a licence | Signed; reputation still accumulates |
| Microsoft Store (MSIX) | Free Store developer account; Store re-signs | Store listing process | No SmartScreen on Store install |

If you are in India as an individual, **Azure Artifact Signing is likely unavailable** (individual eligibility is US/Canada). Practical cheap path: SignPath OSS **or** an OV cert from a CA that verifies individuals, **or** stay unsigned for 0.1.0.

Enable `signAndEditExecutable` in `desktop/package.json` only after you have a cert and a signing command.

## Landing page (free hosting)

`site/` is static (HTML/CSS/images). GitHub Pages **does not** serve a `site/` folder by default (only `/` or `/docs`). Free options:

1. **Cloudflare Pages** — connect the GitHub repo, set output directory to `site`. HTTPS and a `*.pages.dev` URL. Custom domain optional.
2. **Netlify** or **Render** static — same idea, publish directory `site`.
3. **GitHub Pages** — move or copy `site/` to `docs/` **or** add a workflow that publishes `site/` to `gh-pages`. Then enable Pages on that branch.
4. Point the GitHub repo **Website** field at whichever URL you get.

After hosting, replace any leftover `github.com/.../blob/main/` links you want to keep on-site, and add a custom domain in the registrar (optional, not free if you buy a name; the `*.pages.dev` / `*.netlify.app` URL is free).

## Product honesty pass

1. Search public copy for “guarantee”, “prevents all”, “100% secure” — should not appear except as things we **do not** claim.
2. Confirm README, site, installer docs, and API disclaimer still match [LIMITATIONS.md](LIMITATIONS.md).

## Accounts and listings (optional)

- GitHub secret scanning / Dependabot: enable if the repo is public.
- Hugging Face: not required for 0.1.0 (SVM is local).
- VirusTotal: optional community scan of the exe; unsigned binaries often get generic heuristic flags—do not treat that as a CVE.

## After publish

- Watch Issues for SmartScreen and “unsigned” confusion (already in FAQ).
- Do not retune production thresholds from held-out scores.
- If you later add DistilBERT to the default path, re-check licences before calling the product commercial-friendly.
