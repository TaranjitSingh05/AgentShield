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

The sidebar groups these items, shows the checkpoint logo, and keeps the current protection status at the bottom so it stays visible on every page.

## Home layout

Home stays at about six cards, with one hero and a few supporting surfaces:

1. **Protection hero** — a gate-and-ring visual that pulses gently when protected and changes colour and motion when attention is needed or the service is stopped. Beside it: the status title, one key number (documents checked, or files that need a person), one plain sentence, and one primary action.
2. **Checks over time** — a small bar/sparkline of how many documents were checked on each of the last seven days.
3. **Outcomes** — a donut of Allowed, Needs review, and Blocked, with counts and words, never colour alone.
4. **Most common threat types** — a short list with icons, labelled in everyday language (for example “Told the AI to ignore its rules”).
5. **Recent activity** — a timeline with icons, state badges that include the words Allowed / Needs review / Blocked, and plain-language lines.
6. **Check a file or text** — drag-and-drop plus paste, same scan APIs as today.

Needs-action rows (held files, files to review, tools not connected) sit inside the hero when they exist, and stay hidden when empty.

## Visual system

The dashboard keeps the landing-page identity from `site/DESIGN.md`: warm ink-and-paper surfaces, one copper accent, Fraunces / Source Sans 3 / IBM Plex Mono, and circle / diamond / square state marks. Light and dark still follow `prefers-color-scheme`.

- **Depth:** layered cards with a faint top highlight, soft shadow, and a 1px border. The sidebar is a frosted panel. The page background repeats the landing grid, paper noise, and copper glow.
- **Icons:** one stroke icon set for navigation, cards, empty states, and timeline rows.
- **Motion:** slow gate pulse, animated counters, hover lift on cards, short page fade, scan-line while a file is checked, and expand animation on Activity rows. `prefers-reduced-motion: reduce` turns these off.
- **Empty states:** a small illustration, a title, a sentence, and a next action. No blank panels.
- **Results:** a decision illustration, annotated evidence (category in plain words plus the triggering wording), and the session text with highlights when it is still available.

Charts are drawn from existing `/stats` and `/results` data. They do not add endpoints or change scan behaviour.

## What moved to Advanced

- Research comparison (held-out and validation charts)
- Settings (API URL, API key for browser sessions, default strategy, server limits)
- Raw detector scores: risk score, malicious probability, chunk list, rule ids, strategy names, SVM/model labels — behind **Show details** on every result, and in Advanced for strategy/research
- “Run setup again” / reset first-run (desktop)

## Result card (Check a file, reports, Activity expand)

Always, in this order: what happened, why (one or two sentences), highlighted evidence (rule explanations; submitted text when this session still has it), recommendation with the “as far as AgentShield can tell” qualifier on allow. **Copy summary** and **Save report** (HTML download; copy is plain text) on every result.

## Voice and honesty

Never claim detection is guaranteed. Failed or unclear scans are treated as not safe to send to an assistant. Charts describe what AgentShield recorded; they are not a proof that every attack was caught.
