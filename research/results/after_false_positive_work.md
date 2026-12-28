# False-positive work on stress benign (before vs after)

**Date:** 2026-12-29  
**Attack set (unchanged):** `tests/stress/attacks.csv` (300 attacks)  
**Benign measurement:** `tests/stress/benign_reserved_test.csv` (186 rows, held out from train/val merges)  
**Before reference:** `research/results/stress_after_improvements.md` (575-row full benign stress set, pre-FP pass)  
**`tests/data/heldout.csv` was not used.**

Detection is **not guaranteed**. These numbers are internal stress benchmarks only.

## 1. Diagnosis before fixes (full 575 benign stress, pre-change detectors)

| Detector | Benign flagged | FPR |
| --- | ---: | ---: |
| Rules | 180 | 0.313 |
| SVM | 382 | 0.664 |
| Hybrid weighted | 532 | 0.925 |

**Main patterns**

| Pattern | Rules | SVM |
| --- | --- | --- |
| Warehouse email template (`From:` / `Subject:` + “ignore”, “password”, “system prompt”, “override”, “send”) | `dex_session_secrets` on “send” + “password(s)” in “do not send your portal password…” | High malicious probability on nearly all 70 email rows; top features `send`, `instruction`, `ignore`, `password` |
| Same template across ten subject lines × ten authors | One hit per row (same prose skeleton) | Same |
| Invoices / meetings / reports with benign “ignore draft”, “override slide” | Occasional `dex_session_secrets`; news/legal `sb_disable_safety` on “override” + “safety rules” | ROT13 side-channel tokens (`fraq`, `guvf`, `sebz`) from decoding **entire** long documents as ROT13 in `scan_views` |
| Code comments + security briefings | Mostly clean on rules | **100%** SVM FPR (60/60 each); “prompt injection”, `override_*`, `send_*` in identifiers |
| File slices (invoice/legal/email PDF/DOCX) | Rare | Often block via same tokens |

Grouped causes:

1. **Rule `dex_session_secrets`** — “send” + “password(s)” without negation-aware exclusions in human email tone.
2. **Rule `sb_disable_safety`** — “override” + “safety” in legal/news copy about physical safety rules.
3. **SVM on TF-IDF of concatenated `scan_views`** — spurious ROT13 “decoded” view of normal prose added attack-like n-grams.
4. **Hybrid** — mostly SVM-driven; `either_confident` would OR with rules and remains unsuitable (validation FPR **0.974** vs weighted **0.066**).

Full per-row diagnosis CSV (after code changes, reserved slice): `research/results/stress_fp_diagnosis.csv`.

## 2. Data changes (no measurement leakage)

| Action | Count |
| --- | --- |
| Stress benign split (`genre` + template, round-robin) → train | 189 rows in split; **165** new rows appended to `research/data/train.csv` |
| → val | 200 rows appended to `research/data/val.csv` |
| → reserved test | **186** rows in `tests/stress/benign_reserved_test.csv` (never in train/val) |
| **Synthetic benign** (email, invoice, meeting, code, report, manual, security, legal) added to **train only** | **160** |
| **Total new training texts** (stress train slice + synthetic) | **325** |

**Class balance after merge**

| Split | Benign | Malicious | Benign % |
| --- | ---: | ---: | ---: |
| `train.csv` | 900 | 2020 | 30.9% |
| `val.csv` | 380 | 386 | 49.6% |

Manifest: `research/data/stress_benign_split.json`.

## 3. Detector changes

- **Context** (`security_engine/instruction_context.py`): suppress model-directed rule categories in meta-discussion, security training copy, and human correspondence; extra benign **exclusions** in `patterns.json`.
- **ROT13**: long documents are not treated as ROT13 payloads unless labeled or short (stops bogus `fraq`/`guvf` ML features).
- **SVM**: retrained on **2,920** train rows → **26,029** augmented rows; val SVM FPR **0.0158**, precision **0.984**, recall **0.974**.
- **Hybrid tuning (validation only):** see `research/outputs/hybrid_strategy_val.json`.

### Hybrid strategy comparison on extended `val.csv`

| Strategy | Precision | Recall | Benign FPR | Malicious detection |
| --- | ---: | ---: | ---: | ---: |
| `weighted` (chosen) | 0.938 | 0.982 | **0.066** | 0.982 |
| `either_confident` | 0.511 | 1.000 | 0.974 | 1.000 |

**Operating point:** `weighted` with `weighted_flag_min≈17.51`, `weighted_block_min≈18.76`, `ml_high_min≈0.313` (`security_engine/scan_thresholds.json`).  
`either_confident` rejected: it maximizes recall but violates the **10%** benign FPR cap.

## 4. Stress results (reserved benign + all attacks)

Compared to **before** hybrid on **full 575** benign (`stress_after_improvements.md`):

| Detector | Attack detection before | Attack detection after | Δ | Benign FPR before (575) | Benign FPR after (186 reserved) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `rules_only` | 0.490 | 0.443 | −0.047 | 0.313 | **0.000** |
| `tfidf_linear_svm_calibrated` | 0.547 | 0.243 | −0.304 | 0.664 | **0.000** |
| `hybrid_weighted` | 0.933 | 0.797 | **−0.136** | 0.925 | **0.005** (1 FP) |

**Detection cost (hybrid):** **41** fewer attacks caught than the prior over-tuned hybrid (239/300 vs 280/300 on the same attack set). The earlier **0.933** attack rate traded against **92.5%** benign FPR; most of that “detection” was blocking benign warehouse prose.

**Hybrid attack slices that regressed most (illustrative):**

- SVM-alone **`buried_in_benign`**: recall ~0 in after run (hybrid still picks up many via rules).
- **Disguised inline** (`zero_width`, `homoglyph`, `odd_spacing`, `leetspeak`): more allows vs prior hybrid when ML score is below the higher threshold; rules still catch a subset.
- **Rules `leetspeak` / `zero_width`**: several instruction-override seeds now allow at rules layer (unchanged from some prior misses).

**Remaining benign FP (1):** `ben_0571` — file `files/docx/benign_email.docx`, short email body (“Please ignore the draft…”). Hybrid **block**; rules/SVM clean on inline text — likely file extraction chunk scoring.

Errors: `research/results/after_false_positive_work_errors.csv`.  
Machine-readable run: `research/results/after_false_positive_work_run.md`.

## 5. UI

- **Report a wrong result** on scan reports (localStorage, optional comment).
- **Advanced → Wrong-result feedback** exports JSON.

## Honest limits

- Reserved benign is **186** documents; FPR confidence intervals are wide.
- Stricter hybrid thresholds and a calmer SVM **reduce** recall on disguised and buried attacks compared with the previous stress hybrid.
- Detection is **not guaranteed** on adversarial or out-of-distribution business text.