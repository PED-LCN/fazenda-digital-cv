"""Evaluate the frozen pretrained MooTrack360 YOLO11l detector on ETH video3/4."""

from __future__ import annotations

import argparse
import fcntl
import json
import shutil
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import cv2

from fazenda_cv.alternate_detection import UltralyticsCattleDetector
from fazenda_cv.long_evaluation import evaluate_video, file_hash, write_json
from fazenda_cv.model_qualification import load_model_card

EXPECTED_SIZE = 8263032538
EXPECTED_MD5 = "7aab872f1117aa46317b370b7f53b91d"
URL = "https://www.research-collection.ethz.ch/server/api/core/bitstreams/2dbbf79b-e731-4287-90cb-82fa4a86cc92/content"


class GrowingArchive:
    """Wait at EOF while the owned downloader appends; never manufacture input bytes."""

    def __init__(self, path: Path, download):
        self.path = path
        self.download = download
        self.position = 0

    def read(self, size: int) -> bytes:
        while True:
            available = self.path.stat().st_size if self.path.exists() else 0
            if available - self.position >= size or self.download.done():
                if self.download.done():
                    self.download.result()
                with self.path.open("rb") as source:
                    source.seek(self.position)
                    data = source.read(size)
                self.position += len(data)
                return data
            time.sleep(1)


def download_archive(archive: Path, output: Path) -> dict:
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists() and archive.stat().st_size > EXPECTED_SIZE:
        raise ValueError("Arquivo local maior que o pacote oficial")
    while not archive.exists() or archive.stat().st_size < EXPECTED_SIZE:
        start = archive.stat().st_size if archive.exists() else 0
        end = min(start + 16 * 1024 * 1024 - 1, EXPECTED_SIZE - 1)
        for attempt in range(12):
            try:
                # Recalculate start after an interrupted response: written bytes are preserved.
                start = archive.stat().st_size if archive.exists() else 0
                if start > end:
                    break
                request = Request(
                    URL,
                    headers={
                        "User-Agent": "FazendaDigitalCV academic research",
                        "Accept-Encoding": "identity",
                        "Range": f"bytes={start}-{end}",
                    },
                )
                with urlopen(request, timeout=60) as response:
                    expected = f"bytes {start}-{end}/{EXPECTED_SIZE}"
                    if response.status != 206 or response.headers.get("Content-Range") != expected:
                        raise ValueError(
                            "Servidor não confirmou o intervalo exato; nada foi anexado"
                        )
                    remaining = end - start + 1
                    with archive.open("ab", buffering=0) as target:
                        while remaining:
                            chunk = response.read(min(1024 * 1024, remaining))
                            if not chunk:
                                raise OSError("Resposta terminou antes do intervalo pedido")
                            target.write(chunk)
                            remaining -= len(chunk)
                            write_json(
                                output / "download.json",
                                dict(
                                    status="downloading",
                                    downloaded_bytes=archive.stat().st_size,
                                    expected_bytes=EXPECTED_SIZE,
                                    source_url=URL,
                                    expected_md5=EXPECTED_MD5,
                                ),
                            )
                break
            except (OSError, HTTPError) as error:
                with (output / "download.log").open("a") as log:
                    log.write(f"{type(error).__name__}: {error}\n")
                if attempt == 11:
                    raise
                retry = (
                    error.headers.get("Retry-After", "30") if isinstance(error, HTTPError) else "30"
                )
                time.sleep(min(300, int(retry)) if retry.isdigit() else 30)
    actual = file_hash(archive, "md5")
    if actual != EXPECTED_MD5:
        raise ValueError("MD5 do acervo não confere")
    evidence = dict(
        status="verified",
        bytes=EXPECTED_SIZE,
        md5=actual,
        sha256=file_hash(archive),
        source_url=URL,
    )
    write_json(output / "download.json", evidence)
    return evidence


def frozen_configuration(model_card: Path, threads: int) -> tuple[dict, object]:
    """Use the independently qualified model card as-is; never tune held-out videos."""
    card = load_model_card(model_card)
    if card.backend != "mootrack360":
        raise ValueError("A avaliação longa exige o model card MooTrack360 YOLO11l")
    return (
        dict(
            backend=card.backend,
            model=str(card.path),
            model_sha256=card.sha256,
            model_card=str(model_card.resolve()),
            model_card_sha256=file_hash(model_card),
            source_url=card.source_url,
            license=card.license,
            input_size=card.input_size,
            class_names=list(card.class_names),
            confidence_threshold=card.confidence_threshold,
            nms_iou_threshold=card.nms_iou_threshold,
            max_detections=card.max_detections,
            cpu_threads=threads,
            inference_region="full_frame",
            parameters_source="MooTrack360 model card; no held-out test tuning",
        ),
        card,
    )


def create_detector(card, configuration: dict) -> UltralyticsCattleDetector:
    return UltralyticsCattleDetector(
        card.path,
        card.sha256,
        card.input_size,
        card.confidence_threshold,
        configuration["cpu_threads"],
        mootrack_classes=card.class_names,
        nms_iou=card.nms_iou_threshold,
        max_detections=card.max_detections,
    )


def freeze_configuration(configuration: dict, output: Path) -> None:
    checkpoint = output / "frozen_configuration.json"
    if checkpoint.exists():
        previous = json.loads(checkpoint.read_text())
        if previous != configuration:
            raise ValueError("A configuração congelada deste trabalho não pode mudar")
    else:
        write_json(checkpoint, configuration)


