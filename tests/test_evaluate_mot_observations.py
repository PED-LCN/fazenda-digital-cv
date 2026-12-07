import json

import pytest

from fazenda_cv.mot_observation_evaluation import evaluate


def test_evaluates_saved_boxes_and_occupancy_against_mot(tmp_path):
    observations = tmp_path / "observations.jsonl"
    observations.write_text(
        json.dumps(
            {
                "frame": 1,
                "detections": [
                    {"x1": 10, "y1": 10, "x2": 20, "y2": 20, "confidence": 0.9, "class_id": 0},
                    {"x1": 30, "y1": 30, "x2": 40, "y2": 40, "confidence": 0.8, "class_id": 0},
                ],
            }
        )
        + "\n"
        + json.dumps({"frame": 2, "detections": []})
        + "\n",
        encoding="utf-8",
    )
    ground_truth = tmp_path / "gt.txt"
    ground_truth.write_text("1,17,10,10,10,10,1,-1,-1,-1\n2,17,10,10,10,10,1,-1,-1,-1\n")

    result = evaluate(observations, ground_truth, 1)

    metrics = result["metrics"]
    assert (metrics["true_positive"], metrics["false_positive"], metrics["false_negative"]) == (
        1,
        1,
        1,
    )
    assert metrics["occupancy_mae"] == 1
    assert metrics["occupancy_bias"] == 0
    assert len(result["observations_sha256"]) == 64


def test_accepts_sparse_observations_aligned_to_original_frame_numbers(tmp_path):
    observations = tmp_path / "observations.jsonl"
    observations.write_text('{"frame":1,"detections":[]}\n{"frame":3,"detections":[]}\n')
    ground_truth = tmp_path / "gt.txt"
    ground_truth.write_text("1,1,10,10,10,10,1,-1,-1,-1\n3,1,10,10,10,10,1,-1,-1,-1\n")
    result = evaluate(observations, ground_truth, 1)
    assert result["metrics"]["frame_count"] == 2
    assert result["metrics"]["false_negative"] == 2


@pytest.mark.parametrize("frames", ["0", "2,1", "1,1"])
def test_rejects_invalid_saved_frame_numbers(tmp_path, frames):
    observations = tmp_path / "observations.jsonl"
    observations.write_text(
        "".join(f'{{"frame":{frame},"detections":[]}}\n' for frame in frames.split(","))
    )
    ground_truth = tmp_path / "gt.txt"
    ground_truth.write_text("")
    with pytest.raises(ValueError, match="positivos e crescentes"):
        evaluate(observations, ground_truth, 1)
