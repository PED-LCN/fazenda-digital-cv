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
