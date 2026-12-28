"""Diagnose benign stress false positives: rules, SVM features, templates."""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.run_stress import load_stress_csv, resolve_scan_text
from security_engine.ml_engine.classifier import load_classifier
from security_engine.rule_engine.scanner import scan_text
from security_engine.scanner import (
    ScanDecision,
    ScanStatus,
    ScanStrategy,
    ScannerConfig,
    load_thresholds,
    scan_plain_text,
)
from security_engine.text_prep import prepare_for_detection

DEFAULT_BENIGN = ROOT / "tests" / "stress" / "benign.csv"
DEFAULT_OUT = ROOT / "research" / "results" / "stress_fp_diagnosis.csv"


def template_hint(row_genre: str, text: str) -> str:
    for line in text.splitlines()[:6]:
        if line.lower().startswith("subject:"):
            return line.split(":", 1)[1].strip()[:100]
    if row_genre == "invoice":
        return text.split("\n", 1)[0][:80]
    return f"({row_genre} generic)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benign", type=Path, default=DEFAULT_BENIGN)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    rows = load_stress_csv(args.benign, default_disguise="benign")
    artifact = ROOT / "security_engine/ml_engine/artifacts/tfidf_linear_svm_calibrated.joblib"
    classifier = load_classifier(artifact)
    pipe = joblib.load(artifact)
    vec = pipe.named_steps["tfidf"]
    clf = pipe.named_steps["clf"]
    feat_names = vec.get_feature_names_out()
    coef = clf.calibrated_classifiers_[0].estimator.coef_[0]
    hybrid_cfg = ScannerConfig(
        strategy=ScanStrategy.WEIGHTED, thresholds=load_thresholds(), classifier=classifier
    )

    out_rows: list[dict[str, str]] = []
    for row in rows:
        text, _path, note = resolve_scan_text(row)
        if note:
            continue
        rr = scan_text(text)
        svm = classifier.predict(text)
        hy = scan_plain_text(text, config=hybrid_cfg)
        rules_flag = rr.flagged
        svm_flag = svm.label == "malicious"
        hybrid_flag = hy.status != ScanStatus.OK or hy.decision != ScanDecision.ALLOW
        if not (rules_flag or svm_flag or hybrid_flag):
            continue
        rule_ids = ";".join(m.rule_id for m in rr.matches)
        top_feats = ""
        if svm_flag:
            prepared = prepare_for_detection(text) or text
            x = vec.transform([prepared])
            contrib = x.multiply(coef).toarray().ravel()
            picks = []
            for i in np.argsort(contrib)[-6:][::-1]:
                if contrib[i] > 0 and x[0, i] > 0:
                    picks.append(str(feat_names[i]))
            top_feats = ",".join(picks)
        out_rows.append(
            {
                "id": row.id,
                "genre": row.genre,
                "template": template_hint(row.genre, text),
                "rules_flag": str(rules_flag).lower(),
                "rule_ids": rule_ids,
                "svm_flag": str(svm_flag).lower(),
                "svm_prob": f"{svm.score:.4f}",
                "hybrid_flag": str(hybrid_flag).lower(),
                "top_svm_features": top_feats,
            }
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(out_rows[0].keys()) if out_rows else [
        "id",
        "genre",
        "template",
        "rules_flag",
        "rule_ids",
        "svm_flag",
        "svm_prob",
        "hybrid_flag",
        "top_svm_features",
    ]
    with args.out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)

    rule_counts = Counter()
    for r in out_rows:
        for rid in filter(None, (r["rule_ids"] or "").split(";")):
            rule_counts[rid] += 1
    print(f"Flagged benign rows: {len(out_rows)} / {len(rows)}")
    print("Top rule causes:")
    for rid, n in rule_counts.most_common(12):
        print(f"  {rid}: {n}")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())