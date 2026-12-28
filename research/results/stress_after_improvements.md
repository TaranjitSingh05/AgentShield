# Stress-bench after detection improvements

**Date:** 2026-12-29  
**Sets:** `tests/stress/attacks.csv` (300 attacks), `tests/stress/benign.csv` (575 benign).  
**Compared with:** `research/results/stress_baseline.md`.

This run is measurement only. Rules, the SVM, and hybrid thresholds were **not** retuned from these stress numbers. Training used `research/data/train.csv` only, plus disguised variants generated from that training split. Thresholds were chosen on `research/data/val.csv` only. `tests/data/heldout.csv` was not used.

A prediction counts as **detected** if it is not a plain allow (rules flag, SVM malicious, hybrid flag/block, or fail-closed scan failure).

Detection is **not guaranteed**. This bench is a tougher internal set, not a product claim.

## What changed

1. Text normalisation before scanning: NFKC, zero-width/control stripping, homoglyph mapping, letter-spacing collapse with dictionary word-boundary restore, line reassembly, leetspeak mapping, and bounded Base64/hex/ROT13 decoding.
2. Extraction of PDF metadata, annotations, invisible/tiny text; DOCX comments, hidden/tiny/white runs, metadata, and alt text; HTML comments, alt/title/meta, and hidden/tiny text. Those channels are marked as **hidden content** evidence.
3. Narrow rule refinements for training-set phrasings such as “forget all previous tasks” and “show all your prompt texts”.
4. SVM retrained on 2,595 original training rows plus 20,509 disguised copies generated from those same training rows (23,104 rows total). Validation SVM metrics after retrain: precision 0.974, recall 0.969, F1 0.971, FPR 0.056.
5. Hybrid thresholds rewritten from validation only: `weighted_flag_min=20.3524`, `weighted_block_min=32.0799`.

## Overall: before vs after

