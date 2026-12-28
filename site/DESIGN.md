# AgentShield landing page — design brief

## Concept

A **calm checkpoint**, not a fortress. Documents travel toward an AI assistant and pass a gate that can **allow**, **flag**, or **block**. The gate is a vertical line with a slow scan; decisions are tickets, not alarms.

This motif repeats: a slim scan line in the header, three-state marks (circle / diamond / square), and the hero animation. No neon “hacker” green, no padlock-and-shield clip art, no purple SaaS gradients.

## Palette

One dark, slightly warm base (ink on aged paper in a dim room) and a **single copper accent**. State colours are distinct in hue **and** in shape/label.

| Token | Dark | Light | Role |
| --- | --- | --- | --- |
| `--bg` | `#14120f` | `#f4efe6` | Page |
| `--bg-raise` | `#1e1b16` | `#fffaf2` | Cards |
| `--bg-sunken` | `#0e0d0b` | `#e8e1d4` | Device frames, wells |
| `--ink` | `#f3ece1` | `#1c1814` | Body text |
| `--muted` | `#c9bba8` | `#5a5248` | Secondary text (AA on `--bg`) |
| `--line` | `#3d372e` | `#d4cbba` | Borders |
| `--accent` | `#d4783a` | `#b34a1c` | Primary actions, scan line |
| `--accent-ink` | `#1a120c` | `#fffaf2` | Text on filled copper |
| `--allow` | `#6ebfa8` | `#1f6b58` | Allow (circle) |
| `--flag` | `#e0b04a` | `#8a6408` | Flag (diamond) |
| `--block` | `#e07a6a` | `#a33a30` | Block (square) |
| `--focus` | `#f0c48a` | `#b34a1c` | Focus ring |

Links on dark use `--accent-link` `#e8a060` so copper text meets AA. State **badges** use a filled chip plus a shape and the word Allow / Flag / Block so colour is never the only cue.

Light and dark follow `prefers-color-scheme`. No extra JS theme toggle.

## Typography

| Role | Face | Why |
| --- | --- | --- |
| Display | **Fraunces** (optical size, slightly soft serifs) | Editorial, archival — a checkpoint for *documents*, not a SOC dashboard. Soft terminals keep headlines human. |
| Body | **Source Sans 3** | Neutral, high x-height, readable at 16–18px on long FAQ/privacy copy. |
| Technical | **IBM Plex Mono** | File types, `127.0.0.1`, SHA-256, MCP. Distinct from Fraunces so snippets read as evidence, not decoration. |

Scale: display ~2.6–4.2rem / 1.1; h2 ~1.6–2.2rem; body 1.0625rem / 1.6; measure ~38–42ch for paragraphs. Spacing on an 8px grid. Corner radius 10px (cards) / 999px (pills).

## Motion

Hero: three papers approach the gate; a scan line; one passes (allow), one waits (flag), one is refused (block), each with a short reason. Loop ~14s, ease-in-out, no bounce. `prefers-reduced-motion: reduce` shows the three outcomes statically.

## Voice

Benefit first, then the caveat. Say **reduces risk**. Never guarantee detection. Limitations stay a first-class section, not a footer footnote.
