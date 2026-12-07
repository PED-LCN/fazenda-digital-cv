import numpy as np

from fazenda_cv.areas import NormalizedPolygon
from fazenda_cv.detection_filtering import ExcludedRegionDetector
from fazenda_cv.domain import Detection


def test_excluded_region_filters_box_centers_without_changing_frame():
    frame = np.zeros((100, 200, 3), dtype=np.uint8)

    class Detector:
        model_version = "test-model"

        def detect(self, received_frame):
            assert received_frame is frame
            return [
                Detection(160, 2, 190, 10, 0.4, 0),
                Detection(20, 20, 40, 50, 0.9, 0),
                Detection(150, 30, 180, 60, 0.8, 0),
            ]

    zone = NormalizedPolygon(((0.8, 0.0), (1.0, 0.0), (1.0, 0.15), (0.8, 0.15)))
    filtered = ExcludedRegionDetector(Detector(), (zone,))

    result = filtered.detect(frame)

    assert result == [Detection(20, 20, 40, 50, 0.9, 0), Detection(150, 30, 180, 60, 0.8, 0)]
    assert filtered.model_version == "test-model:excluded-regions-1"


def test_excluded_region_removes_detections_on_polygon_boundary():
    frame = np.zeros((100, 100, 3), dtype=np.uint8)

    class Detector:
        model_version = "test-model"

        def detect(self, _frame):
            return [Detection(40, 40, 60, 60, 0.8, 0)]

    zone = NormalizedPolygon(((0.5, 0.0), (1.0, 0.0), (1.0, 1.0), (0.5, 1.0)))

    assert ExcludedRegionDetector(Detector(), (zone,)).detect(frame) == []
