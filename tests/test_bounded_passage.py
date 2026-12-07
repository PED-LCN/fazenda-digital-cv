from datetime import UTC, datetime, timedelta

from fazenda_cv.counter import PassageCounter
from fazenda_cv.domain import CountLine, Direction, Track


def test_gate_counts_only_the_physical_segment():
    counter = PassageCounter(CountLine((0.5, 0.75), (0.5, 0.25)), bounded=True)
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def update(x, y, seconds):
        return counter.update(
            [Track(1, (x, y), 0.9)],
            (100, 100),
            "camera",
            "test",
            start + timedelta(seconds=seconds),
        )

    assert not update(40, 10, 0)
    assert not update(60, 10, 1)  # Crossed the extension above the physical gate.
    assert not update(60, 50, 2)
    assert not update(50, 50, 3)  # Touched the gate, then returned the same way.
    assert not update(55, 50, 4)
    assert update(45, 50, 5)[0].direction == Direction.OUT
    assert not update(55, 50, 6)  # Bounce during debounce.
    assert counter.out_count == 1
    assert counter.in_count == 0


def test_reacquisition_across_gate_is_not_a_passage():
    counter = PassageCounter(CountLine(), bounded=True)
    assert not counter.update([Track(5, (40, 50), 0.9)], (100, 100), "source", "test")
    counter.retain_tracks(set())
    assert not counter.update([Track(5, (60, 50), 0.9)], (100, 100), "source", "test")
    assert counter.in_count == 0
