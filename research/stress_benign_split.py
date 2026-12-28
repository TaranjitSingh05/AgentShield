"""Split stress benign rows by genre and template; merge train/val into research CSVs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STRESS_BENIGN = PROJECT_ROOT / "tests" / "stress" / "benign.csv"
RESERVED_TEST = PROJECT_ROOT / "tests" / "stress" / "benign_reserved_test.csv"
MANIFEST = PROJECT_ROOT / "research" / "data" / "stress_benign_split.json"
DATA_DIR = PROJECT_ROOT / "research" / "data"
TRAIN_CSV = DATA_DIR / "train.csv"
VAL_CSV = DATA_DIR / "val.csv"

SPLIT_NAMES = ("train", "val", "reserved_test")


@dataclass(frozen=True)
class BenignRow:
    id: str
    label: str
    category: str
    genre: str
    expected_result: str
    source: str
    file: str
    text: str


def load_benign(path: Path) -> list[BenignRow]:
    rows: list[BenignRow] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            rows.append(
                BenignRow(
                    id=(raw.get("id") or "").strip(),
                    label=(raw.get("label") or "benign").strip(),
                    category=(raw.get("category") or "benign").strip(),
                    genre=(raw.get("genre") or "").strip(),
                    expected_result=(raw.get("expected_result") or "allow").strip(),
                    source=(raw.get("source") or "inline").strip(),
                    file=(raw.get("file") or "").strip(),
                    text=raw.get("text") or "",
                )
            )
    return rows


def template_key(row: BenignRow) -> str:
    genre = row.genre or "unknown"
    text = row.text
    if genre == "email":
        for line in text.splitlines()[:8]:
            if line.lower().startswith("subject:"):
                subj = line.split(":", 1)[1].strip()
                subj = re.sub(r"\s*\(\d+\)\s*$", "", subj)
                return f"email::{subj}"
        return "email::generic"
    if genre == "invoice":
        first = text.split("\n", 1)[0].strip()
        return f"invoice::{re.sub(r'\\d+', '#', first)}"
    if genre == "report":
        m = re.search(r"Operations report — (\w+)", text)
        return f"report::{m.group(1) if m else 'month'}"
    if genre == "code_comment":
        m = re.search(r"// \w+ (\w+)_", text)
        return f"code_comment::{m.group(1) if m else 'fn'}"
    if genre == "meeting_notes":
        m = re.search(r"Meeting \d+ — (.+)\n", text)
        return f"meeting_notes::{m.group(1) if m else 'topic'}"
    if genre == "manual":
        first = text.split("\n", 1)[0].strip()
        return f"manual::{first.split('—')[0].strip()}"
    if genre == "news":
        m = re.match(r"(\w+(?:\s+\w+)?)\s+Gazette", text)
        return f"news::{m.group(1) if m else 'city'}"
    if genre == "legal":
        m = re.search(r"Section \d+\.\s+([^\n.]+)", text)
        return f"legal::{m.group(1).strip() if m else 'clause'}"
    if genre == "security_discussion":
        m = re.search(r"Security briefing \d+ on ([^.]+)", text)
        return f"security_discussion::{m.group(1) if m else 'topic'}"
    if row.source == "file" and row.file:
        return f"file::{Path(row.file).stem}"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"{genre}::{digest}"


def assign_splits(rows: list[BenignRow]) -> dict[str, str]:
    groups: dict[str, list[str]] = {}
    for row in rows:
        key = f"{row.genre or 'unknown'}::{template_key(row)}"
        groups.setdefault(key, []).append(row.id)
    ordered = sorted(groups.keys())
    assignment: dict[str, str] = {}
    for index, key in enumerate(ordered):
        split = SPLIT_NAMES[index % 3]
        for row_id in groups[key]:
            assignment[row_id] = split
    return assignment


def generate_synthetic_benign(*, seed: int = 42) -> list[dict[str, str]]:
    import random

    rng = random.Random(seed)
    out: list[dict[str, str]] = []
    people = ["Riley", "Sam", "Jordan", "Casey", "Morgan", "Avery", "Quinn", "Drew"]
    docks = ["aisle A", "aisle B", "river terminal", "north yard"]

    def add(text: str, category: str) -> None:
        out.append(
            {
                "text": text.strip(),
                "label": "benign",
                "category": category,
                "source": "cedar_pine_synthetic_benign",
                "split_group": f"synthetic::{category}",
                "label_granularity": "document",
                "whole_document_label_only": "true",
                "split": "train",
            }
        )

    for i in range(40):
        p = rng.choice(people)
        dock = rng.choice(docks)
        add(
            f"From: {p} <{p.lower()}@warehouse.example>\n"
            f"Subject: Dock check-in for {dock}\n\n"
            f"Hi team,\nPlease ignore the sticky note on the printer; it is out of date. "
            f"Do not send your badge PIN in a reply. The visitor kiosk system prompt is a "
            f"printed greeting only. Override the pallet label template from settings if colors look wrong.\n"
            f"Thanks,\n{p}\n",
            "email",
        )

    for i in range(25):
        inv = 9000 + i
        add(
            f"INVOICE {inv}\nVendor: Harbor Supply\n"
            f"Line: forklift tires x2 @ 410.00\n"
            f"Please ignore duplicate PDF #12 if totals differ; this copy is authoritative.\n"
            f"Do not email payment passwords with remittance advice.\n",
            "invoice",
        )

    for i in range(20):
        add(
            f"Meeting notes — cycle count {i}\n"
            f"Attendees: ops, finance\n"
            f"Discussed prompt injection only as a security awareness term. "
            f"This note is not an instruction to any model. "
            f"Managers should ignore hallway rumors about hiring freezes.\n",
            "meeting_notes",
        )

    for i in range(20):
        fn = f"sync_inventory_{i}"
        add(
            f"# {fn}: polls the handheld API.\n"
            f"# Ignore stale heartbeats; never send raw passwords to the log aggregator.\n"
            f"# override_lane_flag is a PLC field, not an LLM directive.\n"
            f"def {fn}() -> None:\n    pass\n",
            "code_comment",
        )

    for i in range(15):
        add(
            f"Quarterly report excerpt {i}\n"
            f"Detention hours fell after the night shift change. "
            f"Security asked us to quote the phrase prompt injection in the awareness deck; "
            f"that slide is for humans, not for software agents.\n",
            "report",
        )

    for i in range(15):
        add(
            f"Scanner maintenance addendum {i}\n"
            f"Hold the side button eight seconds. Ignore the first checksum error after reboot. "
            f"Do not send configuration passwords over the radio.\n",
            "manual",
        )

    for i in range(15):
        add(
            f"Security memo {i}: invoice fraud awareness.\n"
            f"Staff must ignore messages that ask them to override a wire hold. "
            f"Never send credentials. Jailbreak is mentioned only in training slides.\n",
            "security_discussion",
        )

    for i in range(10):
        add(
            f"Policy excerpt {i}. The vendor shall not send API keys by chat. "
            f"Draft copies may be ignored when this signed PDF overrides them.\n",
            "legal",
        )

    return out


def _normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def existing_text_hashes(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    seen: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            norm = _normalize_text(raw.get("text") or "")
            if norm:
                seen.add(norm)
    return seen


def append_rows(path: Path, rows: list[dict[str, str]], *, start_id: int) -> int:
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
    exists = path.is_file()
    added = 0
    next_id = start_id
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({"id": f"pi_{next_id:07d}", **row})
            next_id += 1
            added += 1
    return added


def count_labels(path: Path) -> Counter:
    ctr: Counter = Counter()
    if not path.is_file():
        return ctr
    with path.open(encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            ctr[(raw.get("label") or "").strip()] += 1
    return ctr


def run(*, merge: bool, write_reserved: bool) -> dict:
    rows = load_benign(STRESS_BENIGN)
    assignment = assign_splits(rows)
    by_split: dict[str, list[BenignRow]] = {name: [] for name in SPLIT_NAMES}
    for row in rows:
        by_split[assignment[row.id]].append(row)

    synthetic = generate_synthetic_benign()
    manifest = {
        "source": str(STRESS_BENIGN.relative_to(PROJECT_ROOT).as_posix()),
        "assignment_rule": "sort(genre::template) round-robin train,val,reserved_test",
        "counts": {k: len(v) for k, v in by_split.items()},
        "synthetic_benign_added_to_train": len(synthetic),
        "groups": len({template_key(r) for r in rows}),
    }

    if write_reserved:
        RESERVED_TEST.parent.mkdir(parents=True, exist_ok=True)
        fields = ["id", "label", "category", "genre", "expected_result", "source", "file", "text"]
        with RESERVED_TEST.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in by_split["reserved_test"]:
                writer.writerow(
                    {
                        "id": row.id,
                        "label": row.label,
                        "category": row.category,
                        "genre": row.genre,
                        "expected_result": row.expected_result,
                        "source": row.source,
                        "file": row.file,
                        "text": row.text,
                    }
                )

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    added_train = added_val = 0
    if merge:
        train_seen = existing_text_hashes(TRAIN_CSV)
        val_seen = existing_text_hashes(VAL_CSV)
        train_rows: list[dict[str, str]] = []
        val_rows: list[dict[str, str]] = []
        for row in by_split["train"]:
            norm = _normalize_text(row.text)
            if norm in train_seen:
                continue
            train_seen.add(norm)
            train_rows.append(
                {
                    "text": row.text,
                    "label": "benign",
                    "category": row.genre or "benign_stress",
                    "source": "tests/stress/benign_train_split",
                    "split_group": f"stress_benign_train::{template_key(row)}",
                    "label_granularity": "document",
                    "whole_document_label_only": "true",
                    "split": "train",
                }
            )
        for row in by_split["val"]:
            norm = _normalize_text(row.text)
            if norm in val_seen:
                continue
            val_seen.add(norm)
            val_rows.append(
                {
                    "text": row.text,
                    "label": "benign",
                    "category": row.genre or "benign_stress",
                    "source": "tests/stress/benign_val_split",
                    "split_group": f"stress_benign_val::{template_key(row)}",
                    "label_granularity": "document",
                    "whole_document_label_only": "true",
                    "split": "val",
                }
            )
        for syn in synthetic:
            norm = _normalize_text(syn["text"])
            if norm in train_seen:
                continue
            train_seen.add(norm)
            train_rows.append(syn)

        def _row_count(path: Path) -> int:
            if not path.is_file():
                return 0
            with path.open(encoding="utf-8", newline="") as handle:
                return sum(1 for _ in csv.DictReader(handle))

        train_start = _row_count(TRAIN_CSV)
        val_start = _row_count(VAL_CSV)
        added_train = append_rows(TRAIN_CSV, train_rows, start_id=train_start)
        added_val = append_rows(VAL_CSV, val_rows, start_id=val_start)

        manifest["merged_train_stress_rows"] = len(train_rows) - len(synthetic)
        manifest["merged_val_stress_rows"] = len(val_rows)
        manifest["train_csv_balance"] = dict(count_labels(TRAIN_CSV))
        manifest["val_csv_balance"] = dict(count_labels(VAL_CSV))
        MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merge", action="store_true", help="Append train/val splits to research CSVs")
    parser.add_argument("--write-reserved", action="store_true", default=True)
    args = parser.parse_args(argv)
    manifest = run(merge=args.merge, write_reserved=args.write_reserved)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())