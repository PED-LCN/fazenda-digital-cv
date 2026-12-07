import hashlib

import pytest

from fazenda_cv.domain import Detection
from fazenda_cv.model_qualification import load_model_card, score_frame


def test_load_model_card_verifies_hash_and_classes(tmp_path):
    model = tmp_path / "weights.onnx"
    model.write_bytes(b"synthetic model bytes")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    card = tmp_path / "model.toml"
    card.write_text(
        f'path = "weights.onnx"\nsource_url = "https://example.org/model"\n'
        f'license = "Apache-2.0"\nsha256 = "{digest}"\ninput_size = 416\n'
        'cattle_class_id = 1\nclass_names = ["other", "cow"]\n',
        encoding="utf-8",
    )
    loaded = load_model_card(card)
    assert loaded.backend == "yolox"
    assert loaded.sha256 == digest
    assert loaded.cattle_class_id == 1
    model.write_bytes(b"changed")
    with pytest.raises(ValueError, match="SHA-256"):
        load_model_card(card)


def test_rtdetr_card_checks_weights_and_both_runtime_configs(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    names = ["model.safetensors", "config.json", "preprocessor_config.json"]
    digest = hashlib.sha256(b"test").hexdigest()
    for name in names:
        (bundle / name).write_bytes(b"test")
    card = tmp_path / "model.toml"
    card.write_text(
        'backend = "rtdetr"\npath = "bundle"\nsource_url = "https://example.org/model"\n'
        f'license = "Apache-2.0"\nsha256 = "{digest}"\ninput_size = 640\n'
        'cattle_class_id = 0\nclass_names = ["cow"]\n'
        "[config_hashes]\n"
        f'"config.json" = "{digest}"\n"preprocessor_config.json" = "{digest}"\n',
        encoding="utf-8",
    )
    assert load_model_card(card).backend == "rtdetr"
    for name in names:
        (bundle / name).write_bytes(b"changed")
        with pytest.raises(ValueError, match="SHA-256"):
            load_model_card(card)
        (bundle / name).write_bytes(b"test")


def test_model_card_supplies_default_confidence_threshold(tmp_path):
    model = tmp_path / "weights.pt"
    model.write_bytes(b"trained bovine weights")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    card = tmp_path / "model.toml"
    card.write_text(
        'backend = "mootrack360"\npath = "weights.pt"\n'
        'source_url = "https://example.org/model"\nlicense = "CC BY-NC-SA 4.0"\n'
        f'sha256 = "{digest}"\ninput_size = 800\n'
        'cattle_class_id = 0\nclass_names = ["cow/lying", "cow/standing"]\n'
        "confidence_threshold = 0.25\n",
        encoding="utf-8",
    )
    loaded = load_model_card(card)
    assert loaded.confidence_threshold == 0.25
    assert loaded.nms_iou_threshold == 0.45
    assert loaded.max_detections == 300
    card.write_text(card.read_text().replace("0.25", "1.1"), encoding="utf-8")
    with pytest.raises(ValueError, match="Formato de entrada"):
        load_model_card(card)


def test_model_card_reads_published_mootrack_inference_and_tracker_parameters(tmp_path):
    model = tmp_path / "weights.pt"
    model.write_bytes(b"trained bovine weights")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    card = tmp_path / "model.toml"
    card.write_text(
        'backend = "mootrack360"\npath = "weights.pt"\n'
        'source_url = "https://example.org/model"\nlicense = "CC BY-NC-SA 4.0"\n'
        f'sha256 = "{digest}"\ninput_size = 800\n'
        'cattle_class_id = 0\nclass_names = ["cow/lying", "cow/standing"]\n'
        "confidence_threshold = 0.25\nnms_iou_threshold = 0.7\nmax_detections = 100\n"
        "tracker_activation_threshold = 0.45\ntracker_lost_buffer = 100\n"
        "tracker_matching_threshold = 0.8\ntracker_frame_rate = 10\n",
        encoding="utf-8",
    )
    loaded = load_model_card(card)
    assert loaded.nms_iou_threshold == 0.7
    assert loaded.max_detections == 100
    assert loaded.tracker_activation_threshold == 0.45
    assert loaded.tracker_lost_buffer == 100
    assert loaded.tracker_matching_threshold == 0.8
    assert loaded.tracker_frame_rate == 10


def test_score_frame_counts_matches_duplicates_and_misses():
    boxes = [(0, 0, 10, 10), (30, 0, 40, 10)]
    detections = [
        Detection(0, 0, 10, 10, 0.9, 19),
        Detection(0, 0, 10, 10, 0.7, 19),
    ]
    score = score_frame(detections, boxes)
    assert (score.true_positive, score.false_positive, score.false_negative) == (1, 1, 1)
    assert score.precision == 0.5
    assert score.recall == 0.5


def test_score_frame_rejects_invalid_threshold():
    with pytest.raises(ValueError, match="iou_threshold"):
        score_frame([], [], iou_threshold=0)
