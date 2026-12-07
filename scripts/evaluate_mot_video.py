"""Sample a video, run a frozen cattle detector, and score boxes against MOT GT."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2

from fazenda_cv.alternate_detection import UltralyticsCattleDetector
from fazenda_cv.model_qualification import load_model_card
from fazenda_cv.mot_observation_evaluation import evaluate


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def last_ground_truth_frame(path: Path) -> int:
    last_frame = 0
    with path.open(encoding="utf-8") as source:
        for line in source:
            if line.strip():
                last_frame = max(last_frame, int(line.split(",", 1)[0]))
    if last_frame < 1:
        raise ValueError("O GT MOT está vazio")
    return last_frame


def run(
    video: Path,
    ground_truth: Path,
    model_card_path: Path,
    output_dir: Path,
    sample_interval_seconds: float,
    cpu_threads: int,
    require_full_ground_truth: bool = False,
) -> dict:
    if sample_interval_seconds <= 0 or cpu_threads < 1:
        raise ValueError("Intervalo e número de threads devem ser positivos")
    card = load_model_card(model_card_path)
    if card.backend != "mootrack360":
        raise ValueError("Este replay congelado exige o cartão MooTrack360 YOLO11l")
    detector = UltralyticsCattleDetector(
        card.path,
        card.sha256,
        card.input_size,
        card.confidence_threshold,
        cpu_threads,
        mootrack_classes=card.class_names,
        nms_iou=card.nms_iou_threshold,
        max_detections=card.max_detections,
    )
    capture = cv2.VideoCapture(str(video), cv2.CAP_FFMPEG)
    if not capture.isOpened():
        raise OSError(f"Não foi possível abrir o vídeo: {video}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        capture.release()
        raise ValueError("O vídeo não informa FPS válido para alinhar o GT")
    frame_step = max(1, round(fps * sample_interval_seconds))
    gt_last_frame = last_ground_truth_frame(ground_truth)
    output_dir.mkdir(parents=True, exist_ok=True)
    observations_path = output_dir / "observations.jsonl"
    partial_observations_path = output_dir / "observations.jsonl.partial"
    if observations_path.exists():
        capture.release()
        raise FileExistsError(f"O resultado já existe e não será sobrescrito: {observations_path}")

    started = time.monotonic()
    frame_number = 0
    sampled = 0
    if partial_observations_path.exists():
        with partial_observations_path.open(encoding="utf-8") as previous:
            for line in previous:
                if line.strip():
                    row = json.loads(line)
                    if row["frame"] <= frame_number:
                        capture.release()
                        raise ValueError("Amostras parciais precisam estar em ordem crescente")
                    frame_number = row["frame"]
                    sampled += 1
        if frame_number:
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
    last_sampled_frame = frame_number
    try:
        with partial_observations_path.open("a", encoding="utf-8") as observations:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                frame_number += 1
                is_scheduled = (frame_number - 1) % frame_step == 0
                is_final_gt_frame = require_full_ground_truth and frame_number == gt_last_frame
                if not is_scheduled and not is_final_gt_frame:
                    continue
                if frame.shape[1] > 960:
                    height = round(frame.shape[0] * 960 / frame.shape[1])
                    frame = cv2.resize(frame, (960, height))
                detections = detector.detect(frame)
                row = {
                    "frame": frame_number,
                    "detections": [
                        {
                            "x1": detection.x1,
                            "y1": detection.y1,
                            "x2": detection.x2,
                            "y2": detection.y2,
                            "confidence": detection.confidence,
                            "class_id": detection.class_id,
                        }
                        for detection in detections
                    ],
                }
                observations.write(json.dumps(row, separators=(",", ":")) + "\n")
                sampled += 1
                last_sampled_frame = frame_number
                if sampled % 100 == 0:
                    observations.flush()
                    print(
                        json.dumps(
                            {
                                "sampled_frames": sampled,
                                "last_frame": frame_number,
                                "video_fps": fps,
                                "elapsed_seconds": round(time.monotonic() - started, 1),
                            }
                        ),
                        flush=True,
                    )
                if require_full_ground_truth and frame_number >= gt_last_frame:
                    break
    finally:
        capture.release()

    if require_full_ground_truth and frame_number < gt_last_frame:
        partial_observations_path.unlink(missing_ok=True)
        raise ValueError(
            "Vídeo incompleto: decodificados "
            f"{frame_number} quadros, mas o GT termina em {gt_last_frame}"
        )
    partial_observations_path.replace(observations_path)
    result = evaluate(observations_path, ground_truth, 960 / 1472)
    report = {
        "status": "completed",
        "video": str(video),
        "video_sha256": digest(video),
        "ground_truth": str(ground_truth),
        "ground_truth_sha256": digest(ground_truth),
        "model_card": str(model_card_path),
        "model_card_sha256": digest(model_card_path),
        "model_sha256": card.sha256,
        "license": card.license,
        "parameters": {
            "input_size": card.input_size,
            "confidence_threshold": card.confidence_threshold,
            "nms_iou_threshold": card.nms_iou_threshold,
            "max_detections": card.max_detections,
            "cpu_threads": cpu_threads,
            "sample_interval_seconds": sample_interval_seconds,
            "sample_frame_step": frame_step,
            "video_fps": fps,
            "coordinate_scale": 960 / 1472,
        },
        "decoded_frames": frame_number,
        "sampled_frames": sampled,
        "ground_truth_last_frame": gt_last_frame,
        "full_ground_truth_coverage": frame_number >= gt_last_frame
        and last_sampled_frame >= gt_last_frame,
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "observations": result,
    }
    (output_dir / "evaluation.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("ground_truth", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "--model-card", type=Path, default=Path("configs/models/mootrack360-yolo11l.toml")
    )
    parser.add_argument("--sample-interval-seconds", type=float, default=1.0)
    parser.add_argument("--cpu-threads", type=int, default=2)
    parser.add_argument(
        "--require-full-ground-truth",
        action="store_true",
        help="falha se o vídeo não alcançar o último quadro anotado e incluir a amostra final",
    )
    args = parser.parse_args()
    report = run(
        args.video,
        args.ground_truth,
        args.model_card,
        args.output_dir,
        args.sample_interval_seconds,
        args.cpu_threads,
        args.require_full_ground_truth,
    )
    print(json.dumps(report["observations"]["metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
