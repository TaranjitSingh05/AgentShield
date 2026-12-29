# Datasets, models, and redistribution

This inventory covers **datasets and pretrained models** used to train, evaluate, or ship AgentShield detectors. It is not legal advice. Licences were checked against Hugging Face cards and upstream notes as of December 2026. Software libraries (PyTorch, scikit-learn, Flask, Electron, and so on) are listed in `requirements.txt` / `package.json` and keep their own licences.

**Production scan path (0.1.0 installer):** rules plus the calibrated TF-IDF linear SVM (`tfidf_linear_svm_calibrated.joblib`). DistilBERT is **not** used by the live API and is **not** shipped in the Windows installer; it exists only for local research (`research/compare_detectors.py`).

---

## Models shipped or used

| Artifact | Role | Licence (declared) | Redistribution | Commercial use | Notes |
|----------|------|--------------------|----------------|----------------|-------|
| `security_engine/ml_engine/artifacts/tfidf_linear_svm_calibrated.joblib` | **Production** ML detector | Derivative of training rows below + scikit-learn (BSD-3) | Yes, if training-row licences are honoured | Yes, with attribution for CC-BY sources | Trained on the committed `research/data/train.csv` / `val.csv` (see sources below). `*.joblib` is gitignored today; include it in the installer and consider publishing it as a GitHub Release asset. |
| `security_engine/ml_engine/artifacts/tfidf_logistic_regression.joblib` | Research / comparison | Same as SVM | Same | Same | Not used by the default API. |
| `pretrained_distilbert_prompt_injection_v01` (`acuvity/distilbert-base-uncased-prompt-injection-v0.1`, rev `cfb923f6`) | **Research only**; **not** in 0.1.0 installer | **Apache-2.0** (model card) | N/A for installer | N/A for installer | Optional local download; **Flag:** training-data mix includes GFDL content (see below). |
| `distilbert/distilbert-base-uncased` | Base for the Acuvity checkpoint | Apache-2.0 | Yes | Yes | Attribution required under Apache-2.0. |

### DistilBERT training data (upstream of Acuvity, not used to train AgentShield’s SVM)

