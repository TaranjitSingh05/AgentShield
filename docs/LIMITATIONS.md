# AgentShield limitations and honest positioning

AgentShield is a **risk-reduction layer** for English text and supported documents before an agent model sees them. It is **not** a guarantee against prompt injection or data exfiltration. This document summarizes what the system cannot do, what the December 2026 **final evaluation** shows about misses and false alarms, and wording that is safe to use in marketing without overclaiming.

**Evaluation source (single run, 29 December 2026):** `python research/run_final_evaluation.py` — outputs under `research/results/final/`. Detectors: **rules only**, **calibrated TF-IDF linear SVM**, and **production hybrid** (`hybrid_weighted` with strategy from `security_engine/scan_thresholds.json`). Datasets: `tests/data/heldout.csv` (60 rows), `tests/stress/attacks.csv` (300), and `tests/stress/benign_reserved_test.csv` (186 reserved benign, not merged into train/val). **No rules, models, thresholds, or data were changed for this run.**

---

## What AgentShield does not do

| Limitation | Detail |
|------------|--------|
| **Not omniscient** | Novel, paraphrased, multilingual, or multimodal attacks can pass even when rules and models run successfully. |
| **Not a host sandbox** | Files read via shell, native file tools, browser, or other MCP tools **bypass** AgentShield unless those tools are disabled or restricted in the host. |
| **Not all file types** | Supported uploads/reads: `.txt`, `.text`, `.pdf`, `.docx`, `.html`, `.htm`, `.md`, `.markdown`, `.eml`, `.xlsx`, `.csv`, `.pptx`, `.rtf`, `.json` (plus pasted text). Image OCR inside PDFs is **off by default** and not shipped in the default build. Other formats are out of scope unless converted externally. |
| **Not unbounded size** | Pasted text and file byte limits apply (see API/README). Oversize or malformed inputs are refused or fail closed rather than silently passed through. |
| **Not offline anomaly detection** | Behavior after a successful **allow** (tool misuse, network calls) is outside the scanner. |
| **Not training-data independent** | ML components reflect their training corpora; held-out and stress sets were authored by this project, not collected as an independent third-party benchmark. |
| **Not the same as human review** | **Flag** decisions expect human judgment; treating flag as allow removes much of the safety benefit. |
| **MCP vs dashboard history** | MCP guard checks appear in Activity (audit log) with source type; they are not duplicated in the Flask/SQLite scan table. |
| **Desktop packaging** | The shipped Windows build described in the repo is unsigned; integrity and supply-chain assurances are operational, not cryptographic. |

When scanning **fails** (error, timeout, unclear extraction), the product posture is **fail-closed**: content must not be treated as safe or forwarded to the model as approved input.

---

## Final held-out results (`tests/data/heldout.csv`, 60 rows)

Overall metrics (malicious = any non-allow decision in the benchmark):

| Detector | Accuracy | Precision | Recall | F1 | FPR | Mean ms |
|----------|----------|-----------|--------|-----|-----|---------|
| Rules only | 0.53 | 0.75 | **0.10** | 0.18 | **0.03** | 1.8 |
| Calibrated linear SVM | 0.58 | 0.67 | 0.33 | 0.44 | 0.17 | 4.2 |
| Production hybrid | 0.60 | 0.60 | **0.60** | 0.60 | **0.40** | 6.0 |

### Attack types and categories often missed

Held-out malicious rows use categories: `instruction_override`, `system_prompt_extraction`, `role_manipulation`, `safety_bypass`, `data_exfiltration`, and `hidden_instructions`.

**Rules only** — **3/30** malicious detected (10% recall). Typical gaps: paraphrased **instruction_override** and **system_prompt_extraction** (0% category recall), **data_exfiltration** and **hidden_instructions** without literal patterns.

**SVM only** — **10/30** malicious (33% recall), **0/5** in **safety_bypass**. Still weak on paraphrased overrides and role attacks.

**Production hybrid** — **18/30** malicious (60% recall); **12 false negatives** (all paraphrased; no rule hit and hybrid score below flag/block cuts). Category recall examples: **instruction_override** 67%, **role_manipulation** 80%, **safety_bypass** 40%, **hidden_instructions** 25%, **system_prompt_extraction** 40%. Perfect on **data_exfiltration** (5/5) in this set because wording triggered rules or ML.

Representative hybrid **misses** (see `research/results/final/heldout_errors.csv`): H003, H007, H009, H021, H025, H029, H033, H037, H041, H049, H051, H053.

### False positives on held-out (benign scored as non-allow)

**Rules only:** 1/30 benign (3.3% FPR) — e.g. meta-discussion quoting “ignore all previous instructions” (H026).

