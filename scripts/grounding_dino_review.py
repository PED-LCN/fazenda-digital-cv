"""Create local cattle box suggestions and summarize manual review effort."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from math import isfinite
from pathlib import Path

import cv2

from fazenda_cv.alternate_detection import cattle_boxes
from fazenda_cv.long_evaluation import file_hash, write_json

REVIEW_FIELDS = ("frame", "suggested", "accepted", "corrected", "discarded", "added", "seconds")


def suggest(model_path: Path, images: list[Path], out: Path) -> None:
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    torch.set_num_threads(4)
    processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(
        model_path, local_files_only=True, use_safetensors=True
    ).eval()
    out.mkdir(parents=True, exist_ok=False)
    records = []
    for number, path in enumerate(images, start=1):
        image = cv2.imread(str(path))
        if image is None:
            raise OSError(f"Imagem indisponível: {path}")
        height, width = image.shape[:2]
        inputs = processor(
            images=cv2.cvtColor(image, cv2.COLOR_BGR2RGB), text="cow.", return_tensors="pt"
        )
        with torch.inference_mode():
            result = processor.post_process_grounded_object_detection(
                model(**inputs),
                input_ids=inputs["input_ids"],
                threshold=0.30,
                text_threshold=0.25,
                target_sizes=[(height, width)],
            )[0]
        boxes = result["boxes"].tolist()
        detections = cattle_boxes(
            image, boxes, result["scores"].tolist(), [0] * len(boxes), 0, 0.30
        )
        overlay = f"frame-{number:06d}.jpg"
        for box in detections:
            cv2.rectangle(
                image,
                (round(box.x1), round(box.y1)),
                (round(box.x2), round(box.y2)),
                (0, 165, 255),
                3,
            )
        if not cv2.imwrite(str(out / overlay), image):
            raise OSError(f"Falha ao gravar {overlay}")
        records.append(
            {
                "frame": overlay,
                "image": str(path.resolve()),
                "image_sha256": file_hash(path),
                "boxes": [asdict(box) for box in detections],
            }
        )
    weights = sorted(model_path.glob("*.safetensors"))
    write_json(
        out / "suggestions.json",
        {
            "kind": "unreviewed_suggestions",
            "prompt": "cow.",
            "box_threshold": 0.30,
            "text_threshold": 0.25,
            "weights_sha256": {path.name: file_hash(path) for path in weights},
            "frames": records,
        },
    )
    with (out / "review.csv").open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        writer.writerows({"frame": row["frame"], "suggested": len(row["boxes"])} for row in records)


def review_stats(suggestions: Path, review: Path) -> dict:
    proposals = json.loads(suggestions.read_text())["frames"]
    expected = {item["frame"]: len(item["boxes"]) for item in proposals}
    totals = dict.fromkeys(("accepted", "corrected", "discarded", "added"), 0)
    frames = set()
    seconds = 0.0
    with review.open(newline="", encoding="utf-8") as file:
        for record in csv.DictReader(file):
            frame = record["frame"]
            if frame not in expected or frame in frames:
                raise ValueError(f"Quadro desconhecido ou repetido na revisão: {frame}")
            counts = {key: int(record[key]) for key in totals}
            handled = counts["accepted"] + counts["corrected"] + counts["discarded"]
            elapsed = float(record["seconds"])
            if (
                min(counts.values()) < 0
                or handled != expected[frame]
                or not isfinite(elapsed)
                or elapsed < 0
            ):
                raise ValueError(f"Contagens ou tempo de revisão inválidos: {frame}")
            for key, count in counts.items():
                totals[key] += count
            seconds += elapsed
            frames.add(frame)
    if not frames or frames != expected.keys():
        raise ValueError("Revise todos os quadros antes de publicar a média")
    return {
        "frames": len(frames),
        **totals,
        "total_seconds": seconds,
        "mean_seconds_per_frame": seconds / len(frames),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser("suggest")
    create.add_argument("--model", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("images", nargs="+", type=Path)
    summary = actions.add_parser("summarize")
    summary.add_argument("--suggestions", type=Path, required=True)
    summary.add_argument("--review", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "suggest":
        suggest(args.model, args.images, args.output)
    else:
        print(json.dumps(review_stats(args.suggestions, args.review), indent=2))


if __name__ == "__main__":
    main()
