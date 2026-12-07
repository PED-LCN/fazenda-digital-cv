"""Small MJPEG HTTP endpoint for the latest annotated CV frame."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np


class FrameHub:
    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._frame: bytes | None = None
        self._sequence = 0
        self._status: dict[str, object] = {"available": False}

    def publish(self, image: np.ndarray, status: dict[str, object] | None = None) -> None:
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            return
        with self._condition:
            self._frame = encoded.tobytes()
            self._sequence += 1
            if status is not None:
                self._status = dict(status, available=True)
            self._condition.notify_all()

    def status(self) -> dict[str, object]:
        with self._condition:
            return dict(self._status)

    def next_frame(self, previous: int) -> tuple[int, bytes] | None:
        with self._condition:
            self._condition.wait_for(lambda: self._sequence != previous, timeout=15)
            return (self._sequence, self._frame) if self._frame is not None else None


class MjpegServer:
    def __init__(self, hub: FrameHub, host: str = "127.0.0.1", port: int = 8081) -> None:
        self.hub = hub
        hub_ref = hub

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/status":
                    payload = json.dumps(hub_ref.status(), separators=(",", ":")).encode()
                    self.send_response(200)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if self.path not in ("/", "/stream.mjpg"):
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                sequence = 0
                try:
                    while True:
                        item = hub_ref.next_frame(sequence)
                        if item is None:
                            continue
                        sequence, jpeg = item
                        self.wfile.write(
                            b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                            + str(len(jpeg)).encode()
                            + b"\r\n\r\n"
                            + jpeg
                            + b"\r\n"
                        )
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, _format: str, *_args: object) -> None:
                return

        self._server = ThreadingHTTPServer((host, port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