def evaluate_selected(root: Path, model_card: Path, output: Path, identity: str) -> dict:
    if identity not in {"video3", "video4"}:
        raise ValueError("A avaliação reservada aceita somente video3 e video4")
    configuration, card = frozen_configuration(model_card, threads=2)
    freeze_configuration(configuration, output)
    detector = create_detector(card, configuration)
    video = root / f"tracking_new/{identity}/{identity}.mp4"
    result = evaluate_video(
        video, video.parent / "labels", detector, output / f"{identity}.sqlite3", configuration
    )
    # Keep unmodified frames for review: original timestamps across the entire sequence.
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS)
    reviews = output / f"{identity}_scene_review"
    reviews.mkdir(exist_ok=True)
    try:
        for second in [0, 300, 600, 900, 1200, 1500, 1799]:
            if capture.set(cv2.CAP_PROP_POS_FRAMES, round(second * fps)):
                ok, image = capture.read()
                if ok:
                    cv2.imwrite(str(reviews / f"{second:04d}s.jpg"), image)
    finally:
        capture.release()
    return result


def run(archive: Path, root: Path, model_card: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    write_json(
        output / "job.json",
        dict(
            status="running",
            required_video_seconds=1800,
            videos=["video3", "video4"],
            all_frames=True,
            download_expected_bytes=EXPECTED_SIZE,
            model_card=str(model_card),
            detector="MooTrack360 YOLO11l pretrained",
            test_videos=["video3", "video4"],
            scene_review_required=True,
        ),
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        # Existing verified extraction is reused. The archive is still checksum
        # verified before its results can be described as a completed evaluation.
        download = pool.submit(download_archive, archive, output)
        extracted = all(
            (root / f"tracking_new/{identity}/{identity}.mp4").is_file()
            and (root / f"tracking_new/{identity}/labels/frame_000000.txt").is_file()
            for identity in ("video3", "video4")
        )
        if extracted:
            integrity = download.result()
            configuration, _ = frozen_configuration(model_card, threads=2)
            freeze_configuration(configuration, output)
            results = {
                identity: evaluate_selected(root, model_card, output, identity)
                for identity in ("video3", "video4")
            }
        else:
            stream = GrowingArchive(archive, download)
            found_videos = set()
            try:
                with tarfile.open(fileobj=stream, mode="r|gz") as tar:
                    for member in tar:
                        parts = PurePosixPath(member.name).parts
                        if (
                            not member.isfile()
                            or len(parts) < 3
                            or parts[0] != "tracking_new"
                            or parts[1] not in {"video3", "video4"}
                            or ".." in parts
                        ):
                            continue
                        relative = Path(*parts)
                        destination = root / relative
                        if destination.suffix.lower() not in {".txt", ".mp4"}:
                            continue
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        if not destination.exists() or destination.stat().st_size != member.size:
                            source = tar.extractfile(member)
                            if source is None:
                                raise OSError("Membro de arquivo indisponível")
                            temporary = destination.with_suffix(destination.suffix + ".part")
                            with source, temporary.open("wb") as target:
                                shutil.copyfileobj(source, target, length=1024 * 1024)
                            if temporary.stat().st_size != member.size:
                                raise OSError("Extração incompleta")
                            temporary.replace(destination)
                        if destination.suffix.lower() == ".mp4":
                            identity = parts[1]
                            write_json(
                                output / f"{identity}_source.json",
                                dict(
                                    path=str(destination),
                                    sha256=file_hash(destination),
                                    bytes=member.size,
                                ),
                            )
                            found_videos.add(identity)
                integrity = download.result()
                configuration, _ = frozen_configuration(model_card, threads=2)
                freeze_configuration(configuration, output)
                if found_videos != {"video3", "video4"}:
                    raise ValueError("Pacote não contém os dois vídeos reservados")
                results = {
                    identity: evaluate_selected(root, model_card, output, identity)
                    for identity in ("video3", "video4")
                }
            except BaseException:
                raise
        try:
            if set(results) != {"video3", "video4"}:
                raise ValueError("Pacote não contém os dois testes")
            write_json(
                output / "job.json",
                dict(
                    status="completed_requires_scene_review",
                    archive=integrity,
                    videos={
                        name: dict(
                            status=r["status"],
                            target_met=r["target_met"],
                            analyzed_video_seconds=r["analyzed_video_seconds"],
                            aggregate=r["aggregate"],
                        )
                        for name, r in results.items()
                    },
                    scene_review_required=True,
                ),
            )
        except BaseException as error:
            write_json(
                output / "job.json",
                dict(
                    status="interrupted",
                    error_type=type(error).__name__,
                    message=str(error),
                    resume="Execute novamente o mesmo comando; checkpoints serão preservados",
                ),
            )
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument(
        "--model-card",
        type=Path,
        default=Path("configs/models/mootrack360-yolo11l.toml"),
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "job.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Já existe uma avaliação em execução nesta pasta") from error
        try:
            run(
                args.archive.resolve(),
                args.data.resolve(),
                args.model_card.resolve(),
                args.output.resolve(),
            )
        except BaseException as error:
            write_json(
                args.output.resolve() / "job.json",
                dict(
                    status="interrupted",
                    error_type=type(error).__name__,
                    message=str(error),
                    resume="Execute novamente o mesmo comando; checkpoints serão preservados",
                ),
            )
            raise


if __name__ == "__main__":
    main()
