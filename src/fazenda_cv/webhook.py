"""Persistent, at-least-once delivery, run separately from video inference."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DEFAULT_CV_WEBHOOK_URL = "https://fazenda-digital-api.onrender.com/api/v1/cv/events"


class EventOutbox:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS outbox (
                event_id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, next_attempt REAL NOT NULL DEFAULT 0,
                delivered INTEGER NOT NULL DEFAULT 0)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(outbox)")}
            for name, declaration in (
                ("last_status", "INTEGER"),
                ("last_error", "TEXT"),
                ("permanent_error", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if name not in columns:
                    db.execute(f"ALTER TABLE outbox ADD COLUMN {name} {declaration}")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def enqueue(self, payload: dict) -> None:
        event_id = payload.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError("event_id é obrigatório")
        if payload.get("schema_version") != 2:
            raise ValueError("Webhook exige schema_version 2")
        encoded = json.dumps(payload, sort_keys=True, allow_nan=False)
        with self.connect() as db:
            existing = db.execute(
                "SELECT payload FROM outbox WHERE event_id=?", (event_id,)
            ).fetchone()
            if existing and existing[0] != encoded:
                raise ValueError("event_id reutilizado com outro payload")
            db.execute(
                "INSERT OR IGNORE INTO outbox(event_id,payload) VALUES (?,?)", (event_id, encoded)
            )

    def deliver_once(
        self, url: str, *, token: str | None = None, now: float | None = None, timeout: float = 5
    ) -> int:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
            raise ValueError("URL HTTP(S) sem credenciais é obrigatória")
        is_loopback = parsed.hostname == "localhost"
        try:
            is_loopback = is_loopback or ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            pass
        if parsed.scheme != "https" and not is_loopback:
            raise ValueError("Endpoints fora da máquina local devem usar HTTPS")
        if not is_loopback and not token:
            raise ValueError("CV_WEBHOOK_TOKEN é obrigatório para endpoints remotos")
        moment = time.time() if now is None else now
        with self.connect() as db:
            rows = db.execute(
                """SELECT event_id,payload,attempts FROM outbox
                WHERE delivered=0 AND permanent_error=0 AND next_attempt<=?
                ORDER BY rowid LIMIT 100""",
                (moment,),
            ).fetchall()
        delivered = 0
        for event_id, payload, attempts in rows:
            headers = {"Content-Type": "application/json", "Idempotency-Key": event_id}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            try:
                request = Request(url, payload.encode(), headers, method="POST")
                with urlopen(request, timeout=timeout) as response:
                    if not 200 <= response.status < 300:
                        raise OSError("Resposta sem confirmação")
            except HTTPError as error:
                code = error.code
                retryable = code in {408, 425, 429} or code >= 500
                reason = f"HTTP {code}"
                if not retryable:
                    with self.connect() as db:
                        db.execute(
                            """UPDATE outbox SET attempts=attempts+1,last_status=?,last_error=?,
                            permanent_error=1 WHERE event_id=?""",
                            (code, reason, event_id),
                        )
                    error.close()
                    continue
                delay = _retry_after(error.headers.get("Retry-After"), moment)
                if delay is None:
                    delay = min(300, 2 ** min(attempts + 1, 9))
                with self.connect() as db:
                    db.execute(
                        """UPDATE outbox SET attempts=attempts+1,next_attempt=?,last_status=?,
                        last_error=?,permanent_error=0 WHERE event_id=?""",
                        (moment + delay, code, reason, event_id),
                    )
                error.close()
            except (OSError, ValueError) as error:
                delay = min(300, 2 ** min(attempts + 1, 9))
                with self.connect() as db:
                    db.execute(
                        """UPDATE outbox SET attempts=attempts+1,next_attempt=?,last_status=NULL,
                        last_error=?,permanent_error=0 WHERE event_id=?""",
                        (moment + delay, type(error).__name__, event_id),
                    )
            else:
                with self.connect() as db:
                    db.execute(
                        """UPDATE outbox SET delivered=1,last_status=?,last_error=NULL
                        WHERE event_id=?""",
                        (response.status, event_id),
                    )
                delivered += 1
        return delivered

    def status(self) -> dict[str, int]:
        with self.connect() as db:
            row = db.execute(
                """SELECT COUNT(*), SUM(delivered), SUM(permanent_error),
                SUM(CASE WHEN delivered=0 AND permanent_error=0 THEN 1 ELSE 0 END)
                FROM outbox"""
            ).fetchone()
        return {
            "total": row[0] or 0,
            "delivered": row[1] or 0,
            "permanent_failures": row[2] or 0,
            "pending_or_retrying": row[3] or 0,
        }

    def retry_permanent(self, event_id: str) -> bool:
        """Explicitly requeue one terminal event after its cause has been corrected."""
        with self.connect() as db:
            cursor = db.execute(
                """UPDATE outbox SET permanent_error=0,next_attempt=0,last_error=NULL,
                last_status=NULL WHERE event_id=? AND delivered=0 AND permanent_error=1""",
                (event_id,),
            )
        return cursor.rowcount == 1

    def list_permanent_failures(self, limit: int = 100) -> list[dict[str, str | int | None]]:
        with self.connect() as db:
            rows = db.execute(
                """SELECT event_id,last_status,last_error FROM outbox
                WHERE delivered=0 AND permanent_error=1 ORDER BY rowid LIMIT ?""",
                (limit,),
            ).fetchall()
        return [
            {"event_id": event_id, "http_status": status, "error": error}
            for event_id, status, error in rows
        ]


def _retry_after(value: str | None, now: float) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, min(300.0, float(value)))
    except ValueError:
        try:
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=UTC)
            return max(0.0, min(300.0, deadline.timestamp() - now))
        except (TypeError, ValueError, OverflowError):
            return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--import-jsonl", type=Path)
    parser.add_argument(
        "--url",
        default=os.environ.get("CV_WEBHOOK_URL", DEFAULT_CV_WEBHOOK_URL),
        help="Endpoint receptor (padrão: API Fazenda Digital; CV_WEBHOOK_URL sobrescreve)",
    )
    parser.add_argument("--once", action="store_true")
    parser.add_argument(
        "--retry-permanent-event",
        help="recoloca na fila um event_id rejeitado permanentemente, após corrigir a causa",
    )
    args = parser.parse_args()
    outbox = EventOutbox(args.database)
    if args.retry_permanent_event and not outbox.retry_permanent(args.retry_permanent_event):
        parser.error("event_id não encontrado em falha permanente")
    if args.import_jsonl:
        with args.import_jsonl.open() as source:
            for line in source:
                if line.strip():
                    outbox.enqueue(json.loads(line))
    hostname = urlparse(args.url).hostname
    local_target = hostname == "localhost"
    try:
        local_target = local_target or ipaddress.ip_address(hostname or "").is_loopback
    except ValueError:
        pass
    if not local_target and not os.environ.get("CV_WEBHOOK_TOKEN"):
        parser.error("Configure CV_WEBHOOK_TOKEN antes de enviar eventos a um servidor remoto")
    try:
        while True:
            count = outbox.deliver_once(args.url, token=os.environ.get("CV_WEBHOOK_TOKEN"))
            print(
                json.dumps(
                    {
                        "delivered_this_run": count,
                        **outbox.status(),
                        "permanent_failure_details": outbox.list_permanent_failures(),
                    }
                ),
                flush=True,
            )
            if args.once:
                break
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
