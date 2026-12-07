import json
from urllib.request import urlopen

import numpy as np

from fazenda_cv.stream_server import FrameHub, MjpegServer


def test_status_endpoint_returns_latest_frame_metrics():
    hub = FrameHub()
    server = MjpegServer(hub, port=0)
    server.start()
    port = server._server.server_address[1]
    try:
        with urlopen(f"http://127.0.0.1:{port}/status") as response:
            assert response.headers["Cache-Control"] == "no-store"
            assert json.load(response) == {"available": False}

        hub.publish(
            np.zeros((16, 16, 3), dtype=np.uint8),
            {
                "source_id": "camera-demo",
                "frame": 4,
                "detections": 2,
                "entries": 3,
                "exits": 1,
            },
        )

        with urlopen(f"http://127.0.0.1:{port}/status") as response:
            assert response.headers["Content-Type"].startswith("application/json")
            assert json.load(response) == {
                "available": True,
                "source_id": "camera-demo",
                "frame": 4,
                "detections": 2,
                "entries": 3,
                "exits": 1,
            }
    finally:
        server.close()
