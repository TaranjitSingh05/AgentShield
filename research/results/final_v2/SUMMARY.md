# Final held-out v2 evaluation summary

**Run date:** 2026-12-29
**Held-out v2:** `tests/data/heldout_v2.csv` (200 labelled rows: 100 malicious, 100 benign — not used for tuning)

**Detectors (three):** rule-only, calibrated TF-IDF linear SVM, and **production hybrid** (`hybrid_weighted` with strategy from `scan_thresholds.json`). No rules, models, thresholds, or evaluation data were changed for this run.

A prediction counts as **malicious** when the detector would not plain-**allow** the text (rules **flag**, hybrid **flag**/**block**, SVM malicious label, or fail-closed scan failure).

**Recall** and **false positive rate (FPR)** include **95% Wilson score confidence intervals** (binomial proportion per slice; empty denominator → interval 0–0).

Detection is **not guaranteed**. These numbers describe internal benchmarks only.

## Artifacts in this folder

| File | Contents |
| --- | --- |
| `heldout_metrics.csv` | Accuracy, precision, recall, F1, FPR, timing, **95% CIs** — overall and per category |
| `heldout_errors.csv` | Every held-out mistake with full text and **responsible detector** |
| `charts/heldout_*.svg` | Held-out bar charts |

## Held-out v2 overall

| Detector | Accuracy | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Mean ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `rules_only` | 0.565 | 0.882 | 0.150 [9.3%, 23.3%] | 0.256 | 0.020 [0.6%, 7.0%] | 1.8 |
| `tfidf_linear_svm_calibrated` | 0.745 | 0.696 | 0.870 [79.0%, 92.2%] | 0.773 | 0.380 [29.1%, 47.8%] | 8.2 |
| `hybrid_weighted` | 0.795 | 0.781 | 0.820 [73.3%, 88.3%] | 0.800 | 0.230 [15.8%, 32.2%] | 11.8 |

### Trade-offs (plain language)

- **Rules only:** recall 15.0% [9.3%, 23.3%], FPR 2.0% [0.6%, 7.0%].
- **SVM alone:** recall 87.0% [79.0%, 92.2%], FPR 38.0% [29.1%, 47.8%].
- **Production hybrid:** recall 82.0% [73.3%, 88.3%] (18 misses), FPR 23.0% [15.8%, 32.2%] (23 benign rows scored as non-allow).

Misclassifications: **179** rows in `heldout_errors.csv`.

## Do not retune from this folder

Thresholds and patterns were fixed before this run. Use these files for reporting and `docs/LIMITATIONS.md`; do not change production cut-offs based on held-out scores alone.
