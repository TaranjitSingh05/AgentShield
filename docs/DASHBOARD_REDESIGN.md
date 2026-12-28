# Dashboard redesign (0.1)

Goal: a non-technical person can answer **Am I protected?**, **What was blocked?**, **Why?**, and **What should I do now?** without copying anything into a chatbot. Detection, APIs, security checks, and Electron security settings are unchanged.

## Navigation (~5 primary items)

| Nav label | Route | Role |
| --- | --- | --- |
| Home | `#/` | Status, actions, recent activity, check a file |
| Check a file | `#/scan` | Drop a file or paste text; result card on this page |
| Activity | `#/history` | Filterable history (All / Blocked / Needs review / Allowed) |
| Watched folders | `#/watched` | Folders AgentShield watches, plus files that need a look |
| Quarantine | `#/quarantine` | Held files with Restore (AgentShield still never deletes) |

Desktop-only, still available but not competing with the five:

- **Connect AI tools** `#/connect`
- **Setup** `#/setup` (first-run wizard; also linked from Advanced)

**Advanced** (`#/advanced`, `#/research`, `#/settings`) holds expert surfaces. **Help** is a side panel, not a sixth primary item.

Existing hashes keep working. Threat reports stay at `#/report/:id` and use the same result card as Check a file.

## Home layout

1. **Status card** — one of Protected / Needs attention / Not running, with a one-sentence reason and one primary action (for example Open quarantine, Connect AI tools, or Try again).
2. **Needs action** — at most a few rows (held files, files to review, tools not connected). Hidden when empty.
3. **Recent activity** — plain-language lines such as “Blocked: invoice.pdf had hidden instructions telling the AI to ignore its rules.”
4. **Check a file or text** — drag-and-drop plus paste, same scan APIs as today.

## What moved to Advanced

- Research comparison (held-out and validation charts)
- Settings (API URL, API key for browser sessions, default strategy, server limits)
- Raw detector scores: risk score, malicious probability, chunk list, rule ids, strategy names, SVM/model labels — behind **Show details** on every result, and in Advanced for strategy/research
- “Run setup again” / reset first-run (desktop)

## Result card (Check a file, reports, Activity expand)

Always, in this order: what happened, why (one or two sentences), highlighted evidence (rule explanations; submitted text when this session still has it), recommendation with the “as far as AgentShield can tell” qualifier on allow. **Copy summary** and **Save report** (HTML download; copy is plain text) on every result.

## Voice and honesty

Never claim detection is guaranteed. Failed or unclear scans are treated as not safe to send to an assistant.
