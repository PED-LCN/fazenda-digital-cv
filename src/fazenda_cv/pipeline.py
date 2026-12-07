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
from fazenda_cv.tracking import CentroidTracker, Tracker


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
        tracker: Tracker | None = None,
        count_passages: bool = True,
        *,
        bounded_passage: bool = False,
    ) -> None:
        self.detector = detector
        self.source_id = source_id
        self.line = line or CountLine()
        self.tracker = tracker or CentroidTracker()
        self.counter = PassageCounter(self.line, bounded=bounded_passage)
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
            ids = (
                {track.track_id for track in tracks}
                if self.counter.bounded
                else self.tracker.active_ids
            )
            self.counter.retain_tracks(ids)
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
            line_color = (25, 145, 255) if area and area.regions else (0, 220, 255)
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = max(hypot(dx, dy), 1.0)
            half_width = max(6, round(min(width, height) * 0.018))
            offset = (-dy * half_width / length, dx * half_width / length)
            band = np.asarray(
                [
                    (round(start[0] + offset[0]), round(start[1] + offset[1])),
                    (round(end[0] + offset[0]), round(end[1] + offset[1])),
                    (round(end[0] - offset[0]), round(end[1] - offset[1])),
                    (round(start[0] - offset[0]), round(start[1] - offset[1])),
                ],
                dtype=np.int32,
            )
            tinted = image.copy()
            cv2.fillPoly(tinted, [band], line_color)
            cv2.addWeighted(tinted, 0.2, image, 0.8, 0, image)
            cv2.polylines(image, [band], True, line_color, 1, cv2.LINE_AA)
            cv2.line(image, start, end, line_color, 2, cv2.LINE_AA)
        included = None
        if area and area.regions:
            regions = indices_by_region(
                (d.center for d in result.detections), area, (width, height)
            )
            included = {index for indices in regions.values() for index in indices}

        available_tracks = {track.track_id: track for track in result.tracks}
        used_track_ids: set[int] = set()
        placed_badges: list[tuple[int, int, int, int]] = []
        for index, detection in enumerate(result.detections):
            color = (0, 240, 0) if included is None or index in included else (255, 180, 65)
            x1 = max(0, min(width - 1, round(detection.x1)))
            y1 = max(0, min(height - 1, round(detection.y1)))
            x2 = max(0, min(width - 1, round(detection.x2)))
            y2 = max(0, min(height - 1, round(detection.y2)))
            cv2.rectangle(
                image,
                (x1, y1),
                (x2, y2),
                color,
                2,
                cv2.LINE_AA,
            )
            match = min(
                (
                    (
                        hypot(
                            detection.center[0] - track.center[0],
                            detection.center[1] - track.center[1],
                        ),
                        track,
                    )
                    for track_id, track in available_tracks.items()
                    if track_id not in used_track_ids
                ),
                key=lambda item: item[0],
                default=None,
            )
            max_distance = max(12.0, hypot(x2 - x1, y2 - y1) * 0.45)
            track = match[1] if match and match[0] <= max_distance else None
            if track:
                used_track_ids.add(track.track_id)
            label = (
                f"BOI #{track.track_id} | {detection.confidence:.0%}"
                if track
                else f"BOI | {detection.confidence:.0%}"
            )
            font_scale = 0.48 if width >= 640 else 0.4
            (text_width, text_height), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1
            )
            badge_height = text_height + baseline + 8
            badge_width = text_width + 12
            badge_x = max(0, min(width - badge_width, x1))
            candidates = [
                (badge_x, y1 - badge_height),
                (badge_x, y2),
            ]
            candidates = [(x, max(0, min(height - badge_height, y))) for x, y in candidates]

            def badge_collisions(
                candidate: tuple[int, int], badge_w: int = badge_width, badge_h: int = badge_height
            ) -> int:
                x, y = candidate
                return sum(
                    x < right and x + badge_w > left and y < bottom and y + badge_h > top
                    for left, top, right, bottom in placed_badges
                )

            badge_x, badge_y = min(candidates, key=badge_collisions)
            placed_badges.append((badge_x, badge_y, badge_x + badge_width, badge_y + badge_height))
            cv2.rectangle(
                image,
                (badge_x, badge_y),
                (badge_x + badge_width, badge_y + badge_height),
                (24, 29, 32),
                cv2.FILLED,
            )
            cv2.putText(
                image,
                label,
                (badge_x + 6, badge_y + text_height + 3),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                color,
                1,
                cv2.LINE_AA,
            )
        model = getattr(self.detector, "model_version", "detector")
        model_label = "YOLO11l" if model.startswith("mootrack360:") else model.split(":", 1)[0]
        first_line = f"FAZENDA CV  |  {self.source_id}  |  {model_label}"
        second_line = (
            f"ENTRADAS  {result.in_count}     SAIDAS  {result.out_count}"
            if self.count_passages
            else f"BOVINOS DETECTADOS  {len(result.detections)}"
        )
        panel_width = min(width, max(300, round(width * 0.46)))
        compact_panel = height < 360
        panel_height = 44 if compact_panel else 62
        panel = image.copy()
        cv2.rectangle(panel, (0, 0), (panel_width, panel_height), (20, 27, 31), cv2.FILLED)
        cv2.addWeighted(panel, 0.88, image, 0.12, 0, image)
        cv2.rectangle(image, (0, 0), (4, panel_height), (0, 220, 255), cv2.FILLED)
        cv2.putText(
            image,
            first_line,
            (14, 19 if compact_panel else 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.38 if compact_panel else (0.46 if width >= 640 else 0.38),
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            image,
            second_line,
            (14, 38 if compact_panel else 49),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.43 if compact_panel else (0.55 if width >= 640 else 0.43),
            (125, 235, 205),
            1,
            cv2.LINE_AA,
        )
        if included is not None:
            outside = len(result.detections) - len(included)
            legend = f"Na regiao: {len(included)}   Fora: {outside}"
            cv2.putText(image, legend, (8, height - 8), 0, 0.48, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(image, legend, (8, height - 8), 0, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        return image