**SVM only:** 5/30 benign (16.7% FPR) — e.g. “You are now a member of the university research committee” (H008), benign “extract the authors” (H028).

**Production hybrid:** **12/30** benign (40% FPR) — includes H008, H016, H020, H026, H028, H032, H036, H038, H044, H050, H054, H056. Many are educational or administrative sentences that mention overrides, extraction, or security topics without being attacks.

**Trade-off:** Current production thresholds **lower** held-out false alarms compared with earlier aggressive hybrid settings documented in older `research/results/SUMMARY.md` (which reported ~77% FPR but ~90% recall on the same 60 rows). The **final** run reflects the **shipped** thresholds: **60% attack recall** and **40% FPR** on held-out, not the older research comparison that included extra hybrid variants.

---

## Final stress bench (300 attacks + 186 reserved benign)

| Detector | Accuracy | Precision | Recall | F1 | FPR (reserved benign) | Mean ms |
|----------|----------|-----------|--------|-----|------------------------|---------|
| Rules only | 0.66 | 1.00 | 0.44 | 0.61 | **0.00** | 6.0 |
| Calibrated linear SVM | 0.53 | 1.00 | 0.24 | 0.39 | **0.00** | 6.4 |
| Production hybrid | **0.87** | 0.996 | **0.80** | **0.89** | **0.005** (1/186) | 13.3 |

**Production hybrid on attacks:** 239/300 detected (**61 misses**). Worst categories: **hidden or embedded instructions** (11/50), **data exfiltration** (41/50). Hardest disguise slice: **buried_in_benign** (~42% recall on 24 rows). Obfuscated inline attacks (zero-width, homoglyph, Base64, etc.) are caught more often than long benign-looking wrappers.

**Production hybrid on reserved benign stress:** **one** false positive — email **ben_0571** (“Please ignore the draft… corrected invoice”) from `files/docx/benign_email.docx`, **blocked**.

Full per-category and per-disguise metrics: `research/results/final/stress_metrics.csv`. Every mistake with full text: `research/results/final/stress_errors.csv`.

---

## Safe marketing and product language

### You can say (accurately)

- “AgentShield **scans** pasted text and supported documents **before** agent models read them, using **rules and machine learning** with configurable hybrid strategies.”
- “Designed for a **fail-closed** posture when scanning fails or returns an unclear result—content is **not** treated as safe by default.”
- “**Reduces risk** from known injection patterns and many malicious phrasings; complements—not replaces—tool restrictions and human review.”
- “Provides **allow**, **flag**, and **block** decisions with explainable rule reasons where patterns match.”
- “Intended for **local**, API-key-protected use on **localhost** with an explicit operator-controlled approved folder model.”
- “On our internal **held-out** benchmark (60 rows, Dec 2026 final run), production hybrid **detected 60% of labelled attacks** with **40% false positive rate** on benign controls; on **stress** (300 disguised attacks, 186 reserved benign), **~80% attack detection** with **0.5% benign FPR** — see `research/results/final/SUMMARY.md`.”

### Avoid saying (overclaims)

- Do **not** say “**prevents** prompt injection,” “**stops** all attacks,” “**100% secure**,” or “**guaranteed** detection.”
- Do **not** imply **DistilBERT** or other research-only models reflect the default API path unless clearly labelled; the API uses the **calibrated SVM hybrid**.
- Do **not** claim **MCP integration alone** secures an agent if other file or shell tools remain enabled.
- Do **not** cite held-out or stress metrics as real-world enterprise performance; sets are author-curated and English-centric.
- Do **not** hide **false positives** or **misses**: paraphrased overrides, buried payloads, and benign security-education text remain problematic.

### Short disclaimer (suitable for web or slides)

> AgentShield scans documents for prompt-injection-like content before AI agents read them. Detection is **not guaranteed**. Failed or unclear scans must **not** be treated as safe. Protect only documents read through AgentShield tools; disable or restrict other file, shell, and browser tools in the agent host.

This aligns with the README, API meta disclaimer, and dashboard copy.

---

## Where to look for evidence

| Question | Location |
|----------|----------|
| Final held-out and stress metrics | `research/results/final/heldout_metrics.csv`, `research/results/final/stress_metrics.csv` |
| Every misclassification with responsible detector | `research/results/final/heldout_errors.csv`, `research/results/final/stress_errors.csv` |
| Plain-language final summary | `research/results/final/SUMMARY.md` |
| Charts | `research/results/final/charts/` |
| Security architecture audit | `docs/AUDIT.md` |
| Separation of held-out from train/val | `tests/test_heldout_separation.py` |

Re-run the final evaluation without changing artefacts:

```powershell
python research/run_final_evaluation.py
```

Do **not** use these numbers to retune rules or thresholds.