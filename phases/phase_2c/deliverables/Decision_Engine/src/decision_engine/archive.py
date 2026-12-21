"""Content-checked local records. No writes to the reference data or live database."""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock

from .codec import IntegrityError, canonical, digest, strict_loads
from .models import Case, Decision


class Archive:
    """Append-only interface to a local, private SQLite file. No trust in client-supplied paths."""

    def __init__(self, path):
        p = Path(path).expanduser()
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not p.exists():
            os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        if p.is_symlink() or not p.is_file():
            raise ValueError("Đường dẫn nhật ký không phù hợp")
        self.path = p
        self.lock = RLock()
        with self.lock, self._open() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS decisions (decision_id TEXT PRIMARY KEY, payload TEXT NOT NULL, checksum TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS reviews (seq INTEGER PRIMARY KEY, decision_id TEXT REFERENCES decisions, entry TEXT NOT NULL)"
            )

    def _open(self):
        from contextlib import contextmanager

        @contextmanager
        def open_db():
            con = sqlite3.connect(self.path, timeout=15)
            try:
                con.execute("PRAGMA foreign_keys = ON")
                with con:
                    yield con
            finally:
                con.close()

        return open_db()

    def save(self, case: Case, result: Decision):
        data = {
            "case": case.model_dump(mode="json", exclude_unset=True),
            "decision": result.model_dump(mode="json"),
        }
        key = result.decision_id
        checksum = digest(data)
        with self.lock, self._open() as db:
            db.execute(
                "INSERT OR IGNORE INTO decisions VALUES (?,?,?)", (key, canonical(data), checksum)
            )
            if (
                db.execute("SELECT checksum FROM decisions WHERE decision_id=?", (key,)).fetchone()[
                    0
                ]
                != checksum
            ):
                raise IntegrityError("Trùng mã quyết định khác nội dung")

    def read(self, key):
        with self.lock, self._open() as db:
            row = db.execute(
                "SELECT payload,checksum FROM decisions WHERE decision_id=?", (key,)
            ).fetchone()
        if not row:
            raise KeyError("Không tìm thấy quyết định trong kho đã chọn")
        data = strict_loads(row[0])
        if digest(data) != row[1] or data["decision"]["decision_id"] != key:
            raise IntegrityError("Sai dấu kiểm nhật ký")
        return Case.model_validate(data["case"]), Decision.model_validate(data["decision"])

    def keys(self):
        with self.lock, self._open() as db:
            return [
                r[0] for r in db.execute("SELECT decision_id FROM decisions ORDER BY decision_id")
            ]

    def record_review(self, key: str, index: int, reviewer: str, reference: str):
        _, d = self.read(key)
        if not 0 <= index < len(d.review_queue) or not reviewer.strip() or not reference.strip():
            raise ValueError("Thiếu dòng, người xử lý hoặc bằng chứng")
        review = dict(
            issue=index,
            reviewer=reviewer,
            reference=reference,
            recorded_at=datetime.now(UTC).isoformat(),
        )
        with self.lock, self._open() as db:
            db.execute(
                "INSERT INTO reviews(decision_id,entry) VALUES (?,?)", (key, canonical(review))
            )

    def reviews(self, key):
        with self.lock, self._open() as db:
            return [
                strict_loads(x[0])
                for x in db.execute(
                    "SELECT entry FROM reviews WHERE decision_id=? ORDER BY seq", (key,)
                )
            ]
