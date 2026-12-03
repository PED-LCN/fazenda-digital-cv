import json
import sqlite3
from datetime import UTC, datetime

import cv2
import numpy as np
import pytest

from fazenda_cv.__main__ import main
from fazenda_cv.areas import MonitoringArea, NormalizedPolygon
from fazenda_cv.crowding import CrowdingMonitor, CrowdingRule, load_crowding_rules
from fazenda_cv.integration_events import EventType, IntegrationEvent

POLYGON = [[0, 0], [1, 0], [1, 1], [0, 1]]


def reading(ms, count=2, session="s", region="a"):
    return IntegrationEvent(
        EventType.OCCUPANCY,
        "cam",
        session,
        datetime(2025, 1, 1, tzinfo=UTC),
        "replay",
        {"count": count},
        area_id=region,
        video_offset_ms=ms,
    )


def test_one_alert_per_episode_at_configured_threshold_and_duration():
    monitor = CrowdingMonitor("cam", {"a": CrowdingRule(2, 200, 150)})
    values = [reading(0), reading(100), reading(200), reading(300), reading(400, 1)]
    values += [reading(500), reading(600), reading(700)]
    results = [alert for event in values if (alert := monitor.update(event))]
    assert [alert.video_offset_ms for alert in results] == [200, 700]
    assert all(event.event_type == EventType.CROWDING for event in results)
    assert results[0].data == {"count": 2, "threshold": 2, "duration_ms": 200}
    assert results[0].area_id == "a"


def test_gap_and_new_session_reset_episode_without_mixing_regions():
    monitor = CrowdingMonitor("cam", {"a": CrowdingRule(2, 200, 150)})
    assert monitor.update(reading(0)) is None
    assert monitor.update(reading(50, region="b")) is None
    assert monitor.update(reading(200)) is None
    assert monitor.update(reading(300)) is None
    assert monitor.update(reading(400, session="new")) is None
    assert monitor.update(reading(500, session="new")) is None
    assert monitor.update(reading(600, session="new"))


def test_invalid_rule_rejected(tmp_path):
    region = NormalizedPolygon(tuple(map(tuple, POLYGON)))
    area = MonitoringArea("cam", region, {"a": region})
    path = tmp_path / "crowding.json"
    path.write_text(
        json.dumps(
            dict(
                source_id="cam",
                regions={"a": {"threshold": True, "duration_ms": 200, "max_gap_ms": 150}},
            )
        )
    )
    with pytest.raises(ValueError, match="inteiros positivos"):
        load_crowding_rules(path, area)


def test_cli_emits_same_alert_to_jsonl_and_outbox(tmp_path):
    video = tmp_path / "source.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 10, (120, 80))
    assert writer.isOpened()
    frame = np.full((80, 120, 3), (45, 65, 45), dtype=np.uint8)
    cv2.rectangle(frame, (50, 30), (75, 55), (140, 140, 140), -1)
    for _ in range(5):
        writer.write(frame)
    writer.release()
    areas = tmp_path / "areas.json"
    areas.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "source_id": "cam",
                        "authorized_area": POLYGON,
                        "regions": [{"region_id": "a", "polygon": POLYGON}],
                    }
                ]
            }
        )
    )
    rules = tmp_path / "rules.json"
    rules.write_text(
        json.dumps(
            {
                "source_id": "cam",
                "regions": {"a": {"threshold": 1, "duration_ms": 200, "max_gap_ms": 150}},
            }
        )
    )
    events = tmp_path / "alerts.jsonl"
    accesses = tmp_path / "accesses.json"
    accesses.write_text(
        json.dumps(
            {
                "accesses": [
                    {"access_id": "curral", "source_id": "cam", "line": [0.5, 1, 0.5, 0]},
                    {"access_id": "ordenha", "source_id": "other", "line": [0.5, 1, 0.5, 0]},
                ]
            }
        )
    )
    outbox = tmp_path / "queue.db"
    assert (
        main(
            [
                "--source",
                str(video),
                "--simulator",
                "--accesses-config",
                str(accesses),
                "--access-id",
                "curral",
                "--detection-only",
                "--areas-config",
                str(areas),
                "--crowding-config",
                str(rules),
                "--alert-events",
                str(events),
                "--outbox",
                str(outbox),
            ]
        )
        == 0
    )
    [payload] = [json.loads(line) for line in events.read_text().splitlines()]
    assert payload["event_type"] == "crowding"
    assert payload["video_offset_ms"] == 200
    with sqlite3.connect(outbox) as db:
        [row] = db.execute("SELECT payload FROM outbox WHERE event_id=?", (payload["event_id"],))
        assert json.loads(row[0]) == payload
