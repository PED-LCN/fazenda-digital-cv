"""Camera-specific filters applied to detector boxes without changing model input."""

from __future__ import annotations

import numpy as np

from fazenda_cv.areas import Location, NormalizedPolygon
from fazenda_cv.detection import Detector
from fazenda_cv.domain import Detection


class ExcludedRegionDetector:
    """Drop detections whose centers fall in configured camera overlay regions."""

    def __init__(self, detector: Detector, regions: tuple[NormalizedPolygon, ...]) -> None:
        if not regions:
            raise ValueError("Configure ao menos uma região de exclusão")
        self.detector = detector
        self.regions = regions
        self.model_version = f"{detector.model_version}:excluded-regions-{len(regions)}"

    def detect(self, frame: np.ndarray) -> list[Detection]:
        height, width = frame.shape[:2]
        detections = self.detector.detect(frame)
        return [
            detection
            for detection in detections
            if not any(
                region.locate((detection.center[0] / width, detection.center[1] / height))
                in {Location.INSIDE, Location.BOUNDARY}
                for region in self.regions
            )
        ]
