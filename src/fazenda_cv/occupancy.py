"""Per-region occupancy estimates from detection centers."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from fazenda_cv.areas import Location, MonitoringArea
from fazenda_cv.domain import Detection
from fazenda_cv.integration_events import EventType, IntegrationEvent


def indices_by_region(
    centers: Iterable[tuple[float, float]], area: MonitoringArea, image_size: tuple[int, int]
) -> dict[str, list[int]]:
    width, height = image_size
    if width <= 0 or height <= 0:
        raise ValueError("Dimensões da imagem devem ser positivas")
    points = [(x / width, y / height) for x, y in centers]
    return {
        region: [i for i, point in enumerate(points) if polygon.locate(point) != Location.OUTSIDE]
        for region, polygon in area.regions.items()
    }


def count_by_region(
    centers: Iterable[tuple[float, float]], area: MonitoringArea, image_size: tuple[int, int]
) -> dict[str, int]:
    return {
        region: len(indices)
        for region, indices in indices_by_region(centers, area, image_size).items()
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
