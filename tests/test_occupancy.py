from datetime import UTC, datetime

import pytest

from fazenda_cv.areas import MonitoringArea, NormalizedPolygon
from fazenda_cv.domain import Detection
from fazenda_cv.occupancy import measure_occupancy


def test_centers_include_boundary_and_overlapping_regions_with_video_reference():
    polygon = NormalizedPolygon(((0, 0), (0.5, 0), (0.5, 1), (0, 1)))
    area = MonitoringArea("cam", polygon, {"a": polygon, "b": polygon})
    boxes = [Detection(40, 40, 60, 60, 0.8, 19), Detection(70, 70, 90, 90, 0.8, 19)]
    events = measure_occupancy(
        boxes,
        area,
        (100, 100),
        session_id="s",
        occurred_at=datetime.now(UTC),
        time_basis="replay",
        video_offset_ms=1000,
    )
    assert [e.data["count"] for e in events] == [1, 1]
    assert [e.area_id for e in events] == ["a", "b"]
    assert all(e.video_offset_ms == 1000 and e.session_id == "s" for e in events)
    assert events[0].event_id != events[1].event_id
    empty = measure_occupancy(
        [],
        area,
        (100, 100),
        session_id="s",
        occurred_at=datetime.now(UTC),
        time_basis="replay",
        video_offset_ms=2000,
    )
    assert all(e.data["count"] == 0 for e in empty)
    with pytest.raises(ValueError):
        measure_occupancy(
            [],
            area,
            (0, 100),
            session_id="s",
            occurred_at=datetime.now(UTC),
            time_basis="live",
            video_offset_ms=None,
        )


def test_preview_colors_each_box_once_including_region_boundary():
    import numpy as np

    from fazenda_cv.pipeline import CvPipeline, FrameResult

    polygon = NormalizedPolygon(((0, 0), (0.5, 0), (0.5, 1), (0, 1)))
    area = MonitoringArea("cam", polygon, {"left": polygon, "overlap": polygon})
    boxes = [Detection(90, 50, 110, 70, 0.8, 0), Detection(120, 50, 140, 70, 0.8, 0)]
    result = FrameResult(boxes, [], [], 0, 0)
    image = np.zeros((120, 200, 3), dtype=np.uint8)
    pipeline = CvPipeline(None, "cam", count_passages=False)
    preview = pipeline.annotate(image, result, area=area)
    assert tuple(preview[55, 90]) == (0, 240, 0)
    assert tuple(preview[55, 120]) == (255, 180, 65)
    assert tuple(pipeline.annotate(image, result)[55, 120]) == (0, 240, 0)
    assert image.sum() == 0
