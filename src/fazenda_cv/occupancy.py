"""Per-region occupancy estimates from detection centers."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from fazenda_cv.areas import Location, MonitoringArea
from fazenda_cv.domain import Detection
from fazenda_cv.integration_events import EventType, IntegrationEvent


def count_by_region(
    centers: Iterable[tuple[float, float]], area: MonitoringArea, image_size: tuple[int, int]
) -> dict[str, int]:
    width, height = image_size
    if width <= 0 or height <= 0:
        raise ValueError("Dimensões da imagem devem ser positivas")
    points = [(x / width, y / height) for x, y in centers]
    return {
        region: sum(polygon.locate(point) != Location.OUTSIDE for point in points)
        for region, polygon in area.regions.items()
    }


def measure_occupancy(
    detections: list[Detection],
    area: MonitoringArea,
    image_size: tuple[int, int],
    *,
    session_id: str,
    occurred_at: datetime,
    time_basis: str,
    video_offset_ms: int | None,
) -> list[IntegrationEvent]:
    counts = count_by_region((d.center for d in detections), area, image_size)
    return [
        IntegrationEvent(
            EventType.OCCUPANCY,
            area.source_id,
            session_id,
            occurred_at,
            time_basis,
            {"count": count},
            area_id=region,
            video_offset_ms=video_offset_ms,
        )
        for region, count in counts.items()
    ]
