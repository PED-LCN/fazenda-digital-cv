from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import hypot

import cv2
import numpy as np

from fazenda_cv.areas import MonitoringArea
from fazenda_cv.counter import PassageCounter
from fazenda_cv.detection import Detector
from fazenda_cv.domain import CountLine, Detection, PassageEvent, Track
from fazenda_cv.occupancy import indices_by_region
from fazenda_cv.tracking import CentroidTracker


@dataclass(slots=True)
class FrameResult:
    detections: list[Detection]
    tracks: list[Track]
    events: list[PassageEvent]
    in_count: int
    out_count: int


class CvPipeline:
    """The reusable CV component: frame -> detections -> tracks -> passages."""

    def __init__(
        self,
        detector: Detector,
        source_id: str,
        line: CountLine | None = None,
        tracker: CentroidTracker | None = None,
        count_passages: bool = True,
    ) -> None:
        self.detector = detector
        self.source_id = source_id
        self.line = line or CountLine()
        self.tracker = tracker or CentroidTracker()
        self.counter = PassageCounter(self.line)
        self.count_passages = count_passages

    def process(
        self,
        frame: np.ndarray,
        moment: datetime | None = None,
        *,
        session_id: str | None = None,
        video_offset_ms: int | None = None,
        time_basis: str = "live",
    ) -> FrameResult:
        detections = self.detector.detect(frame)
        tracks = self.tracker.update(detections)
        events = []
        if self.count_passages:
            events = self.counter.update(
                tracks,
                (frame.shape[1], frame.shape[0]),
                self.source_id,
                self.detector.model_version,
                moment,
                session_id,
                video_offset_ms,
                time_basis,
            )
            self.counter.retain_tracks(self.tracker.active_ids)
        return FrameResult(
            detections, tracks, events, self.counter.in_count, self.counter.out_count
        )

    def annotate(
        self, frame: np.ndarray, result: FrameResult, *, area: MonitoringArea | None = None
    ) -> np.ndarray:
        image = frame.copy()
        height, width = image.shape[:2]
        start = (int(self.line.start[0] * width), int(self.line.start[1] * height))
        end = (int(self.line.end[0] * width), int(self.line.end[1] * height))
        if self.count_passages:
            line_color = (25, 120, 255) if area and area.regions else (0, 220, 255)
            cv2.line(image, start, end, line_color, 2)
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = hypot(dx, dy)
            midpoint = ((start[0] + end[0]) // 2, (start[1] + end[1]) // 2)
            if length:
                tip = (round(midpoint[0] - 22 * dy / length), round(midpoint[1] + 22 * dx / length))
                cv2.arrowedLine(image, midpoint, tip, line_color, 2)
        included = None
        if area and area.regions:
            regions = indices_by_region(
                (d.center for d in result.detections), area, (width, height)
            )
            included = {index for indices in regions.values() for index in indices}
        for index, detection in enumerate(result.detections):
            color = (0, 240, 0) if included is None or index in included else (255, 180, 65)
            cv2.rectangle(
                image,
                (int(detection.x1), int(detection.y1)),
                (int(detection.x2), int(detection.y2)),
                color,
                2,
            )
        for track in result.tracks:
            x, y = int(track.center[0]), int(track.center[1])
            cv2.circle(image, (x, y), 4, (255, 80, 0), -1)
            cv2.putText(
                image,
                f"#{track.track_id}",
                (x + 6, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1,
            )
        cv2.rectangle(image, (0, 0), (min(width, 360), 38), (20, 20, 20), -1)
        label = (
            f"Entradas: {result.in_count}  Saidas: {result.out_count}"
            if self.count_passages
            else f"Bovinos: {len(result.detections)}"
        )
        cv2.putText(
            image,
            label,
            (8, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65 if self.count_passages else 0.5,
            (255, 255, 255),
            2,
        )
        if included is not None:
            outside = len(result.detections) - len(included)
            legend = f"Verde: em regiao {len(included)}   Azul: fora {outside}"
            cv2.putText(image, legend, (8, height - 8), 0, 0.48, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(image, legend, (8, height - 8), 0, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        return image
