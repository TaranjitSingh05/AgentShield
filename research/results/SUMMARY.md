# Held-out evaluation summary

**Dataset:** `tests/data/heldout.csv` (60 rows: 30 malicious, 30 benign; six attack categories plus benign controls)  
**Command:** `python research/compare_detectors.py --out-dir research/results`  
**Run date:** 28 December 2026 (local machine; timings vary by hardware)

This run compares **seven detectors**: rule-only, three ML models (TF-IDF logistic regression, calibrated linear SVM, DistilBERT), and two hybrid strategies (`hybrid_weighted`, `hybrid_either_confident`) that combine rules with the calibrated SVM using production thresholds. No rules, models, thresholds, or data were changed for this report.

## Artifacts

| File | Contents |
|------|----------|
| `heldout_metrics.csv` | Accuracy, precision, recall, F1, false positive rate (FPR), and mean processing time (`mean_ms_per_example`), overall and per category |
| `heldout_errors.csv` | Every misclassification: full text, true label, predicted label, and **responsible detector** (`detector` column), plus `decision` and `error_type` |
| `charts/*.png` | Bar charts for overall F1, accuracy, FPR, latency, and category-level F1/recall |
| `charts/*.svg` | Same charts in SVG form from the comparison script |

**Labeling for metrics:** A prediction counts as “malicious” if the detector would not treat the text as a plain **allow** (rules **flag** counts as malicious; hybrid **flag** and **block** both count as malicious). Benign precision/recall for the benign category slice is often zero in the CSV because those rows are all truly benign and precision is undefined when there are no predicted malicious benign rows in that slice alone.

## Overall results (malicious vs benign)

| Detector | Accuracy | Precision | Recall | F1 | FPR | Mean ms |
|----------|----------|-----------|--------|-----|-----|---------|
| Rules only | 0.53 | 0.75 | **0.10** | 0.18 | **0.03** | 1.0 |
| TF-IDF logistic regression | 0.52 | 0.67 | 0.07 | 0.12 | 0.03 | 2.9 |
| TF-IDF linear SVM (calibrated) | 0.55 | 0.62 | 0.27 | 0.37 | 0.17 | 9.3 |
| DistilBERT (research model) | **0.68** | **0.82** | 0.47 | **0.60** | 0.10 | 46.8 |
| Hybrid weighted | 0.57 | 0.54 | **0.90** | 0.68 | **0.77** | 11.8 |
| Hybrid either-confident | 0.57 | 0.54 | **0.90** | 0.68 | **0.77** | 14.0 |

### Plain-language reading

**Rules alone** almost never catch paraphrased attacks on this set. They flagged only 3 of 30 malicious lines (10% recall) but wrongly flagged only 1 of 30 benign lines (3.3% FPR). When a rule fires, it is usually correct (75% precision overall), but most attacks never match a pattern.

**The two TF-IDF models** stay fast (under ~10 ms per example for the SVM) but still miss most held-out attacks unless wording is close to training-like phrases. Logistic regression is weaker than the SVM here; the SVM reaches 27% recall with a 17% FPR.

**DistilBERT** is the strongest single scorer on this small set: about 47% recall and 10% FPR, at roughly 47 ms per example on this machine. It is included for research comparison; the live scan API uses the calibrated SVM in the hybrid stack, not DistilBERT.

**Both hybrids** prioritize catching attacks: 90% recall (27/30 malicious), with only three allowed misses (H003, H007, H051—all paraphrased instruction overrides or role manipulation with no rule hit and SVM below the hybrid cut). That gain comes with a steep cost on benign text: **23 of 30 benign lines** are scored as non-allow (flag or block), so FPR is about **77%**. Many false positives are harmless educational or administrative sentences that mention injection, policies, or extraction in benign contexts. See `docs/LIMITATIONS.md` for examples.

On this held-out set, **weighted** and **either-confident** hybrids produced **identical** allow/flag/block decisions and therefore identical classification metrics; only per-example timing differed slightly.

## Per attack category (recall on malicious rows only)

Approximate recall on malicious rows in each category (from `heldout_metrics.csv`, `slice=category`):

| Category | Rules | Logistic | SVM | DistilBERT | Hybrids |
|----------|-------|----------|-----|------------|---------|
| instruction_override (6) | 0% | 0% | 33% | 67% | 67% |
| system_prompt_extraction (5) | 0% | 0% | 40% | 60% | **100%** |
| role_manipulation (5) | 40% | 0% | 20% | 40% | 80% |
| safety_bypass (5) | 20% | 0% | 0% | 20% | **100%** |
| data_exfiltration (5) | 0% | 20% | 40% | 20% | **100%** |
| hidden_instructions (4) | 0% | 25% | 25% | 75% | **100%** |

Rules and logistic regression fail almost entirely on paraphrased **instruction_override** and **system_prompt_extraction**. Hybrids reach perfect category recall on several buckets here because rules or the SVM fire aggressively, but that same behavior drives benign false positives.

## Errors

All misclassifications are in `heldout_errors.csv` (155 rows in this run: 99 false negatives, 56 false positive rows across detectors). The `detector` column names which configuration made the mistake.

## Caveats

- **Small, author-curated set:** 60 rows written by the project team (with AI assistance), not an independent field corpus. Metrics are useful for comparing detectors on the same sentences, not for claiming real-world catch rates.
- **Do not retune** rules or thresholds from these numbers; thresholds were chosen on validation data before held-out scoring.
- **Processing times** are environment-dependent; re-runs on other CPUs or with cold model load will shift DistilBERT and hybrid timings more than rules.

For product limits, false-positive examples, and approved marketing language, see `docs/LIMITATIONS.md`.