"""Score a saved observation JSONL against frame-aligned MOT ground truth."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fazenda_cv.mot_observation_evaluation import evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("ground_truth", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--coordinate-scale", type=float, required=True)
    args = parser.parse_args()
    if args.coordinate_scale <= 0:
        parser.error("coordinate-scale deve ser positivo")
    result = evaluate(args.observations, args.ground_truth, args.coordinate_scale)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
