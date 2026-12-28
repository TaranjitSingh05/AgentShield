# Security policy

AgentShield is a local risk-reduction layer, not a guarantee against prompt injection or compromise of the host. Please still report product bugs that weaken fail-closed behaviour, leak document contents, or bypass approved-folder checks.

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x | Yes |

## How to report a vulnerability

**Do not** open a public GitHub issue for security reports.

1. Use [GitHub private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing/privately-reporting-a-vulnerability) on this repository (**Security → Report a vulnerability**), once that is enabled on the repo.
2. If advisories are not enabled yet, email the maintainer listed on the GitHub profile for [TaranjitSingh05](https://github.com/TaranjitSingh05) and put `AgentShield security` in the subject.

Include:

- AgentShield version (installer name or `0.1.0`)
- OS version
- What you did, what you expected, what happened
- Whether document **text** or the local API key was exposed
- A minimal proof of concept if you have one (no live malware, no other people’s files)

Please allow **7 days** for an initial reply and **90 days** before public disclosure unless we agree otherwise.

## What is in scope

- Fail-open behaviour (content treated as safe after a scan error, timeout, or unclear result)
- Path traversal, symlink/junction follow, or reads outside approved folders via AgentShield tools
- Persistence or logging of full document bodies where the product claims metadata-only storage
- Local API authentication bypass on `127.0.0.1`
- MCP tool responses that return blocked or failed document text to the model

## What is out of scope

- Prompt-injection samples that the detector **misses** (known limitation; see [docs/LIMITATIONS.md](docs/LIMITATIONS.md)). Send those as ordinary issues labelled `detection-gap` unless they also bypass a **control** (for example the MCP guard returning blocked text).
- Attacks that use the host’s **other** file, shell, or browser tools while those tools remain enabled
- Unsigned-installer SmartScreen warnings
- Issues in third-party models or datasets we did not modify

## Safe harbour

Good-faith research against your own copy of AgentShield is welcome. Do not access other people’s machines, documents, or accounts.
