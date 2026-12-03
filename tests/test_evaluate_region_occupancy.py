import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock

import cv2
import pytest

from fazenda_cv.domain import Detection
from fazenda_cv.long_evaluation import file_hash


def test_regional_error_and_bias_use_identical_geometry_for_boxes(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from evaluate_region_occupancy import evaluate

    capture = Mock()
    capture.get.return_value = 100
    monkeypatch.setattr(cv2, "VideoCapture", lambda path: capture)
    video = tmp_path / "video.mp4"
    video.write_bytes(b"fixture")
    database = tmp_path / "run.sqlite3"
    areas = tmp_path / "regions.json"
    left = [[0, 0], [0.5, 0], [0.5, 1], [0, 1]]
    right = [[0.5, 0], [1, 0], [1, 1], [0.5, 1]]
    areas.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "source_id": "cam",
                        "authorized_area": left,
                        "regions": [
                            {"region_id": "left", "polygon": left},
                            {"region_id": "right", "polygon": right},
                        ],
                    }
                ]
            }
        )
    )
    spec = {
        "expected_frames": 2,
        "video_sha256": file_hash(video),
        "labels_sha256": "gt",
        "detector": "fixture",
    }
    detection = asdict(Detection(55, 0, 75, 20, 0.9, 0))
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE metadata(id INTEGER PRIMARY KEY, spec TEXT)")
        db.execute("CREATE TABLE frames(frame INTEGER PRIMARY KEY, payload TEXT)")
        db.execute("INSERT INTO metadata VALUES (1, ?)", (json.dumps(spec),))
        db.executemany(
            "INSERT INTO frames VALUES (?, ?)",
            [
                (1, json.dumps({"labels": [{"xyxy": [10, 0, 30, 20]}], "detections": [detection]})),
                (2, json.dumps({"labels": [{"xyxy": [40, 0, 60, 20]}], "detections": []})),
            ],
        )
    with pytest.raises(ValueError, match="fim do vídeo"):
        evaluate(database, video, areas, "cam")
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("INSERT INTO metadata VALUES (2, 'EOF verified')")
    report = evaluate(database, video, areas, "cam")
    assert report["regions"] == {
        "left": {"mae": 1.0, "bias": -1.0},
        "right": {"mae": 1.0, "bias": 0.0},
    }
    assert report["box_metrics"]["left"] == {
        "tp": 0,
        "fp": 0,
        "fn": 2,
        "exact_with_box_errors": 0,
        "precision": None,
        "recall": 0.0,
    }
    # Two duplicate predictions for the first animal leave the second animal unpaired.
    duplicates = [asdict(Detection(2, 2, 12, 12, conf, 0)) for conf in (0.8, 0.9)]
    payload = {
        "labels": [{"xyxy": [2, 2, 12, 12]}, {"xyxy": [25, 40, 35, 50]}],
        "detections": duplicates,
    }
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("UPDATE frames SET payload=? WHERE frame=1", (json.dumps(payload),))
    report = evaluate(database, video, areas, "cam")
    assert report["regions"]["left"] == {"mae": 0.5, "bias": -0.5}
    assert report["box_metrics"]["left"] == {
        "tp": 1,
        "fp": 1,
        "fn": 2,
        "exact_with_box_errors": 1,
        "precision": 0.5,
        "recall": 1 / 3,
    }


def test_one_prediction_can_match_only_one_touching_cow():
    from fazenda_cv.model_qualification import match_boxes

    group = Detection(0, 0, 20, 10, 0.95, 0)
    cows = [(0, 0, 10, 10), (10, 0, 20, 10)]
    pairs = match_boxes([group], cows)
    assert len(pairs) == 1
    assert pairs[0][0] == 0 and pairs[0][2] == 0.5
    with pytest.raises(ValueError, match="iou_threshold"):
        match_boxes([], [], iou_threshold=0)
