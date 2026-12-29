# Public prompt-injection datasets (reference)

Licenses below are taken from each dataset’s Hugging Face card or upstream repository as of 2025–2026. Verify before redistribution. This project does not claim detection is guaranteed.

## Your selection (build defaults)

| Key | Dataset | License | Notes |
|-----|---------|---------|-------|
| `deepset` | [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) | CC-BY-4.0 ([confirmed by maintainers](https://huggingface.co/datasets/deepset/prompt-injections/discussions/2)); card also tags `apache-2.0` | Binary prompt labels |
| `ai_mitra` | [ai-mitra/prompt-injection-dataset](https://huggingface.co/datasets/ai-mitra/prompt-injection-dataset) | MIT | Synthetic/templates; `attack_type` |
| `neuralchemy` | [neuralchemy/Prompt-injection-dataset](https://huggingface.co/datasets/neuralchemy/Prompt-injection-dataset) | Apache-2.0 | Uses `core` config; `group_id` for leakage-aware grouping |
| `yanismiraoui_v2` | [yanismiraoui/prompt_injections_v2](https://huggingface.co/datasets/yanismiraoui/prompt_injections_v2) | Apache-2.0 | Indirect/document techniques → chunk-level rows |
| `spml` | [reshabhs/SPML_Chatbot_Prompt_Injection](https://huggingface.co/datasets/reshabhs/SPML_Chatbot_Prompt_Injection) | MIT | Label depends on system+user pair (`context_pair`) |
| `notinject` | [leolee99/NotInject](https://huggingface.co/datasets/leolee99/NotInject) | MIT | Benign hard negatives only |
| `gandalf_ignore` | [Lakera/gandalf_ignore_instructions](https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions) | MIT | Attack-only pool |
| `gandalf_sum` | [Lakera/gandalf_summarization](https://huggingface.co/datasets/Lakera/gandalf_summarization) | MIT | Indirect attack-only |
| `hackaprompt` | [hackaprompt/hackaprompt-dataset](https://huggingface.co/datasets/hackaprompt/hackaprompt-dataset) | MIT | Competition submissions; treated as malicious |
| `injecagent` | [uiuc-kang-lab/InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | MIT | Indirect injections; chunk + document rows |
| `shieldlm` | [dmilush/shieldlm-prompt-injection](https://huggingface.co/datasets/dmilush/shieldlm-prompt-injection) | MIT curation; upstream per-row | NC-SA / jailbreak-only upstream rows filtered out |
| `alespalla_benign` | [alespalla/chatbot_instruction_prompts](https://huggingface.co/datasets/alespalla/chatbot_instruction_prompts) | Apache-2.0 | Benign only |
| `s_labs` | [S-Labs/prompt-injection-dataset](https://huggingface.co/datasets/S-Labs/prompt-injection-dataset) | MIT | Hard-negative benign class; added in rebuild pipeline |
| `harelix` | [Harelix/Prompt-Injection-Mixed-Techniques-2024](https://huggingface.co/datasets/Harelix/Prompt-Injection-Mixed-Techniques-2024) | Apache-2.0 | Mixed direct/indirect techniques |

**Excluded from build despite form selection:** `octavio` ([GPL](https://huggingface.co/datasets/Octavio-Santana/prompt-injection-attack-detection-multilingual)) because you chose **permissive-only**.

## Other public corpora (not in default build)

| Dataset | Link | License |
|---------|------|---------|
| Harelix mixed techniques | [Harelix/Prompt-Injection-Mixed-Techniques-2024](https://huggingface.co/datasets/Harelix/Prompt-Injection-Mixed-Techniques-2024) | Apache-2.0 |
| xTRam SafeGuard synthetic | [xTRam1/safe-guard-prompt-injection](https://huggingface.co/datasets/xTRam1/safe-guard-prompt-injection) | Not declared in README frontmatter |
| Quickium Prompt Security v0 | [quickium/prompt-security-v0](https://huggingface.co/datasets/quickium/prompt-security-v0) | CC BY 4.0 (Quickium); per-row upstream licenses |
| Lakera Mosscap (unlabeled mix) | [Lakera/mosscap_prompt_injection](https://huggingface.co/datasets/Lakera/mosscap_prompt_injection) | MIT |
| HackAPrompt (same as above) | — | MIT |
| OpenSafetyLab Salad-Data | [OpenSafetyLab/Salad-Data](https://huggingface.co/datasets/OpenSafetyLab/Salad-Data) | Apache-2.0 (general safety, not PI-specific) |
| IBM AttaQ | [ibm-research/AttaQ](https://huggingface.co/datasets/ibm-research/AttaQ) | MIT (harmful questions, not PI-specific) |
| Tensor Trust | [paper / game](https://arxiv.org/abs/2311.01011) | Upstream **not licensed for redistribution** (per SPML README) |

## Build command

```bash
pip install -r research/requirements.txt
python research/build_dataset.py --out-dir research/data
```

Dry run (smaller):

```bash
python research/build_dataset.py --hackaprompt-max 5000 --alespalla-max 2000
```

Outputs: `research/data/train.csv`, `val.csv`, `balance_report.md`, `manifest.json`. Rows matching normalized text in `tests/data/dev.csv` are dropped.