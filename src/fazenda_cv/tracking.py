from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from typing import Protocol

from fazenda_cv.domain import Detection, Track


class Tracker(Protocol):
    @property
    def active_ids(self) -> set[int]: ...

    def update(self, detections: list[Detection]) -> list[Track]: ...


class ByteTrackAdapter:
    def __init__(
        self,
        track_activation_threshold: float = 0.25,
        lost_track_buffer: int = 30,
        minimum_matching_threshold: float = 0.8,
        frame_rate: int = 30,
    ) -> None:
        import numpy as np
        import supervision as sv

        self._numpy = np
        self._detections = sv.Detections
        self._tracker = sv.ByteTrack(
            track_activation_threshold=track_activation_threshold,
            lost_track_buffer=lost_track_buffer,
            minimum_matching_threshold=minimum_matching_threshold,
            frame_rate=frame_rate,
        )
        self._active_ids: set[int] = set()

    @property
    def active_ids(self) -> set[int]:
        # Passage state uses consecutive observations. Once a track disappears,
        # its eventual reacquisition establishes a fresh side of the access.
        return self._active_ids

    def update(self, detections: list[Detection]) -> list[Track]:
        xyxy = self._numpy.asarray(
            [(d.x1, d.y1, d.x2, d.y2) for d in detections], dtype=self._numpy.float32
        ).reshape((-1, 4))
        scores = self._numpy.asarray([d.confidence for d in detections], dtype=self._numpy.float32)
        tracked = self._tracker.update_with_detections(self._detections(xyxy, confidence=scores))
        tracks = []
        for box, score, track_id in zip(
            tracked.xyxy, tracked.confidence, tracked.tracker_id, strict=True
        ):
            x1, y1, x2, y2 = map(float, box)
            tracks.append(Track(int(track_id), ((x1 + x2) / 2, (y1 + y2) / 2), float(score)))
        self._active_ids = {track.track_id for track in tracks}
        return tracks


@dataclass(slots=True)
class _TrackState:
    track_id: int
    center: tuple[float, float]
    confidence: float
    missed: int = 0


class CentroidTracker:
    """Small, deterministic tracker for a fixed, single-lane camera baseline."""

    def __init__(self, max_distance: float = 100.0, max_missed_frames: int = 12) -> None:
        self.max_distance = max_distance
        self.max_missed_frames = max_missed_frames
        self._next_id = 1
        self._tracks: dict[int, _TrackState] = {}

    @property
    def active_ids(self) -> set[int]:
        return set(self._tracks)

    def update(self, detections: list[Detection]) -> list[Track]:
        candidates = sorted(
            (
                hypot(state.center[0] - detection.center[0], state.center[1] - detection.center[1]),
                track_id,
                index,
            )
            for track_id, state in self._tracks.items()
            for index, detection in enumerate(detections)
        )
        assigned_tracks: set[int] = set()
        assigned_detections: set[int] = set()
        for distance, track_id, index in candidates:
            if distance > self.max_distance:
                break
            if track_id in assigned_tracks or index in assigned_detections:
                continue
            detection = detections[index]
            state = self._tracks[track_id]
            state.center = detection.center
            state.confidence = detection.confidence
            state.missed = 0
            assigned_tracks.add(track_id)
            assigned_detections.add(index)

        for track_id, state in list(self._tracks.items()):
            if track_id not in assigned_tracks:
                state.missed += 1
                if state.missed > self.max_missed_frames:
                    del self._tracks[track_id]

        for index, detection in enumerate(detections):
            if index in assigned_detections:
                continue
            track_id = self._next_id
            self._next_id += 1
            self._tracks[track_id] = _TrackState(track_id, detection.center, detection.confidence)

        return [
            Track(state.track_id, state.center, state.confidence)
            for state in self._tracks.values()
            if state.missed == 0
        ]
