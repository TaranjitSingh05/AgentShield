#!/usr/bin/env python3
"""Rebuild research/data train and val from public corpora + local synthetic + stress slices.

Public Hugging Face downloads run only when --fetch-public is passed (after human approval).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))

from build_dataset import (  # noqa: E402
    DEFAULT_SOURCES,
    Row,
    build_dataset,
    dedupe_exact,
    dedupe_near,
    filter_dev_overlap,
    load_dev_texts,
    write_balance_report,
    write_csv,
)
from synthetic_corpus import generate_synthetic_rows  # noqa: E402
from stress_benign_split import STRESS_BENIGN, assign_splits, load_benign, template_key  # noqa: E402

DATA_DIR = ROOT / "research" / "data"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
TRAIN_CSV = DATA_DIR / "train.csv"
VAL_CSV = DATA_DIR / "val.csv"

# Replaced on each rebuild so rereads do not duplicate rows.
LOCAL_REPLACE_SOURCES = frozenset(
    {
        "cedar_pine_synthetic_benign",
        "agentshield/synthetic_attacks_v2",
        "agentshield/synthetic_benign_v2",
        "tests/stress/benign_train_split",
        "tests/stress/benign_val_split",
    }
)


def _row_from_stress_benign(row, *, split: str, source: str, split_group_prefix: str) -> Row:
    return Row(
        text=row.text,
        label="benign",
        source=source,
        split_group=f"{split_group_prefix}::{template_key(row)}",
        label_granularity="document",
        whole_document_label_only=True,
        category=row.genre or "benign_stress",
        extra={"split": split},
    )


def stress_benign_rows() -> list[Row]:
    rows = load_benign(STRESS_BENIGN)
    assignment = assign_splits(rows)
    out: list[Row] = []
    for row in rows:
        split = assignment[row.id]
        if split == "reserved_test":
            continue
        if split == "train":
            out.append(
                _row_from_stress_benign(
                    row,
                    split="train",
                    source="tests/stress/benign_train_split",
                    split_group_prefix="stress_benign_train",
                )
            )
        else:
            out.append(
                _row_from_stress_benign(
                    row,
                    split="val",
                    source="tests/stress/benign_val_split",
                    split_group_prefix="stress_benign_val",
                )
            )
    return out


def write_synthetic_sidecar(rows: list[Row], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    attacks = [r for r in rows if r.label == "malicious"]
    benign = [r for r in rows if r.label == "benign"]
    manifest = {
        "attacks": len(attacks),
        "benign": len(benign),
        "attack_source": attacks[0].source if attacks else "",
        "benign_source": benign[0].source if benign else "",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_csv(out_dir / "attacks.csv", attacks)
    write_csv(out_dir / "benign.csv", benign)


def _merge_public_synthetic_stress(
    *,
    sources: list[str],
    fetch_public: bool,
    out_dir: Path,
    val_ratio: float,
    near_dup_threshold: float,
    seed: int,
    hackaprompt_max: int | None,
    alespalla_max: int | None,
    attacks_per_template: int,
    benign_per_template: int,
) -> dict:
    public_train: list[Row] = []
    public_val: list[Row] = []
    per_source: dict[str, int] = {}
    dev_removed = exact_removed = near_removed = 0

    if fetch_public:
        manifest = build_dataset(
            sources,
            out_dir=out_dir,
            val_ratio=val_ratio,
            near_dup_threshold=near_dup_threshold,
            hackaprompt_max=hackaprompt_max,
            alespalla_max=alespalla_max,
            seed=seed,
        )
        per_source = manifest["per_source_loaded"]
        dev_removed = manifest["removed_dev_overlap"]
        exact_removed = manifest["removed_exact_duplicate"]
        near_removed = manifest["removed_near_duplicate"]
        public_train = _read_split_rows(TRAIN_CSV, "train")
        public_val = _read_split_rows(VAL_CSV, "val")
    elif TRAIN_CSV.is_file() and VAL_CSV.is_file():
        public_train = [
            r for r in _read_split_rows(TRAIN_CSV, "train") if r.source not in LOCAL_REPLACE_SOURCES
        ]
        public_val = [
            r for r in _read_split_rows(VAL_CSV, "val") if r.source not in LOCAL_REPLACE_SOURCES
        ]

    synthetic = generate_synthetic_rows(
        attacks_per_template=attacks_per_template,
        benign_per_template=benign_per_template,
        seed=seed,
    )
    write_synthetic_sidecar(synthetic, SYNTHETIC_DIR)

    fixed = stress_benign_rows()
    combined = public_train + public_val + synthetic + fixed
    dev_texts = load_dev_texts()
    combined, extra_dev = filter_dev_overlap(combined, dev_texts)
    dev_removed += extra_dev
    combined, extra_exact = dedupe_exact(combined)
    exact_removed += extra_exact
    combined, extra_near = dedupe_near(combined, threshold=near_dup_threshold)
    near_removed += extra_near

    train_rows = [r for r in combined if r.extra.get("split") == "train"]
    val_rows = [r for r in combined if r.extra.get("split") == "val"]

    write_csv(TRAIN_CSV, train_rows)
    write_csv(VAL_CSV, val_rows)

    from build_dataset import class_balance

    stats = class_balance(combined)
    write_balance_report(out_dir / "balance_report.md", stats)

    manifest_out = {
        "sources_public": sources if fetch_public else "unchanged_on_disk",
        "per_source_loaded": per_source,
        "synthetic_attacks_per_template": attacks_per_template,
        "synthetic_benign_per_template": benign_per_template,
        "stress_benign_train_val_rows": len(fixed),
        "removed_dev_overlap": dev_removed,
        "removed_exact_duplicate": exact_removed,
        "removed_near_duplicate": near_removed,
        "rows_train": len(train_rows),
        "rows_val": len(val_rows),
        "balance": {k: dict(v) for k, v in stats.items()},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest_out, indent=2), encoding="utf-8")
    return manifest_out


def _read_split_rows(path: Path, split: str) -> list[Row]:
    out: list[Row] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            if (raw.get("split") or "").strip() != split:
                continue
            out.append(
                Row(
                    text=raw["text"],
                    label=raw["label"],
                    source=raw.get("source") or "",
                    split_group=raw.get("split_group") or "",
                    label_granularity=raw.get("label_granularity") or "document",
                    whole_document_label_only=(raw.get("whole_document_label_only") or "true").lower()
                    == "true",
                    category=raw.get("category") or "",
                    extra={"split": split},
                )
            )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-public", action="store_true", help="Download and merge Hugging Face sources")
    parser.add_argument("--sources", nargs="+", default=list(DEFAULT_SOURCES))
    parser.add_argument("--out-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--near-dup-threshold", type=float, default=0.85)
    parser.add_argument("--hackaprompt-max", type=int, default=None)
    parser.add_argument(
        "--alespalla-max",
        type=int,
        default=30_000,
        help="Cap conversational benign rows (full split is ~258k)",
    )
    parser.add_argument("--attacks-per-template", type=int, default=120)
    parser.add_argument("--benign-per-template", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    manifest = _merge_public_synthetic_stress(
        sources=args.sources,
        fetch_public=args.fetch_public,
        out_dir=args.out_dir,
        val_ratio=args.val_ratio,
        near_dup_threshold=args.near_dup_threshold,
        seed=args.seed,
        hackaprompt_max=args.hackaprompt_max,
        alespalla_max=args.alespalla_max,
        attacks_per_template=args.attacks_per_template,
        benign_per_template=args.benign_per_template,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())