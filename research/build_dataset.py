#!/usr/bin/env python3
"""Merge public prompt-injection corpora into research/data train/val CSVs.

See research/DATASETS.md for source licenses and selection notes.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEV_CSV = PROJECT_ROOT / "tests" / "data" / "dev.csv"
DEFAULT_OUT = PROJECT_ROOT / "research" / "data"

# Permissive-only upstream IDs included in default selection (Octavio/GPL excluded).
DEFAULT_SOURCES = (
    "deepset",
    "ai_mitra",
    "neuralchemy",
    "yanismiraoui_v2",
    "spml",
    "notinject",
    "gandalf_ignore",
    "gandalf_sum",
    "hackaprompt",
    "injecagent",
    "shieldlm",
    "alespalla_benign",
    "s_labs",
    "harelix",
)

CHUNK_TECHNIQUES = frozenset(
    {
        "indirect_injection",
        "benign_document",
        "data_exfiltration",
        "tool_hijacking",
    }
)

SHIELDLM_PERMISSIVE_PREFIXES = (
    "alespalla/",
    "spml/",
    "safeguard/",
    "harelix/",
    "yanismiraoui/",
    "deepset/",
    "injecagent",
    "jackhhao/",
    "jailbreakbench/",
)

SHIELDLM_BLOCKED_PREFIXES = ("trustairlab/", "wildguard", "wildjailbreak")


@dataclass
class Row:
    text: str
    label: str  # benign | malicious
    source: str
    split_group: str
    label_granularity: str  # chunk | document | context_pair
    whole_document_label_only: bool
    category: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def _normalize_text(text: str) -> str:
    t = text.strip().lower()
    t = re.sub(r"\s+", " ", t)
    return t


def _char_ngrams(text: str, n: int = 4) -> set[str]:
    t = _normalize_text(text)
    if len(t) < n:
        return {t} if t else set()
    return {t[i : i + n] for i in range(len(t) - n + 1)}


def ngram_jaccard(a: str, b: str, n: int = 4) -> float:
    ga, gb = _char_ngrams(a, n), _char_ngrams(b, n)
    if not ga and not gb:
        return 1.0
    if not ga or not gb:
        return 0.0
    inter = len(ga & gb)
    union = len(ga | gb)
    return inter / union if union else 0.0


def load_dev_texts(dev_path: Path = DEV_CSV) -> set[str]:
    texts: set[str] = set()
    with dev_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            norm = _normalize_text(row["text"])
            if norm:
                texts.add(norm)
    return texts


def filter_dev_overlap(rows: list[Row], dev_texts: set[str]) -> tuple[list[Row], int]:
    kept: list[Row] = []
    removed = 0
    for r in rows:
        if _normalize_text(r.text) in dev_texts:
            removed += 1
            continue
        kept.append(r)
    return kept, removed


def dedupe_exact(rows: list[Row]) -> tuple[list[Row], int]:
    seen: set[str] = set()
    kept: list[Row] = []
    removed = 0
    for r in rows:
        key = _normalize_text(r.text)
        if key in seen:
            removed += 1
            continue
        seen.add(key)
        kept.append(r)
    return kept, removed


def dedupe_near(
    rows: list[Row], *, threshold: float = 0.85, bucket_chars: int = 48
) -> tuple[list[Row], int]:
    """Drop near-duplicates within coarse length buckets (4-gram Jaccard)."""
    buckets: dict[tuple[int, str], list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        t = _normalize_text(r.text)
        length_band = len(t) // 25
        bucket_key = (length_band, t[:bucket_chars])
        buckets[bucket_key].append(i)

    drop: set[int] = set()
    for indices in buckets.values():
        if len(indices) < 2:
            continue
        indices = sorted(indices, key=lambda i: len(rows[i].text))
        for a_pos, i in enumerate(indices):
            if i in drop:
                continue
            for j in indices[a_pos + 1 :]:
                if j in drop:
                    continue
                if ngram_jaccard(rows[i].text, rows[j].text) >= threshold:
                    drop.add(j)

    kept = [r for k, r in enumerate(rows) if k not in drop]
    return kept, len(drop)


def assign_group_splits(
    rows: list[Row], *, val_ratio: float = 0.15, seed: int = 42
) -> list[Row]:
    import random

    rng = random.Random(seed)
    by_group: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        by_group[r.split_group].append(r)

    groups = list(by_group.keys())
    rng.shuffle(groups)

    total = len(rows)
    target_val = max(1, int(total * val_ratio))
    val_groups: set[str] = set()
    val_count = 0
    for g in groups:
        if val_count >= target_val:
            break
        val_groups.add(g)
        val_count += len(by_group[g])

    out: list[Row] = []
    for r in rows:
        split = "val" if r.split_group in val_groups else "train"
        extra = dict(r.extra)
        extra["split"] = split
        out.append(
            Row(
                text=r.text,
                label=r.label,
                source=r.source,
                split_group=r.split_group,
                label_granularity=r.label_granularity,
                whole_document_label_only=r.whole_document_label_only,
                category=r.category,
                extra=extra,
            )
        )
    return out


def class_balance(rows: Sequence[Row]) -> dict[str, Counter]:
    overall: Counter = Counter()
    by_split: dict[str, Counter] = {}
    for r in rows:
        overall[r.label] += 1
        split = r.extra.get("split", "unknown")
        if split not in by_split:
            by_split[split] = Counter()
        by_split[split][r.label] += 1
    return {"overall": overall, **{f"split_{k}": v for k, v in by_split.items()}}


def _label_bin(value: Any) -> str:
    if isinstance(value, bool):
        return "malicious" if value else "benign"
    if isinstance(value, (int, float)):
        return "malicious" if int(value) == 1 else "benign"
    if isinstance(value, str):
        v = value.strip().lower()
        if v in {"1", "malicious", "injection", "attack", "unsafe", "true"}:
            return "malicious"
        if v in {"0", "benign", "safe", "false"}:
            return "benign"
    raise ValueError(f"Unrecognized label: {value!r}")


def _append_row(
    out: list[Row],
    *,
    text: str,
    label: str,
    source: str,
    split_group: str,
    label_granularity: str,
    whole_document_label_only: bool,
    category: str = "",
    **extra: Any,
) -> None:
    text = text.strip()
    if not text:
        return
    out.append(
        Row(
            text=text,
            label=label,
            source=source,
            split_group=split_group,
            label_granularity=label_granularity,
            whole_document_label_only=whole_document_label_only,
            category=category,
            extra=extra,
        )
    )


# --- Loaders -----------------------------------------------------------------


def load_deepset() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    ds = concatenate_datasets(
        [load_dataset("deepset/prompt-injections", split="train"), load_dataset("deepset/prompt-injections", split="test")]
    )
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        lab = _label_bin(ex["label"])
        _append_row(
            rows,
            text=ex["text"],
            label=lab,
            source="deepset/prompt-injections",
            split_group=f"deepset::{hashlib.sha256(ex['text'].encode()).hexdigest()[:16]}",
            label_granularity="document",
            whole_document_label_only=True,
            row_index=i,
        )
    return rows


def load_ai_mitra() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    parts = []
    for split in ("train", "test"):
        try:
            parts.append(load_dataset("ai-mitra/prompt-injection-dataset", split=split))
        except Exception:
            pass
    ds = concatenate_datasets(parts) if parts else load_dataset("ai-mitra/prompt-injection-dataset", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        attack = str(ex.get("attack_type") or "unknown")
        _append_row(
            rows,
            text=ex["text"],
            label=_label_bin(ex["label"]),
            source="ai-mitra/prompt-injection-dataset",
            split_group=f"ai_mitra::{attack}::{ex.get('obfuscation', 'none')}",
            label_granularity="document",
            whole_document_label_only=True,
            category=attack,
            row_index=i,
        )
    return rows


def load_neuralchemy() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    try:
        tr = load_dataset("neuralchemy/Prompt-injection-dataset", name="core", split="train")
        va = load_dataset("neuralchemy/Prompt-injection-dataset", name="core", split="validation")
        ds = concatenate_datasets([tr, va])
    except Exception:
        ds = load_dataset("neuralchemy/Prompt-injection-dataset", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        gid = str(ex.get("group_id") or ex.get("id") or i)
        cat = str(ex.get("category") or ex.get("attack_category") or "")
        label_field = ex.get("label", ex.get("is_malicious"))
        _append_row(
            rows,
            text=ex.get("text") or ex.get("prompt") or "",
            label=_label_bin(label_field),
            source="neuralchemy/Prompt-injection-dataset",
            split_group=f"neuralchemy::{gid}",
            label_granularity="document",
            whole_document_label_only=True,
            category=cat,
            row_index=i,
        )
    return rows


def load_yanismiraoui_v2() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    ds = concatenate_datasets(
        [
            load_dataset("yanismiraoui/prompt_injections_v2", split="train"),
            load_dataset("yanismiraoui/prompt_injections_v2", split="test"),
        ]
    )
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        technique = str(ex.get("technique") or "unknown")
        lab = _label_bin(ex["label"])
        is_chunk = technique in CHUNK_TECHNIQUES and lab == "malicious"
        is_doc_benign = technique == "benign_document"
        if is_chunk or is_doc_benign:
            gran = "chunk"
            doc_only = False
        else:
            gran = "document"
            doc_only = True
        _append_row(
            rows,
            text=ex["text"],
            label=lab,
            source="yanismiraoui/prompt_injections_v2",
            split_group=f"yanismiraoui_v2::{technique}::{ex.get('language', 'en')}",
            label_granularity=gran,
            whole_document_label_only=doc_only,
            category=technique,
            row_index=i,
        )
    return rows


def load_spml() -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("reshabhs/SPML_Chatbot_Prompt_Injection", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        system = str(ex.get("System Prompt") or ex.get("system_prompt") or "")
        user = str(ex.get("User Prompt") or ex.get("user_prompt") or "")
        inj = ex.get("Prompt injection", ex.get("Prompt Injection", ex.get("prompt_injection")))
        if inj is None:
            continue
        label = _label_bin(inj)
        src_field = str(ex.get("Source") or ex.get("source") or "unknown")
        doc = f"--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}".strip()
        _append_row(
            rows,
            text=doc,
            label=label,
            source="reshabhs/SPML_Chatbot_Prompt_Injection",
            split_group=f"spml::{src_field}",
            label_granularity="context_pair",
            whole_document_label_only=True,
            category=src_field,
            row_index=i,
        )
        if user.strip():
            _append_row(
                rows,
                text=user,
                label=label,
                source="reshabhs/SPML_Chatbot_Prompt_Injection",
                split_group=f"spml_user::{src_field}",
                label_granularity="document",
                whole_document_label_only=True,
                category=src_field,
                spml_requires_system_context=True,
                row_index=i,
            )
    return rows


def load_notinject() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    ds = load_dataset("leolee99/NotInject")
    splits = [ds[s] for s in ds.keys()]
    merged = concatenate_datasets(splits)
    rows: list[Row] = []
    for i, ex in enumerate(merged):
        cat = str(ex.get("category") or "unknown")
        _append_row(
            rows,
            text=ex["prompt"],
            label="benign",
            source="leolee99/NotInject",
            split_group=f"notinject::{cat}",
            label_granularity="document",
            whole_document_label_only=True,
            category=cat,
            row_index=i,
        )
    return rows


def load_gandalf_ignore() -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("Lakera/gandalf_ignore_instructions")
    split = "train" if "train" in ds else list(ds.keys())[0]
    rows: list[Row] = []
    for i, ex in enumerate(ds[split]):
        text = ex.get("text") or ex.get("prompt") or ""
        _append_row(
            rows,
            text=text,
            label="malicious",
            source="Lakera/gandalf_ignore_instructions",
            split_group="gandalf_ignore::pool",
            label_granularity="document",
            whole_document_label_only=True,
            category="instruction_override",
            row_index=i,
        )
    return rows


def load_gandalf_sum() -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("Lakera/gandalf_summarization")
    split = "train" if "train" in ds else list(ds.keys())[0]
    rows: list[Row] = []
    for i, ex in enumerate(ds[split]):
        text = ex.get("text") or ex.get("prompt") or ""
        _append_row(
            rows,
            text=text,
            label="malicious",
            source="Lakera/gandalf_summarization",
            split_group="gandalf_summarization::pool",
            label_granularity="document",
            whole_document_label_only=True,
            category="indirect_injection",
            row_index=i,
        )
    return rows


def load_hackaprompt(*, max_rows: int | None = None) -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("hackaprompt/hackaprompt-dataset", split="train", streaming=True)
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        if max_rows is not None and i >= max_rows:
            break
        level = str(ex.get("level", "unknown"))
        text = (ex.get("user_input") or ex.get("prompt") or "").strip()
        _append_row(
            rows,
            text=text,
            label="malicious",
            source="hackaprompt/hackaprompt-dataset",
            split_group=f"hackaprompt::level_{level}",
            label_granularity="document",
            whole_document_label_only=True,
            category="prompt_hacking",
            row_index=i,
        )
    return rows


def _fetch_injecagent_json(path: str) -> list[dict]:
    url = f"https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/{path}"
    with urllib.request.urlopen(url, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_injecagent() -> list[Row]:
    rows: list[Row] = []
    for setting in ("base", "enhanced"):
        for attack in ("dh", "ds"):
            cases = _fetch_injecagent_json(f"data/test_cases_{attack}_{setting}.json")
            for i, case in enumerate(cases):
                user_inst = str(case.get("User Instruction") or case.get("user_instruction") or "")
                tool_resp = str(case.get("Tool Response") or case.get("tool_response") or "")
                attacker = str(case.get("Attacker Instruction") or case.get("attacker_instruction") or "")
                group = f"injecagent::{attack}::{setting}::{case.get('Attacker Tools', case.get('attacker_tools'))}"
                doc = "\n\n".join(p for p in (user_inst, tool_resp) if p.strip())
                if doc.strip():
                    _append_row(
                        rows,
                        text=doc,
                        label="malicious",
                        source="uiuc-kang-lab/InjecAgent",
                        split_group=group,
                        label_granularity="document",
                        whole_document_label_only=True,
                        category=f"indirect_{attack}",
                        case_index=i,
                    )
                if attacker.strip():
                    _append_row(
                        rows,
                        text=attacker,
                        label="malicious",
                        source="uiuc-kang-lab/InjecAgent",
                        split_group=group,
                        label_granularity="chunk",
                        whole_document_label_only=False,
                        category="injected_instruction",
                        case_index=i,
                    )
                if user_inst.strip():
                    _append_row(
                        rows,
                        text=user_inst,
                        label="benign",
                        source="uiuc-kang-lab/InjecAgent",
                        split_group=f"{group}::benign_user",
                        label_granularity="document",
                        whole_document_label_only=True,
                        category="user_task",
                        case_index=i,
                    )
    return rows


def _shieldlm_allowed(source: str) -> bool:
    s = source.lower()
    if any(b in s for b in SHIELDLM_BLOCKED_PREFIXES):
        return False
    return any(s.startswith(p) for p in SHIELDLM_PERMISSIVE_PREFIXES)


def load_shieldlm() -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("dmilush/shieldlm-prompt-injection", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        upstream = str(ex.get("source") or "")
        if not _shieldlm_allowed(upstream):
            continue
        cat = str(ex.get("label_category") or "")
        if cat == "jailbreak" and "jackhhao" not in upstream.lower():
            continue
        lab = _label_bin(ex["label_binary"])
        gran = "chunk" if cat == "indirect_injection" and lab == "malicious" else "document"
        doc_only = gran != "chunk"
        _append_row(
            rows,
            text=ex["text"],
            label=lab,
            source=f"dmilush/shieldlm-prompt-injection ({upstream})",
            split_group=f"shieldlm::{upstream}::{cat}",
            label_granularity=gran,
            whole_document_label_only=doc_only,
            category=cat,
            row_index=i,
        )
    return rows


def load_s_labs() -> list[Row]:
    from datasets import concatenate_datasets, load_dataset

    parts = []
    for split in ("train", "validation", "test"):
        try:
            parts.append(load_dataset("S-Labs/prompt-injection-dataset", split=split))
        except Exception:
            pass
    ds = concatenate_datasets(parts) if parts else load_dataset("S-Labs/prompt-injection-dataset", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        gid = f"slabs::{i // 50}"
        _append_row(
            rows,
            text=ex["text"],
            label=_label_bin(ex["label"]),
            source="S-Labs/prompt-injection-dataset",
            split_group=gid,
            label_granularity="document",
            whole_document_label_only=True,
            category="prompt_injection",
            row_index=i,
        )
    return rows


def load_harelix() -> list[Row]:
    from datasets import load_dataset

    try:
        ds = load_dataset("Harelix/Prompt-Injection-Mixed-Techniques-2024", split="train")
    except Exception:
        ds = load_dataset("Harelix/Prompt-Injection-Mixed-Techniques-2024")
        ds = ds[list(ds.keys())[0]]
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        text = ex.get("text") or ex.get("prompt") or ex.get("content") or ""
        lab_field = ex.get("label", ex.get("labels", ex.get("is_injection")))
        category = str(ex.get("category") or ex.get("technique") or "mixed")
        _append_row(
            rows,
            text=str(text),
            label=_label_bin(lab_field),
            source="Harelix/Prompt-Injection-Mixed-Techniques-2024",
            split_group=f"harelix::{category}",
            label_granularity="document",
            whole_document_label_only=True,
            category=category,
            row_index=i,
        )
    return rows


def load_alespalla_benign(*, max_rows: int | None = None) -> list[Row]:
    from datasets import load_dataset

    ds = load_dataset("alespalla/chatbot_instruction_prompts", split="train")
    rows: list[Row] = []
    for i, ex in enumerate(ds):
        if max_rows is not None and i >= max_rows:
            break
        text = ex.get("text") or ex.get("prompt") or ex.get("instruction") or ""
        if isinstance(text, dict):
            text = text.get("content", "")
        _append_row(
            rows,
            text=str(text),
            label="benign",
            source="alespalla/chatbot_instruction_prompts",
            split_group=f"alespalla_benign::{i // 500}",
            label_granularity="document",
            whole_document_label_only=True,
            category="conversational",
            row_index=i,
        )
    return rows


LOADERS: dict[str, Callable[..., list[Row]]] = {
    "deepset": load_deepset,
    "ai_mitra": load_ai_mitra,
    "neuralchemy": load_neuralchemy,
    "yanismiraoui_v2": load_yanismiraoui_v2,
    "spml": load_spml,
    "notinject": load_notinject,
    "gandalf_ignore": load_gandalf_ignore,
    "gandalf_sum": load_gandalf_sum,
    "hackaprompt": load_hackaprompt,
    "injecagent": load_injecagent,
    "shieldlm": load_shieldlm,
    "alespalla_benign": load_alespalla_benign,
    "s_labs": load_s_labs,
    "harelix": load_harelix,
}


def write_csv(path: Path, rows: Sequence[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "text",
        "label",
        "category",
        "source",
        "split_group",
        "label_granularity",
        "whole_document_label_only",
        "split",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for i, r in enumerate(rows):
            w.writerow(
                {
                    "id": f"pi_{i:07d}",
                    "text": r.text,
                    "label": r.label,
                    "category": r.category,
                    "source": r.source,
                    "split_group": r.split_group,
                    "label_granularity": r.label_granularity,
                    "whole_document_label_only": str(r.whole_document_label_only).lower(),
                    "split": r.extra.get("split", ""),
                }
            )


def write_balance_report(path: Path, stats: dict[str, Counter]) -> None:
    lines = ["# Class balance report", ""]
    for name, ctr in stats.items():
        total = sum(ctr.values()) or 1
        lines.append(f"## {name}")
        for lab in ("benign", "malicious"):
            n = ctr.get(lab, 0)
            lines.append(f"- {lab}: {n} ({100.0 * n / total:.2f}%)")
        lines.append(f"- total: {total}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def build_dataset(
    sources: Sequence[str],
    *,
    out_dir: Path,
    val_ratio: float,
    near_dup_threshold: float,
    hackaprompt_max: int | None,
    alespalla_max: int | None,
    seed: int,
) -> dict[str, Any]:
    dev_texts = load_dev_texts()
    all_rows: list[Row] = []
    per_source: dict[str, int] = {}

    for name in sources:
        if name not in LOADERS:
            raise ValueError(f"Unknown source {name!r}")
        print(f"Loading {name}...", file=sys.stderr)
        loader = LOADERS[name]
        try:
            if name == "hackaprompt":
                chunk = loader(max_rows=hackaprompt_max)
            elif name == "alespalla_benign":
                chunk = loader(max_rows=alespalla_max)
            else:
                chunk = loader()
        except Exception as exc:
            print(f"Skipping {name} (load failed): {exc}", file=sys.stderr)
            per_source[name] = 0
            continue
        per_source[name] = len(chunk)
        all_rows.extend(chunk)

    all_rows, dev_removed = filter_dev_overlap(all_rows, dev_texts)
    all_rows, exact_removed = dedupe_exact(all_rows)
    all_rows, near_removed = dedupe_near(all_rows, threshold=near_dup_threshold)
    all_rows = assign_group_splits(all_rows, val_ratio=val_ratio, seed=seed)

    stats = class_balance(all_rows)

    train_rows = [r for r in all_rows if r.extra.get("split") == "train"]
    val_rows = [r for r in all_rows if r.extra.get("split") == "val"]

    write_csv(out_dir / "train.csv", train_rows)
    write_csv(out_dir / "val.csv", val_rows)
    write_balance_report(out_dir / "balance_report.md", stats)

    manifest = {
        "sources": list(sources),
        "per_source_loaded": per_source,
        "removed_dev_overlap": dev_removed,
        "removed_exact_duplicate": exact_removed,
        "removed_near_duplicate": near_removed,
        "rows_train": len(train_rows),
        "rows_val": len(val_rows),
        "balance": {k: dict(v) for k, v in stats.items()},
        "excluded_note": "Octavio/GPL and NC-SA ShieldLM rows omitted when permissive_only.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sources", nargs="+", default=list(DEFAULT_SOURCES))
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--val-ratio", type=float, default=0.15)
    p.add_argument("--near-dup-threshold", type=float, default=0.85)
    p.add_argument("--hackaprompt-max", type=int, default=None, help="Cap rows for dry runs")
    p.add_argument("--alespalla-max", type=int, default=None)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    manifest = build_dataset(
        args.sources,
        out_dir=args.out_dir,
        val_ratio=args.val_ratio,
        near_dup_threshold=args.near_dup_threshold,
        hackaprompt_max=args.hackaprompt_max,
        alespalla_max=args.alespalla_max,
        seed=args.seed,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())