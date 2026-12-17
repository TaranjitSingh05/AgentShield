"""Train TF-IDF baselines on research/data and print validation metrics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from security_engine.ml_engine.training import DEFAULT_RANDOM_SEED, train_and_evaluate

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_DATA = _PROJECT_ROOT / "research" / "data"
_DEFAULT_ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
_DEFAULT_REPORT = _PROJECT_ROOT / "research" / "outputs" / "baseline_val_metrics.json"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train TF-IDF baselines and optionally evaluate a pretrained transformer."
    )
    parser.add_argument("--train", type=Path, default=_DEFAULT_DATA / "train.csv")
    parser.add_argument("--val", type=Path, default=_DEFAULT_DATA / "val.csv")
    parser.add_argument("--artifacts", type=Path, default=_DEFAULT_ARTIFACTS)
    parser.add_argument("--report", type=Path, default=_DEFAULT_REPORT)
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
    parser.add_argument(
        "--pretrained",
        action="store_true",
        help="Download the small DistilBERT prompt-injection model and score validation data.",
    )
    args = parser.parse_args()

    results = train_and_evaluate(
        args.train,
        args.val,
        args.artifacts,
        random_seed=args.seed,
        include_pretrained=args.pretrained,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"Random seed: {results['random_seed']}")
    print(f"Artifacts: {args.artifacts}")
    print(f"Report: {args.report}\n")
    for name, info in results["models"].items():
        m = info["val_metrics"]
        print(name)
        print(f"  precision:            {m['precision']:.4f}")
        print(f"  recall:               {m['recall']:.4f}")
        print(f"  f1:                   {m['f1']:.4f}")
        print(f"  false_positive_rate:  {m['false_positive_rate']:.4f}")
        print()


if __name__ == "__main__":
    main()