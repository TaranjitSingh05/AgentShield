"""Re-tune hybrid thresholds and strategy on validation data only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from security_engine.ml_engine.artifact_identity import ensure_production_svm_fingerprint_in_meta
from security_engine.ml_engine.classifier import load_classifier
from security_engine.rule_engine.scanner import clear_pattern_cache
from security_engine.scanner import (
    DEFAULT_ML_ARTIFACT,
    DEFAULT_THRESHOLDS_PATH,
    select_hybrid_operating_point,
    write_thresholds,
)

DEFAULT_VAL = ROOT / "research" / "data" / "val.csv"
DEFAULT_REPORT = ROOT / "research" / "outputs" / "hybrid_strategy_val.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--val", type=Path, default=DEFAULT_VAL)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS_PATH)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--max-benign-fpr", type=float, default=0.10)
    args = parser.parse_args(argv)

    clear_pattern_cache()
    artifact_fingerprint = ensure_production_svm_fingerprint_in_meta(DEFAULT_ML_ARTIFACT)
    classifier = load_classifier(DEFAULT_ML_ARTIFACT)
    strategy, thresholds, candidates = select_hybrid_operating_point(
        args.val,
        classifier=classifier,
        max_benign_fpr=args.max_benign_fpr,
    )
    write_thresholds(
        thresholds,
        args.thresholds,
        tuned_on=str(args.val.relative_to(ROOT).as_posix()),
        hybrid_strategy=strategy,
        ml_artifact_fingerprint_sha256=artifact_fingerprint,
    )

    payload_fingerprint = artifact_fingerprint

    payload = {
        "ml_artifact_fingerprint_sha256": payload_fingerprint,
        "chosen_strategy": strategy.value,
        "max_benign_fpr_cap": args.max_benign_fpr,
        "candidates": [m.as_dict() for m in candidates],
        "thresholds": {
            "weighted_flag_min": thresholds.weighted_flag_min,
            "weighted_block_min": thresholds.weighted_block_min,
            "ml_moderate_min": thresholds.ml_moderate_min,
            "ml_high_min": thresholds.ml_high_min,
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())