from pathlib import Path

import cv2
import numpy as np
import pytest

from fazenda_cv.domain import Detection
from fazenda_cv.yolo_folder_evaluation import evaluate_yolo_image_folder, read_yolo_labels


def test_read_yolo_labels_converts_normalized_xywh(tmp_path: Path):
    labels = tmp_path / "frame.txt"
    labels.write_text("0 0.5 0.5 0.25 0.5\n", encoding="utf-8")

    result = read_yolo_labels(labels, 800, 600, 1)

    assert result[0].xyxy == (300, 150, 500, 450)


@pytest.mark.parametrize("row", ["1 0.5 0.5 0.2 0.2", "0 0.5 0.5 2 0.2", "0 0.9 0.5 0.5 0.2"])
def test_read_yolo_labels_rejects_invalid_boxes(tmp_path: Path, row: str):
    labels = tmp_path / "frame.txt"
    labels.write_text(row + "\n", encoding="utf-8")

    with pytest.raises(ValueError):
        read_yolo_labels(labels, 100, 100, 1)


def test_folder_evaluation_scores_detector_boxes_and_hashes_inputs(tmp_path: Path):
    image = tmp_path / "frame.jpg"
    assert cv2.imwrite(str(image), np.zeros((100, 100, 3), dtype=np.uint8))
    image.with_suffix(".txt").write_text("0 0.5 0.5 0.4 0.4\n", encoding="utf-8")

    class Detector:
        def detect(self, _image):
            return [Detection(30, 30, 70, 70, 0.9, 0)]

    result = evaluate_yolo_image_folder(tmp_path, Detector())

    assert result["metrics"]["true_positive"] == 1
    assert result["metrics"]["false_positive"] == 0
    assert result["metrics"]["false_negative"] == 0
    assert result["metrics"]["occupancy_mae"] == 0
    assert set(result["images_sha256"]) == {"frame.jpg"}
