from unittest.mock import Mock

import pytest

from fazenda_cv.domain import Detection
from fazenda_cv.tracking import ByteTrackAdapter


def test_bytetrack_accepts_empty_frames_and_preserves_ids_in_a_track():
    pytest.importorskip("supervision")
    tracker = ByteTrackAdapter()
    assert tracker.update([]) == []
    initial = tracker.update([Detection(10, 10, 60, 60, 0.95, 19)])
    following = tracker.update([Detection(12, 10, 62, 60, 0.95, 19)])
    assert following
    if initial:
        assert initial[0].track_id == following[0].track_id
    assert tracker.active_ids == {following[0].track_id}
    assert tracker.update([]) == []
    assert not tracker.active_ids


def test_bytetrack_adapter_passes_camera_profile_to_supervision(monkeypatch):
    import sys
    from types import SimpleNamespace

    supervision = SimpleNamespace(Detections=object, ByteTrack=Mock())
    monkeypatch.setitem(sys.modules, "supervision", supervision)

    ByteTrackAdapter(0.45, 100, 0.8, 10)

    supervision.ByteTrack.assert_called_once_with(
        track_activation_threshold=0.45,
        lost_track_buffer=100,
        minimum_matching_threshold=0.8,
        frame_rate=10,
    )