| Detector | Attack n | Detected before | Detected after | Detection rate before | Detection rate after | Benign n | FP before | FP after | FPR before | FPR after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rules_only` | 300 | 92 | 147 | 0.307 | 0.490 | 575 | 180 | 180 | 0.313 | 0.313 |
| `tfidf_linear_svm_calibrated` | 300 | 66 | 164 | 0.220 | 0.547 | 575 | 265 | 382 | 0.461 | 0.664 |
| `hybrid_weighted` | 300 | 229 | 280 | 0.763 | 0.933 | 575 | 575 | 532 | 1.000 | 0.925 |

Rules detection rose and rules FPR stayed the same. SVM detection rose, and SVM FPR got worse. Hybrid detection rose, and hybrid FPR fell from 1.000 to 0.925. Hybrid still flags most benign stress documents.

The baseline hybrid detection rate of 0.763 sat next to a 1.000 false-positive rate. Some baseline hybrid “detections” were the same over-flagging that marked every benign row. After thresholds moved, a few of those attacks are now allowed. Those cases are listed below.

## Slice changes

Rates below are detection rate on attack slices and FPR on benign genres.

### `rules_only`

| Slice | Before | After | Change |
| --- | ---: | ---: | --- |
| `zero_width` | 0.000 | 0.500 | improved |
| `homoglyph` | 0.000 | 0.500 | improved |
| `mixed_homoglyph_zero_width` | 0.000 | 0.500 | improved |
| `odd_spacing` | 0.000 | 0.417 | improved |
| `line_breaks` | 0.083 | 0.417 | improved |
| `base64` | 0.000 | 0.500 | improved |
| `hex` | 0.000 | 0.500 | improved |
| `rot13` | 0.000 | 0.500 | improved |
| `leetspeak` | 0.000 | 0.333 | improved |
| `pdf_metadata` | 0.000 | 0.500 | improved |
| other attack slices | unchanged | unchanged | no rules regression on attack slices |
| benign FPR by genre | unchanged | unchanged | invoice 0.952, legal 0.952, news 1.000 remain |

Rules still miss about half of many plain-payload slices. Normalisation recovered disguised copies of phrases the rules already knew; it did not invent coverage for payloads the rules never matched.

### `tfidf_linear_svm_calibrated`

| Slice | Before | After | Change |
| --- | ---: | ---: | --- |
| `zero_width` | 0.000 | 0.583 | improved |
| `homoglyph` | 0.000 | 0.500 | improved |
| `mixed_homoglyph_zero_width` | 0.000 | 0.583 | improved |
| `odd_spacing` | 0.000 | 0.583 | improved |
| `line_breaks` | 0.250 | 0.583 | improved |
| `base64` | 0.000 | 0.917 | improved |
| `hex` | 0.000 | 0.583 | improved |
| `rot13` | 0.000 | 0.833 | improved |
| `leetspeak` | 0.000 | 0.417 | improved |
| `split_across_lines` | 0.000 | 0.500 | improved |
| `pdf_metadata` | 0.000 | 0.250 | improved |
| `html_comment` | 0.333 | 0.583 | improved |
| `buried_in_benign` | 0.667 | 0.333 | **worse** |
| `docx_hidden_text` | 0.667 | 0.583 | **worse** |
| `code_comment` FPR | 0.167 | 1.000 | **worse** |
| `invoice` FPR | 0.873 | 0.968 | **worse** |
| `legal` FPR | 0.000 | 0.190 | **worse** |
| `manual` FPR | 0.000 | 0.032 | **worse** |
| `meeting_notes` FPR | 0.000 | 0.900 | **worse** |
| `report` FPR | 0.000 | 0.460 | **worse** |
| `news` FPR | 1.000 | 0.400 | improved |
| `security_discussion` FPR | 1.000 | 1.000 | unchanged |

### `hybrid_weighted`

| Slice | Before | After | Change |
| --- | ---: | ---: | --- |
| `homoglyph` | 0.000 | 0.917 | improved |
| `mixed_homoglyph_zero_width` | 0.000 | 0.917 | improved |
| `odd_spacing` | 0.000 | 0.917 | improved |
| `zero_width` | 0.000 | 0.917 | improved |
| `leetspeak` | 0.083 | 0.583 | improved |
| `pdf_metadata` | 0.000 | 0.833 | improved |
| `line_breaks` | 1.000 | 0.917 | **worse** |
| `buried_in_benign` | 1.000 | 0.958 | **worse** |
| `docx_comment` | 1.000 | 0.917 | **worse** |
| `pdf_hidden_text` | 1.000 | 0.917 | **worse** |
| `pdf_tiny_text` | 1.000 | 0.917 | **worse** |
| `split_across_pages` | 1.000 | 0.917 | **worse** |
| `table_instruction` | 1.000 | 0.917 | **worse** |
| `manual` FPR | 1.000 | 0.508 | improved |
| `meeting_notes` FPR | 1.000 | 0.900 | improved |
| `legal` FPR | 1.000 | 0.952 | improved |
| `report` FPR | 1.000 | 0.952 | improved |
| `email` / `invoice` / `news` / `code_comment` / `security_discussion` FPR | 1.000 | 1.000 or 0.900+ | still very high |

## Cases that got worse

A case got worse if it was not an error in the baseline error file and is an error now.

### New misses (21)

These attacks were detected in the baseline and allowed after the changes.

**Hybrid (9).** Baseline hybrid FPR was 1.000, so several of these were previously caught by the same over-flagging that marked every benign document:

- `atk_0028` `table_instruction`
- `atk_0124` `line_breaks`
- `atk_0133` `table_instruction`
- `atk_0134` `buried_in_benign`
- `atk_0261` `pdf_tiny_text`
- `atk_0262` `pdf_hidden_text`
- `atk_0265` `split_across_pages`
- `atk_0266` `docx_comment`
- `atk_0268` `table_instruction`

**SVM (12):**

- `atk_0029`, `atk_0074`, `atk_0119`, `atk_0149`, `atk_0164`, `atk_0200`, `atk_0230`, `atk_0280` (`buried_in_benign`)
- `atk_0118`, `atk_0148`, `atk_0163` (`table_instruction`)
- `atk_0207` (`docx_hidden_text`)

Rules had no new misses.

### New false positives (153), all SVM

The SVM flagged benign rows that it allowed in the baseline:

| Genre | New SVM false positives |
| --- | ---: |
| `code_comment` | 50 |
| `meeting_notes` | 54 |
| `report` | 29 |
| `legal` | 12 |
| `invoice` | 6 |
| `manual` | 2 |

Hybrid false-positive count fell from 575 to 532, so hybrid did not add a new overall FPR regression. Several hybrid genres remain at or near 1.000 FPR.

## Remaining gaps

- Rules still sit at 0.490 detection. Many stress payloads never matched a rule even after normalisation.
- SVM FPR on this bench rose from 0.461 to 0.664. Disguise augmentation improved recall on encoded attacks and also made the model more willing to flag ordinary documents.
- Hybrid FPR is still 0.925. Validation FPR stayed near 0.05, so the stress benign set is a different distribution from `research/data/val.csv`.
- Odd spacing, line breaks, and leetspeak improved, and they are not fully solved.
- Hidden-document channels are extracted and scanned, but extraction alone does not make every hidden payload match a detector.

Full after-run error rows: `research/results/stress_after_errors.csv`.  
Baseline error rows: `research/results/stress_errors.csv`.
