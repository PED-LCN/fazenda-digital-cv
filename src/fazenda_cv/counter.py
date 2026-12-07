from __future__ import annotations

from datetime import UTC, datetime

from fazenda_cv.domain import CountLine, Direction, PassageEvent, Track


class PassageCounter:
    """Emits a passage when a tracked object's center changes sides of the line."""

    def __init__(
        self,
        line: CountLine | None = None,
        debounce_seconds: float = 1.5,
        *,
        bounded: bool = False,
    ) -> None:
        self.line = line or CountLine()
        self.debounce_seconds = debounce_seconds
        self.in_count = 0
        self.out_count = 0
        self._last_side: dict[int, int] = {}
        self._last_crossing: dict[int, datetime] = {}
        self._last_point: dict[int, tuple[float, float]] = {}
        self.bounded = bounded

    def retain_tracks(self, active_ids: set[int]) -> None:
        for track_id in set(self._last_side) - active_ids:
            self._last_side.pop(track_id, None)
            self._last_crossing.pop(track_id, None)
            self._last_point.pop(track_id, None)

    def _inside_gate(self, track: Track, signed: float, width: int, height: int) -> bool:
        previous = self._last_point[track.track_id]
        previous_side = self.line.side(previous, width, height)
        fraction = previous_side / (previous_side - signed)
        x = (previous[0] + fraction * (track.center[0] - previous[0])) / width
        y = (previous[1] + fraction * (track.center[1] - previous[1])) / height
        sx, sy = self.line.start
        ex, ey = self.line.end
        return min(sx, ex) - 1e-9 <= x <= max(sx, ex) + 1e-9 and (
            min(sy, ey) - 1e-9 <= y <= max(sy, ey) + 1e-9
        )

    def update(
        self,
        tracks: list[Track],
        frame_size: tuple[int, int],
        source_id: str,
        detector_version: str,
        moment: datetime | None = None,
        session_id: str | None = None,
        video_offset_ms: int | None = None,
        time_basis: str = "live",
    ) -> list[PassageEvent]:
        now = moment or datetime.now(UTC)
        width, height = frame_size
        events: list[PassageEvent] = []
        for track in tracks:
            signed = self.line.side(track.center, width, height)
            if self.bounded and signed == 0:
                continue
            side = 1 if signed >= 0 else -1
            old_side = self._last_side.get(track.track_id)
            crossed_access = (
                old_side is not None
                and old_side != side
                and (not self.bounded or self._inside_gate(track, signed, width, height))
            )
            self._last_side[track.track_id] = side
            if self.bounded:
                self._last_point[track.track_id] = track.center
            if not crossed_access:
                continue
            last_crossing = self._last_crossing.get(track.track_id)
            if last_crossing and (now - last_crossing).total_seconds() < self.debounce_seconds:
                continue
            self._last_crossing[track.track_id] = now
            direction = Direction.IN if side == 1 else Direction.OUT
            if direction is Direction.IN:
                self.in_count += 1
            else:
                self.out_count += 1
            events.append(
                PassageEvent(
                    source_id=source_id,
                    direction=direction,
                    occurred_at=now,
                    confidence=track.confidence,
                    detector_version=detector_version,
                    track_id=track.track_id,
                    session_id=session_id,
                    video_offset_ms=video_offset_ms,
                    time_basis=time_basis,
                )
            )
        return events
