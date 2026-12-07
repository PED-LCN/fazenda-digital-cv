"""Provenance and box-level measurements for a real cattle detector."""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from fazenda_cv.domain import Detection

RTDETR_CONFIG_FILES = ("config.json", "preprocessor_config.json")


@dataclass(frozen=True, slots=True)
class ModelCard:
    path: Path
    source_url: str
    license: str
    sha256: str
    input_size: int
    cattle_class_id: int
    class_names: tuple[str, ...]
    backend: str = "yolox"
    confidence_threshold: float = 0.35
    nms_iou_threshold: float = 0.45
    max_detections: int = 300
    tracker_activation_threshold: float = 0.25
    tracker_lost_buffer: int = 30
    tracker_matching_threshold: float = 0.8
    tracker_frame_rate: int = 30


def load_model_card(path: str | Path) -> ModelCard:
    """Verify the local detector files before handing them to an inference runtime."""
    card_path = Path(path)
    with card_path.open("rb") as file:
        data = tomllib.load(file)
    fields = {
        "path",
        "source_url",
        "license",
        "sha256",
        "input_size",
        "cattle_class_id",
        "class_names",
    }
    backend = data.get("backend", "yolox")
    if backend not in ("yolox", "rtdetr", "mootrack360"):
        raise ValueError("Backend de detecção desconhecido")
    if "backend" in data:
        fields.add("backend")
    if "confidence_threshold" in data:
        fields.add("confidence_threshold")
    optional_parameters = {
        "nms_iou_threshold",
        "max_detections",
        "tracker_activation_threshold",
        "tracker_lost_buffer",
        "tracker_matching_threshold",
        "tracker_frame_rate",
    }
    fields.update(optional_parameters & data.keys())
    if backend == "rtdetr":
        fields.add("config_hashes")
    if set(data) != fields:
        raise ValueError("Model card exige path, origem, licença, hash, entrada e classes")
    model_path = (card_path.parent / data["path"]).resolve()
    url = urlparse(data["source_url"])
    if url.scheme not in {"http", "https"} or not url.netloc or not data["license"].strip():
        raise ValueError("Origem ou licença do modelo inválida")
    size = data["input_size"]
    class_id = data["cattle_class_id"]
    names = data["class_names"]
    confidence = data.get("confidence_threshold", 0.35)
    nms_iou = data.get("nms_iou_threshold", 0.45)
    max_detections = data.get("max_detections", 300)
    tracker_activation = data.get("tracker_activation_threshold", 0.25)
    tracker_buffer = data.get("tracker_lost_buffer", 30)
    tracker_matching = data.get("tracker_matching_threshold", 0.8)
    tracker_fps = data.get("tracker_frame_rate", 30)
    if (
        isinstance(size, bool)
        or not isinstance(size, int)
        or size < 32
        or size % 32
        or isinstance(class_id, bool)
        or not isinstance(class_id, int)
        or not isinstance(names, list)
        or not names
        or any(not isinstance(name, str) or not name.strip() for name in names)
        or not 0 <= class_id < len(names)
        or isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 < confidence <= 1
        or isinstance(nms_iou, bool)
        or not isinstance(nms_iou, (int, float))
        or not 0 < nms_iou <= 1
        or isinstance(max_detections, bool)
        or not isinstance(max_detections, int)
        or max_detections < 1
        or isinstance(tracker_activation, bool)
        or not isinstance(tracker_activation, (int, float))
        or not 0 < tracker_activation <= 1
        or isinstance(tracker_buffer, bool)
        or not isinstance(tracker_buffer, int)
        or tracker_buffer < 1
        or isinstance(tracker_matching, bool)
        or not isinstance(tracker_matching, (int, float))
        or not 0 < tracker_matching <= 1
        or isinstance(tracker_fps, bool)
        or not isinstance(tracker_fps, int)
        or tracker_fps < 1
    ):
        raise ValueError("Formato de entrada ou mapa de classes inválido")
    weights = model_path / "model.safetensors" if backend == "rtdetr" else model_path
    _verify_hash(weights, data["sha256"])
    if backend == "rtdetr":
        config_hashes = data["config_hashes"]
        if not isinstance(config_hashes, dict) or set(config_hashes) != set(RTDETR_CONFIG_FILES):
            raise ValueError("Informe o SHA-256 das duas configurações RT-DETR")
        for filename, expected_hash in config_hashes.items():
            _verify_hash(model_path / filename, expected_hash)
    return ModelCard(
        model_path,
        data["source_url"],
        data["license"],
        data["sha256"].lower(),
        size,
        class_id,
        tuple(names),
        backend,
        float(confidence),
        float(nms_iou),
        max_detections,
        float(tracker_activation),
        tracker_buffer,
        float(tracker_matching),
        tracker_fps,
    )


def _verify_hash(path: Path, expected: object) -> None:
    if not isinstance(expected, str):
        raise ValueError("SHA-256 inválido no model card")
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if digest != expected.lower():
        raise ValueError(f"SHA-256 de {path.name} não corresponde ao model card")


@dataclass(frozen=True, slots=True)
class DetectionScore:
    true_positive: int
    false_positive: int
    false_negative: int

    @property
    def precision(self) -> float:
        total = self.true_positive + self.false_positive
        return self.true_positive / total if total else 0.0

    @property
    def recall(self) -> float:
        total = self.true_positive + self.false_negative
        return self.true_positive / total if total else 0.0


def _iou(box: tuple[float, float, float, float], detection: Detection) -> float:
    x1, y1 = max(box[0], detection.x1), max(box[1], detection.y1)
    x2, y2 = min(box[2], detection.x2), min(box[3], detection.y2)
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    box_area = (box[2] - box[0]) * (box[3] - box[1])
    detection_area = (detection.x2 - detection.x1) * (detection.y2 - detection.y1)
    union = box_area + detection_area - intersection
    return intersection / union if union > 0 else 0.0


def match_boxes(
    detections: list[Detection],
    labelled_boxes: list[tuple[float, float, float, float]],
    *,
    iou_threshold: float = 0.5,
) -> list[tuple[int, int, float]]:
    """Return prediction index, label index and IoU for each one-to-one match."""
    if not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold deve estar em (0, 1]")
    matched: set[int] = set()
    pairs = []
    for detection_index in sorted(
        range(len(detections)), key=lambda i: detections[i].confidence, reverse=True
    ):
        detection = detections[detection_index]
        candidates = [
            (_iou(box, detection), index)
            for index, box in enumerate(labelled_boxes)
            if index not in matched
        ]
        if not candidates:
            continue
        overlap, index = max(candidates)
        if overlap >= iou_threshold:
            matched.add(index)
            pairs.append((detection_index, index, overlap))
    return pairs


def score_frame(
    detections: list[Detection],
    labelled_boxes: list[tuple[float, float, float, float]],
    *,
    iou_threshold: float = 0.5,
) -> DetectionScore:
    true_positive = len(match_boxes(detections, labelled_boxes, iou_threshold=iou_threshold))
    return DetectionScore(
        true_positive, len(detections) - true_positive, len(labelled_boxes) - true_positive
    )
