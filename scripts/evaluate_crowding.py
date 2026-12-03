"""Score experimental crowding alerts against box-derived geometric episodes."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path

from fazenda_cv.areas import load_areas
from fazenda_cv.crowding import CrowdingMonitor, load_crowding_rules
from fazenda_cv.domain import Detection
from fazenda_cv.integration_events import EventType, IntegrationEvent
from fazenda_cv.long_evaluation import file_hash, write_json
from fazenda_cv.occupancy import count_by_region


def connect(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--areas", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--width", required=True, type=int)
    parser.add_argument("--height", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path, help="Novo diretório de resultados")
    args = parser.parse_args()
    if args.width <= 0 or args.height <= 0:
        parser.error("As dimensões de imagem devem ser positivas")
    areas_path, rules_path = args.areas, args.config
    source = args.source_id
    area = load_areas(areas_path)[source]
    rules = load_crowding_rules(rules_path, area)
    monitor = CrowdingMonitor(source, rules)
    labels = {name: [] for name in rules}
    estimates = {name: [] for name in rules}
    alerts = []
    when = datetime.now(UTC)
    db_path, reference_path = args.database, args.reference
    with closing(connect(db_path)) as db, closing(connect(reference_path)) as truth:
        metadata = dict(db.execute("SELECT id,spec FROM metadata"))
        if metadata.get(2) != "EOF verified":
            raise ValueError("Replay incompleto")
        spec = json.loads(metadata[1])
        observations = db.execute("SELECT frame,payload FROM frames ORDER BY frame")
        references = truth.execute("SELECT frame,counts FROM regions ORDER BY frame")
        last = -1
        frames = 0
        for (frame, payload), (frame_ref, counts) in zip(observations, references, strict=True):
            if frame != frame_ref or frame != frames + 1:
                raise ValueError(f"Quadros desalinhados: {frame} e {frame_ref}")
            frames += 1
            data = json.loads(payload)
            now = round(data["video_offset_ms"])
            if last >= 0 and not 0 < now - last <= min(r.max_gap_ms for r in rules.values()):
                raise ValueError("Lacuna no replay")
            last = now
            expected = json.loads(counts)
            boxes = (Detection(**box) for box in data["detections"])
            predicted = count_by_region(
                (box.center for box in boxes), area, (args.width, args.height)
            )
            for name, rule in rules.items():
                labels[name].append((now, expected[name] >= rule.threshold))
                measurement = IntegrationEvent(
                    EventType.OCCUPANCY,
                    source,
                    "crowding-diagnostic",
                    when,
                    "replay",
                    {"count": predicted[name]},
                    area_id=name,
                    video_offset_ms=now,
                )
                event = monitor.update(measurement)
                if event:
                    estimates[name].append(now)
                    alerts.append(event.to_dict())
    if frames != spec["expected_frames"]:
        raise ValueError("Cobertura incompleta")
    results = {}
    for name, rows in labels.items():
        rule = rules[name]
        intervals = []
        for active, group in groupby(rows, lambda row: row[1]):
            samples = list(group)
            first, last = samples[0][0], samples[-1][0]
            if active and last - first >= rule.duration_ms:
                intervals.append((first, last))
        used = set()
        hits, extras = [], []
        for now in estimates[name]:
            index = next(
                (
                    i
                    for i, (start, end) in enumerate(intervals)
                    if i not in used and start + rule.duration_ms <= now <= end
                ),
                None,
            )
            if index is None:
                extras.append(now)
            else:
                used.add(index)
                hits.append(
                    dict(
                        estimate_ms=now,
                        reference_confirmation_ms=intervals[index][0] + rule.duration_ms,
                    )
                )
        results[name] = dict(
            tp=len(hits),
            fp=len(extras),
            fn=len(intervals) - len(hits),
            matches=hits,
            extra_alert_ms=extras,
            reference_intervals_ms=intervals,
            missed_intervals_ms=[interval for i, interval in enumerate(intervals) if i not in used],
        )
    report = dict(
        frames=frames,
        media_sha256=spec["video_sha256"],
        labels_sha256=spec["labels_sha256"],
        rules_sha256=file_hash(rules_path),
        reference_sha256=file_hash(reference_path),
        regions_sha256=file_hash(areas_path),
        regions=results,
        scope="Regra geométrica experimental, referência derivada de caixas rotuladas.",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "resultado.json", report)
    (args.output / "alertas-v2.jsonl").write_text(
        "".join(json.dumps(alert) + "\n" for alert in alerts)
    )
    for name, output in results.items():
        print(name, *(output[key] for key in ("tp", "fp", "fn")))


if __name__ == "__main__":
    main()
