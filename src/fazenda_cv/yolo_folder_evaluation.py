"""Evaluate a cattle detector on images with standard normalized YOLO labels."""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2

from fazenda_cv.detection_benchmark import FrameObservation, score_sequence
from fazenda_cv.mot_boxes import MotBox


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_yolo_labels(path: Path, width: int, height: int, frame: int) -> list[MotBox]:
    """Read one-class YOLO xywh labels and return image-pixel xyxy boxes."""
    boxes = []
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        fields = line.split()
        if len(fields) != 5:
            raise ValueError(f"{path}:{index + 1}: esperado class x_center y_center width height")
        try:
            class_id, x_center, y_center, box_width, box_height = (
                int(fields[0]),
                *(float(value) for value in fields[1:]),
            )
        except ValueError as error:
            raise ValueError(f"{path}:{index + 1}: rótulo não numérico") from error
        if class_id != 0 or any(
            value < 0 or value > 1 for value in (x_center, y_center, box_width, box_height)
        ):
            raise ValueError(f"{path}:{index + 1}: classe ou coordenada YOLO inválida")
        if box_width == 0 or box_height == 0:
            raise ValueError(f"{path}:{index + 1}: caixa vazia")
        x1 = (x_center - box_width / 2) * width
        y1 = (y_center - box_height / 2) * height
        x2 = (x_center + box_width / 2) * width
        y2 = (y_center + box_height / 2) * height
        if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
            raise ValueError(f"{path}:{index + 1}: caixa fora da imagem")
        boxes.append(MotBox(frame, frame * 10000 + index, (x1, y1, x2, y2)))
    return boxes


def evaluate_yolo_image_folder(image_dir: Path, detector) -> dict:
    """Run detector on every image and score boxes at IoU 0.5."""
    extensions = {".jpg", ".jpeg", ".png"}
    image_paths = sorted(path for path in image_dir.iterdir() if path.suffix.lower() in extensions)
    if not image_paths:
        raise ValueError(f"Nenhuma imagem encontrada em {image_dir}")
    observations = []
    image_hashes = {}
    label_hashes = {}
    occupancy_errors = []
    for frame, image_path in enumerate(image_paths, 1):
        label_path = image_path.with_suffix(".txt")
        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError(f"Não foi possível abrir {image_path}")
        if not label_path.is_file():
            raise ValueError(f"Rótulo ausente: {label_path}")
        height, width = image.shape[:2]
        labels = read_yolo_labels(label_path, width, height, frame)
        detections = detector.detect(image)
        observations.append(FrameObservation(frame, labels, detections))
        occupancy_errors.append(len(detections) - len(labels))
        image_hashes[image_path.name] = _digest(image_path)
        label_hashes[label_path.name] = _digest(label_path)

    scored = score_sequence(observations, iou_threshold=0.5)
    metrics = {
        key: scored[key]
        for key in ("true_positive", "false_positive", "false_negative", "precision", "recall")
    }
    metrics.update(
        frame_count=len(observations),
        reference_boxes=sum(len(item.labels) for item in observations),
        predicted_boxes=sum(len(item.detections) for item in observations),
        occupancy_mae=sum(abs(error) for error in occupancy_errors) / len(occupancy_errors),
        occupancy_bias=sum(occupancy_errors) / len(occupancy_errors),
        iou_threshold=0.5,
    )
    return {
        "metrics": metrics,
        "images_sha256": image_hashes,
        "labels_sha256": label_hashes,
    }
