"""Score saved detector observations against frame-aligned MOT ground truth."""

from __future__ import annotations

import hashlib
import json
from math import isfinite
from pathlib import Path

from fazenda_cv.detection_benchmark import FrameObservation, score_sequence
from fazenda_cv.domain import Detection
from fazenda_cv.mot_boxes import read_mot_boxes


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def evaluate(observations_path: Path, ground_truth_path: Path, coordinate_scale: float) -> dict:
    if not isfinite(coordinate_scale) or coordinate_scale <= 0:
        raise ValueError("coordinate_scale deve ser positivo e finito")
    rows = [json.loads(line) for line in observations_path.read_text(encoding="utf-8").splitlines()]
    frame_numbers = [row.get("frame") for row in rows]
    if (
        not rows
        or any(not isinstance(frame, int) or frame < 1 for frame in frame_numbers)
        or frame_numbers != sorted(set(frame_numbers))
    ):
        raise ValueError("Observações devem ter números de quadro positivos e crescentes")
    if any(not isinstance(row.get("detections"), list) for row in rows):
        raise ValueError("Cada observação deve conter uma lista detections")
    with ground_truth_path.open(encoding="utf-8") as source:
        labels = read_mot_boxes(
            source, coordinate_scale=coordinate_scale, last_frame=frame_numbers[-1]
        )
    frames = [
        FrameObservation(
            row["frame"],
            labels.get(row["frame"], []),
            [Detection(**detection) for detection in row["detections"]],
        )
        for row in rows
    ]
    metrics = score_sequence(frames, iou_threshold=0.5)
    errors = [len(frame.detections) - len(frame.labels) for frame in frames]
    metrics.update(
        frame_count=len(frames),
        reference_boxes=sum(len(frame.labels) for frame in frames),
        predicted_boxes=sum(len(frame.detections) for frame in frames),
        occupancy_mae=sum(abs(error) for error in errors) / len(errors),
        occupancy_bias=sum(errors) / len(errors),
        coordinate_scale=coordinate_scale,
        iou_threshold=0.5,
    )
    return {
        "observations_sha256": _digest(observations_path),
        "ground_truth_sha256": _digest(ground_truth_path),
        "metrics": metrics,
    }
