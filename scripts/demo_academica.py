"""Run or audit the two demos against their frozen media and reference labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import cv2

from fazenda_cv.__main__ import main as run_cv
from fazenda_cv.areas import load_areas
from fazenda_cv.counter import PassageCounter
from fazenda_cv.domain import CountLine, Detection
from fazenda_cv.media_manifest import load_manifest
from fazenda_cv.model_qualification import score_frame
from fazenda_cv.occupancy import count_by_region
from fazenda_cv.tracking import CentroidTracker

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "demos-academicas"
GATE = (0.42, 0.97, 0.42, 0.55)
ACCESS = "saida-ordenha"
FRAME_COUNTS = {"appleton": 501, "bronow": 540, "feno": 520}
FEEDER_ROI = (0, 0.43, 1, 0.66)
# MooTrack360's published ByteTrack minimum of 10,000 px² in its half-size 1472² frame.
FEEDER_MIN_BOX_AREA = 10_000 / 1472**2
OUTPUT_NAMES = {
    "appleton": ("appleton-occupancy.jsonl", "[Bovinos] Monitoramento geral"),
    "bronow": ("bronow-events.jsonl", "[Bovinos] Saída da ordenha"),
    "feno": ("feno-occupancy.jsonl", "[Bovinos] Monitoramento do cocho"),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def evaluate_occupancy(source: str, observations: list[dict], events: list[dict]) -> dict:
    reference = json.loads((CONFIG / f"{source}-reference.json").read_text(encoding="utf-8"))
    area = load_areas(CONFIG / "areas.json")[source]
    region = reference["region_id"]
    reported_counts = {event["video_offset_ms"]: event["data"]["count"] for event in events}
    if len(events) != len(observations) or len(reported_counts) != len(events):
        raise ValueError("Ocupação incompleta ou repetida")
    rows = []
    for frame_index, boxes in reference["frames"].items():
        row = observations[int(frame_index)]
        width, height = row["width"], row["height"]
        sx, sy = width / reference["reference_width"], height / reference["reference_height"]
        labelled = [(x1 * sx, y1 * sy, x2 * sx, y2 * sy) for x1, y1, x2, y2 in boxes]
        detections = [Detection(**det) for det in row["detections"]]
        score = score_frame(detections, labelled)
        centers = [((x1 + x2) / 2, (y1 + y2) / 2) for x1, y1, x2, y2 in labelled]
        actual = count_by_region(centers, area, (width, height))[region]
        estimated = reported_counts[row["video_offset_ms"]]
        rows.append(
            {
                "frame_index": int(frame_index),
                "video_offset_ms": row["video_offset_ms"],
                "reference_count": actual,
                "estimated_count": estimated,
                "error": estimated - actual,
                "tp": score.true_positive,
                "fp": score.false_positive,
                "fn": score.false_negative,
            }
        )
    tp, fp, fn = (sum(row[key] for row in rows) for key in ("tp", "fp", "fn"))
    return {
        "reference": reference["basis"],
        "iou": 0.5,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "mae": sum(abs(row["error"]) for row in rows) / len(rows),
        "bias": sum(row["error"] for row in rows) / len(rows),
        "sampled_frames": rows,
    }


def evaluate_passages(events: list[dict], reference: list[dict], fps: float) -> dict:
    frame_ms = round(1000 / fps)
    used = set()
    matches = []
    unmatched = []
    for expected in sorted(reference, key=lambda item: item["last_ms"]):
        for i, event in enumerate(events):
            if (
                i not in used
                and event["direction"] == expected["direction"]
                and expected["first_ms"] - frame_ms
                <= event["video_offset_ms"]
                <= expected["last_ms"] + frame_ms
            ):
                used.add(i)
                matches.append({"reference": expected, "observed": event})
                break
        else:
            unmatched.append(expected)
    extras = [event for i, event in enumerate(events) if i not in used]
    return {
        "passed": not extras and not unmatched and bool(reference),
        "temporal_tolerance_ms": frame_ms,
        "expected_totals": {
            direction: sum(item["direction"] == direction for item in reference)
            for direction in ("in", "out")
        },
        "observed_totals": {
            direction: sum(item["direction"] == direction for item in events)
            for direction in ("in", "out")
        },
        "matches": matches,
        "omissions": unmatched,
        "extra_events": extras,
    }


def compare_centroid(observations: list[dict]) -> list[dict]:
    """Replay the same boxes through the legacy tracker to isolate association."""
    centroid = CentroidTracker()
    counter = PassageCounter(CountLine(GATE[:2], GATE[2:]), bounded=True)
    epoch = datetime(2000, 1, 1, tzinfo=UTC)
    events = []
    for row in observations:
        tracks = centroid.update([Detection(**det) for det in row["detections"]])
        offset = row["video_offset_ms"]
        passages = counter.update(
            tracks,
            (row["width"], row["height"]),
            "bronow",
            "same-rtdetr-detections",
            epoch + timedelta(milliseconds=offset),
            video_offset_ms=offset,
            time_basis="replay",
        )
        events.extend(event.to_dict() for event in passages)
        counter.retain_tracks({track.track_id for track in tracks})
    return events


def verify_complete(source: str, output: Path, observations: list[dict], fps: float) -> None:
    expected = FRAME_COUNTS[source]
    if len(observations) != expected or any(
        row["frame"] != index or abs(row["video_offset_ms"] - (index - 1) * 1000 / fps) > 2
        for index, row in enumerate(observations, 1)
    ):
        raise ValueError(f"Replay incompleto ou fora de cadência. Esperados {expected} quadros.")
    annotated = cv2.VideoCapture(str(output / f"{source}.mp4"))
    try:
        output_fps = annotated.get(cv2.CAP_PROP_FPS)
        decoded = sum(1 for _ in iter(annotated.grab, False))
    finally:
        annotated.release()
    if decoded != expected or abs(output_fps - fps) > 0.02:
        raise ValueError(f"MP4 inválido. Esperados {expected} quadros a {fps:.3f} FPS.")


def export_access_events(output: Path, events: list[dict]) -> None:
    outbox = (output / "bronow-outbox.sqlite").resolve()
    with closing(sqlite3.connect(outbox.as_uri() + "?mode=ro", uri=True)) as db:
        registered = [
            json.loads(payload) for (payload,) in db.execute("SELECT payload FROM outbox")
        ]
    if len(registered) != len(events) or {
        event["event_id"]: (event["direction"], event["video_offset_ms"]) for event in events
    } != {
        event["event_id"]: (event["data"]["direction"], event["video_offset_ms"])
        for event in registered
        if event["access_id"] == ACCESS
    }:
        raise ValueError("Eventos da fila divergem do JSONL de passagens")
    (output / "bronow-access.jsonl").write_text(
        "".join(json.dumps(event, ensure_ascii=False) + "\n" for event in registered),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sources = {"monitoramento": "feno", "acesso": "bronow", "pasto-denso": "appleton"}
    parser.add_argument("demo", choices=sources)
    parser.add_argument("--media-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-card", type=Path, default=CONFIG / "rtdetr.toml")
    parser.add_argument("--confidence-threshold", type=float, default=0.35)
    parser.add_argument("--cpu-threads", type=int, default=4)
    parser.add_argument("--audit-only", action="store_true", help="Avalia uma execução já gravada")
    args = parser.parse_args()
    source = sources[args.demo]
    media = next(item for item in load_manifest(CONFIG / "midias.csv") if item.media_id == source)
    video = args.media_dir / f"{source}.webm"
    output = args.output
    event_name, title = OUTPUT_NAMES[source]
    event_path = output / event_name
    observed_path = output / f"{source}-observations.jsonl"
    run_report = output / f"{source}-run.json"

    with video.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != media.sha256:
            parser.error("SHA-256 do vídeo não corresponde ao manifesto")
    if not args.audit_only:
        if any(path.exists() for path in (event_path, observed_path, run_report)):
            parser.error("Escolha um diretório de saída novo para evitar misturar execuções")
        options = [
            "--source",
            str(video),
            "--source-id",
            source,
            "--model-card",
            str(args.model_card),
            "--confidence-threshold",
            str(args.confidence_threshold),
            "--cpu-threads",
            str(args.cpu_threads),
            "--tracker",
            "bytetrack",
            "--observations",
            str(observed_path),
            "--run-report",
            str(run_report),
            "--annotated",
            str(output / f"{source}.mp4"),
            "--credit",
            f"{media.author} | Wikimedia Commons | {media.license} | Anotado",
        ]
        if source != "bronow":
            options += [
                "--detection-only",
                "--areas-config",
                str(CONFIG / "areas.json"),
                "--occupancy-events",
                str(event_path),
            ]
            if source == "feno":
                options += [
                    "--inference-roi",
                    *map(str, FEEDER_ROI),
                    "--min-box-area-fraction",
                    str(FEEDER_MIN_BOX_AREA),
                ]
        else:
            options += [
                "--access-id",
                ACCESS,
                "--gate",
                *map(str, GATE),
                "--duration-seconds",
                "18",
                "--events",
                str(event_path),
                "--outbox",
                str(output / "bronow-outbox.sqlite"),
            ]
        status = run_cv(options)
        if status:
            return status
    observations = read_jsonl(observed_path)
    events = read_jsonl(event_path)
    verify_complete(source, output, observations, media.fps)
    if source != "bronow":
        scores = evaluate_occupancy(source, observations, events)
    else:
        reference = json.loads((CONFIG / "bronow-reference.json").read_text(encoding="utf-8"))
        export_access_events(output, events)
        scores = evaluate_passages(events, reference["passages"], media.fps)
        scores["reference"] = reference["basis"]
        scores["same_detector_with_centroid_tracker"] = evaluate_passages(
            compare_centroid(observations), reference["passages"], media.fps
        )
    summary = {
        "demo": args.demo,
        "source_url": media.source_url,
        "source_sha256": media.sha256,
        "frames": len(observations),
        "original_fps": media.fps,
        "pipeline": json.loads(run_report.read_text(encoding="utf-8")),
        "metrics": scores,
    }
    (output / f"{source}-metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    license_link = (
        "https://creativecommons.org/publicdomain/zero/1.0/"
        if media.license == "CC0 1.0"
        else "https://creativecommons.org/licenses/by-sa/4.0/"
    )
    (output / f"{source}-creditos.txt").write_text(
        f"{title}\nVídeo de {media.author}, Wikimedia Commons.\n{media.source_url}\n"
        "Adaptação com sobreposição de CV e, em Bronów, seleção de trecho.\n"
        f"Licença da gravação {media.license}. {license_link}\n",
        encoding="utf-8",
    )
    return 2 if source == "bronow" and not scores["passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