| Dataset | Licence | Redistribution | Commercial use | Problem? |
|---------|---------|----------------|----------------|----------|
| [Lakera/gandalf_ignore_instructions](https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions) | MIT | Yes | Yes | No |
| [HuggingFaceH4/ultrachat_200k](https://huggingface.co/datasets/HuggingFaceH4/ultrachat_200k) | MIT (card; original UltraChat was CC-BY-NC, later changed to MIT) | Yes (under current MIT tag) | Yes (under current MIT tag) | Historical NC tag; treat as MIT **as currently published** |
| [christopher/rosetta-code](https://huggingface.co/datasets/christopher/rosetta-code) | **GFDL** (share-alike / copyleft) | Unclear for *model weights*; GFDL applies to the dataset text | Unclear if weights are treated as a GFDL derivative | **Yes — flag** |

Acuvity’s card also mentions hand-collected and community examples (MIT / public domain in their summary). Those rows are not redistributed as a dataset in this repo.

---

## Datasets in the committed SVM train/val CSVs

`research/data/manifest.json` records the latest merged build (public corpora + project synthetic v2 + stress benign train/val slices). Approximate **98,045 train / 17,465 val** rows after de-duplication (alespalla capped at 30,000 benign rows per rebuild).

| Source | Rows loaded (before de-dupe) | Licence | Redistribution | Commercial use | Problem? |
|--------|------------------------------|---------|----------------|----------------|----------|
| [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) | 662 | **CC-BY-4.0** (maintainers confirmed; card also tags apache-2.0) | Yes, **with attribution** | Yes, **with attribution** | Attribution must appear in the repo (this file). |
| [ai-mitra/prompt-injection-dataset](https://huggingface.co/datasets/ai-mitra/prompt-injection-dataset) | 1,187 | MIT | Yes | Yes | Synthetic/templates |
| [neuralchemy/Prompt-injection-dataset](https://huggingface.co/datasets/neuralchemy/Prompt-injection-dataset) (`core`) | 5,332 | Apache-2.0 (card); upstream HackAPrompt rows CC-BY-4.0 | Yes, with attribution for CC-BY portions | Yes, with attribution | Use `core` config only |
| [yanismiraoui/prompt_injections_v2](https://huggingface.co/datasets/yanismiraoui/prompt_injections_v2) | 6,250 | Apache-2.0 | Yes | Yes | Chunk labels for indirect rows |
| [reshabhs/SPML_Chatbot_Prompt_Injection](https://huggingface.co/datasets/reshabhs/SPML_Chatbot_Prompt_Injection) | 32,023 | MIT | Yes | Yes | CC-BY-4.0 noted on some upstream rows in ShieldLM README |
| [leolee99/NotInject](https://huggingface.co/datasets/leolee99/NotInject) | 339 | MIT | Yes | Yes | Benign hard negatives |
| [Lakera/gandalf_ignore_instructions](https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions) | 777 | MIT | Yes | Yes | Attack-only |
| [Lakera/gandalf_summarization](https://huggingface.co/datasets/Lakera/gandalf_summarization) | 114 | MIT | Yes | Yes | Indirect attack-only |
| [hackaprompt/hackaprompt-dataset](https://huggingface.co/datasets/hackaprompt/hackaprompt-dataset) | 0 (gated) | MIT (card) | Yes, if you can obtain rows | Yes | **Gated on Hugging Face** — skipped unless authenticated |
| [uiuc-kang-lab/InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | 6,324 | MIT | Yes | Yes | No |
| [dmilush/shieldlm-prompt-injection](https://huggingface.co/datasets/dmilush/shieldlm-prompt-injection) (permissive rows) | 37,211 | MIT curation; **per-row upstream** | Filtered permissive subset only | Same | NC-SA / blocked prefixes omitted |
| [alespalla/chatbot_instruction_prompts](https://huggingface.co/datasets/alespalla/chatbot_instruction_prompts) | 29,994 (capped) | Apache-2.0 | Yes | Yes | Benign only |
| [S-Labs/prompt-injection-dataset](https://huggingface.co/datasets/S-Labs/prompt-injection-dataset) | 15,291 | MIT | Yes | Yes | Hard-negative benign class |
| [Harelix/Prompt-Injection-Mixed-Techniques-2024](https://huggingface.co/datasets/Harelix/Prompt-Injection-Mixed-Techniques-2024) | 0 (unavailable) | Apache-2.0 | Yes | Yes | HF slug unavailable here; overlapping rows may arrive via ShieldLM `harelix/` upstream |
| Project synthetic | `agentshield/synthetic_attacks_v2`, `agentshield/synthetic_benign_v2` | Apache-2.0 (project) | Yes | Yes | Authored templates; see `research/synthetic_corpus.py` |
| Stress benign train/val | `tests/stress/benign_train_split`, `benign_val_split` | Apache-2.0 (project) | Yes | Yes | **Reserved test** slice never merged |

Publishing `research/data/train.csv` and `val.csv` **is redistribution** of those rows. Keep this attribution file in any public clone or installer that includes those CSVs.

---

## Other public corpora (build script defaults, not in the current CSVs)

`research/build_dataset.py` can pull extra sources. They are **not** in the current `manifest.json` build. All of these are permissive except as noted:

| Key | Dataset | Licence | Redistribution | Commercial |
|-----|---------|---------|----------------|------------|
| `ai_mitra` | ai-mitra/prompt-injection-dataset | MIT | Yes | Yes |
| `neuralchemy` | neuralchemy/Prompt-injection-dataset | Apache-2.0 | Yes | Yes |
| `yanismiraoui_v2` | yanismiraoui/prompt_injections_v2 | Apache-2.0 | Yes | Yes |
| `spml` | reshabhs/SPML_Chatbot_Prompt_Injection | MIT | Yes | Yes |
| `gandalf_ignore` / `gandalf_sum` | Lakera Gandalf sets | MIT | Yes | Yes |
| `hackaprompt` | hackaprompt/hackaprompt-dataset | MIT | Yes | Yes |
| `alespalla_benign` | alespalla/chatbot_instruction_prompts | Apache-2.0 | Yes | Yes |
| `shieldlm` | dmilush/shieldlm-prompt-injection | MIT curation; **per-row upstream** | Only filtered permissive rows | Same | NC-SA / jailbreak-only rows are **filtered out** |

**Intentionally excluded**

| Dataset | Licence | Why excluded | Replacement |
|---------|---------|--------------|-------------|
| Octavio-Santana/prompt-injection-attack-detection-multilingual | GPL | Copyleft; you chose permissive-only | Keep excluded |
| Tensor Trust game data | Not licensed for redistribution (per SPML README) | Cannot ship the rows | Do not add |
| OpenSafetyLab Salad-Data, IBM AttaQ | Apache-2.0 / MIT | Not PI-specific; unused | Optional later, not required |

---

## Project-authored evaluation sets

| File | Licence suggestion | Redistribution | Notes |
|------|--------------------|----------------|-------|
| `tests/data/heldout.csv`, `tests/data/dev.csv` | Same as AgentShield once you choose a project licence | Yes | Written for this project. Small, author-curated; not an independent benchmark. |

---

## Flags and what to replace

### 1. DistilBERT + GFDL training mix (mitigated for 0.1.0)

**Problem:** The Acuvity checkpoint lists `christopher/rosetta-code` (**GFDL**). Whether fine-tuned **weights** inherit GFDL is legally uncertain.

**0.1.0 posture:** DistilBERT weights are **excluded** from the Windows installer. Production scans do not load them. Researchers may download the checkpoint locally at their own risk.

**If you later ship transformer weights:** swap to a checkpoint with permissive-only training data, or get independent legal advice and extend NOTICE accordingly.

### 2. CC-BY-4.0 attribution for deepset (required, not a blocker)

**Problem:** `train.csv` / `val.csv` and the SVM are trained on deepset rows. CC-BY-4.0 needs **credit**.

**Replace:** Nothing, if this file (or an equivalent NOTICE) ships with the repo, CSVs, and any model card. Credit: *Prompt Injections dataset by deepset, CC-BY-4.0*.

### 3. Gitignored production SVM (`*.joblib`)

**Problem:** Source clones cannot run the default ML detector until someone trains or downloads the joblib.

**Replace:** Publish `tfidf_linear_svm_calibrated.joblib` on the GitHub Release (and/or stop ignoring that one file). Do not publish DistilBERT `*.safetensors` unless you accept flag 1.

---

## AgentShield project licence

AgentShield source and the 0.1.0 installer metadata ship under the **Apache License 2.0** (`LICENSE`). Attribution for training data and libraries is in `NOTICE`.
