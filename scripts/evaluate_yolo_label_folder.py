"""Evaluate a frozen MooTrack360 detector on a folder of YOLO-labeled images."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fazenda_cv.alternate_detection import RTDetrCattleDetector, UltralyticsCattleDetector
from fazenda_cv.model_qualification import load_model_card
from fazenda_cv.yolo_folder_evaluation import evaluate_yolo_image_folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_dir", type=Path)
    parser.add_argument("model_card", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu-threads", type=int, default=2)
    args = parser.parse_args()
    if args.cpu_threads < 1:
        parser.error("cpu-threads deve ser positivo")
    card = load_model_card(args.model_card)
    if card.backend == "mootrack360":
        detector = UltralyticsCattleDetector(
            card.path,
            card.sha256,
            card.input_size,
            card.confidence_threshold,
            args.cpu_threads,
            mootrack_classes=card.class_names,
            nms_iou=card.nms_iou_threshold,
            max_detections=card.max_detections,
        )
    elif card.backend == "rtdetr":
        detector = RTDetrCattleDetector(
            card.path,
            card.sha256,
            card.confidence_threshold,
            args.cpu_threads,
            expected_size=card.input_size,
            expected_class=card.cattle_class_id,
            expected_names=card.class_names,
            suppress_duplicates=True,
        )
    else:
        parser.error(f"Backend não suportado: {card.backend}")
    result = evaluate_yolo_image_folder(args.image_dir, detector)
    result["model"] = {
        "backend": card.backend,
        "sha256": card.sha256,
        "confidence_threshold": card.confidence_threshold,
        "input_size": card.input_size,
        "license": card.license,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
