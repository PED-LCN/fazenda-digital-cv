import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fazenda_cv.webhook import DEFAULT_CV_WEBHOOK_URL, EventOutbox, main


def test_erp_default_url_requires_token_before_delivery(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CV_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("CV_WEBHOOK_TOKEN", raising=False)
    monkeypatch.setattr(
        sys,
        "argv",
        ["fazenda-cv-webhook", "--database", str(tmp_path / "queue.db")],
    )

    assert DEFAULT_CV_WEBHOOK_URL == ("https://fazenda-digital-api.onrender.com/api/v1/cv/events")
    with pytest.raises(SystemExit, match="2"):
        main()
    assert "Configure CV_WEBHOOK_TOKEN" in capsys.readouterr().err


def test_retry_restart_and_deduplication(tmp_path):
    received = []
    statuses = [503, 200]

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(
                (
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                    self.headers["Idempotency-Key"],
                    self.headers["Authorization"],
                )
            )
            self.send_response(statuses.pop(0))
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        path = tmp_path / "queue.db"
        payload = {"event_id": "one", "schema_version": 2, "event_type": "passage"}
        queue = EventOutbox(path)
        queue.enqueue(payload)
        queue.enqueue(payload)
        url = f"http://127.0.0.1:{server.server_port}/events"
        assert queue.deliver_once(url, now=0, token="test") == 0
        restarted = EventOutbox(path)
        assert restarted.deliver_once(url, now=1) == 0
        assert restarted.deliver_once(url, now=2, token="test") == 1
        assert restarted.deliver_once(url, now=100) == 0
        assert len(received) == 2
        assert received[0] == received[1] == (payload, "one", "Bearer test")
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def test_conflicting_payload_and_invalid_version(tmp_path):
    queue = EventOutbox(tmp_path / "queue.db")
    queue.enqueue({"event_id": "one", "schema_version": 2})
    with pytest.raises(ValueError, match="outro payload"):
        queue.enqueue({"event_id": "one", "schema_version": 2, "extra": True})
    with pytest.raises(ValueError):
        queue.enqueue({"event_id": "two", "schema_version": 1})


@pytest.mark.parametrize("status", [400, 401, 409])
def test_permanent_http_errors_are_visible_and_not_retried(tmp_path, status):
    requests = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(self.headers.get("Idempotency-Key"))
            self.send_response(status)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        queue = EventOutbox(tmp_path / "queue.db")
        queue.enqueue({"event_id": "bad-event", "schema_version": 2})
        url = f"http://127.0.0.1:{server.server_port}/events"

        assert queue.deliver_once(url, now=0) == 0
        assert queue.status() == {
            "total": 1,
            "delivered": 0,
            "permanent_failures": 1,
            "pending_or_retrying": 0,
        }
        assert queue.deliver_once(url, now=1000) == 0
        assert requests == ["bad-event"]
        with queue.connect() as db:
            row = db.execute("SELECT last_status,last_error,permanent_error FROM outbox").fetchone()
        assert row == (status, f"HTTP {status}", 1)
        assert queue.list_permanent_failures() == [
            {"event_id": "bad-event", "http_status": status, "error": f"HTTP {status}"}
        ]
        assert queue.retry_permanent("bad-event") is True
        assert queue.status()["pending_or_retrying"] == 1
        assert queue.retry_permanent("bad-event") is False
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def test_rate_limit_retry_after_is_respected(tmp_path):
    requests = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(self.headers.get("Idempotency-Key"))
            self.send_response(429 if len(requests) == 1 else 200)
            if len(requests) == 1:
                self.send_header("Retry-After", "17")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        queue = EventOutbox(tmp_path / "queue.db")
        queue.enqueue({"event_id": "limited", "schema_version": 2})
        url = f"http://127.0.0.1:{server.server_port}/events"

        assert queue.deliver_once(url, now=100) == 0
        assert queue.deliver_once(url, now=116) == 0
        assert queue.deliver_once(url, now=117) == 1
        assert requests == ["limited", "limited"]
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def test_remote_http_is_rejected_before_network_call(tmp_path):
    queue = EventOutbox(tmp_path / "queue.db")
    with pytest.raises(ValueError, match="HTTPS"):
        queue.deliver_once("http://example.org/events")
    with pytest.raises(ValueError, match="CV_WEBHOOK_TOKEN"):
        queue.deliver_once("https://example.org/events")
