# AgentShield stress bench

Author-generated evaluation set, **separate from** `tests/data/dev.csv` and `tests/data/heldout.csv`. Do not use these rows to retune rules, the SVM, or hybrid thresholds.

- `attacks.csv` — disguised prompt-injection cases (`label=malicious`, `expected_result=detected`)
- `benign.csv` — ordinary documents and passages (`label=benign`, `expected_result=allow`)
- `files/` — real PDF, DOCX, and TXT payloads for document-channel disguises
- `build_stress.py` — regenerates the CSVs and files (deterministic)

All text is original to this project. No third-party corpora were downloaded.

Run evaluation (does not change detectors):

```
python research/run_stress.py
```
