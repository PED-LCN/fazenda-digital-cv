"""Measure per-region count errors from a completed ETH evaluation."""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import cv2

from fazenda_cv.areas import load_areas
from fazenda_cv.domain import Detection
from fazenda_cv.long_evaluation import file_hash
from fazenda_cv.model_qualification import score_frame
from fazenda_cv.occupancy import indices_by_region


def evaluate(database: Path, video: Path, areas: Path, source_id: str) -> dict:
    area = load_areas(areas)[source_id]
    if not area.regions:
        raise ValueError("Configure ao menos uma região para avaliar")
    sums = dict.fromkeys(area.regions, 0)
    absolute = sums.copy()
    totals = {region: dict(tp=0, fp=0, fn=0, exact_with_box_errors=0) for region in area.regions}

    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        metadata = dict(db.execute("SELECT id, spec FROM metadata"))
        frames = db.execute("SELECT count(*) FROM frames").fetchone()[0]
        if 1 not in metadata or 2 not in metadata:
            raise ValueError("A avaliação ainda não verificou o fim do vídeo")
        spec = json.loads(metadata[1])
        if not frames or frames != spec["expected_frames"]:
            raise ValueError("Avaliação não cobre todos os quadros")
        if file_hash(video) != spec["video_sha256"]:
            raise ValueError("Vídeo difere da avaliação registrada")
        capture = cv2.VideoCapture(str(video))
        try:
            size = (
                int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
                int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            )
        finally:
            capture.release()

        for (payload,) in db.execute("SELECT payload FROM frames ORDER BY frame"):
            record = json.loads(payload)
            boxes = [Detection(**box) for box in record["detections"]]
            references = [tuple(label["xyxy"]) for label in record["labels"]]
            predicted = indices_by_region((box.center for box in boxes), area, size)
            expected = indices_by_region(
                (((x1 + x2) / 2, (y1 + y2) / 2) for x1, y1, x2, y2 in references), area, size
            )
            for region, indices in predicted.items():
                score = score_frame(
                    [boxes[i] for i in indices], [references[i] for i in expected[region]]
                )
                counts = totals[region]
                counts["tp"] += score.true_positive
                counts["fp"] += score.false_positive
                counts["fn"] += score.false_negative
                error = len(indices) - len(expected[region])
                counts["exact_with_box_errors"] += error == 0 and score.false_positive > 0
                sums[region] += error
                absolute[region] += abs(error)

    for counts in totals.values():
        tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
        counts["precision"] = tp / (tp + fp) if tp + fp else None
        counts["recall"] = tp / (tp + fn) if tp + fn else None

    return {
        "box_iou_threshold": 0.5,
        "box_metrics": totals,
        "source_id": source_id,
        "frames": frames,
        "video_sha256": spec["video_sha256"],
        "labels_sha256": spec["labels_sha256"],
        "areas_sha256": file_hash(areas),
        "detector": spec["detector"],
        "regions": {
            region: {"mae": absolute[region] / frames, "bias": sums[region] / frames}
            for region in area.regions
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--areas", type=Path, required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.database, args.video, args.areas, args.source_id)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, ensure_ascii=False)
        output.write("\n")


if __name__ == "__main__":
    main()
