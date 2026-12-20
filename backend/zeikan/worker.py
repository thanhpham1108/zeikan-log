"""PostgreSQL-backed, at-least-once extraction worker for the single-host phase."""

import base64
import json
import logging
import os
import signal
import subprocess
import sys
import time
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select

from zeikan.config import ROOT, STATE, settings
from zeikan.db import session
from zeikan.domain import record
from zeikan.ingest import ingest, notify_worker
from zeikan.models import Blob, Document, Draft, Job, Source, now
from zeikan.storage import read_blob

log = logging.getLogger("zeikan.worker")
LEASE_SECONDS = 240
MAX_ATTEMPTS = 3
MAX_JOB_FILES = 150


def claim():
    with session() as db:
        file = db.scalar(
            select(Source)
            .where(
                Source.state.in_(("QUEUED", "PROCESSING")),
                Source.available_at <= now(),
                ~Source.ignored,
            )
            .order_by(Source.available_at, Source.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not file:
            return None
        file.lease = uuid4()
        file.state = "PROCESSING"
        file.attempts += 1
        file.available_at = now() + timedelta(seconds=LEASE_SECONDS)
        blob = db.get(Blob, file.blob_id)
        db.commit()
        return file, blob


def extract_limited(name, data):
    # The reader runs without access tokens or database variables. A stuck decoder
    # must not consume a worker indefinitely, including any Tesseract subprocess.
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "LANG", "TESSDATA_PREFIX", "TMPDIR", "LC_ALL")
    }
    env.update(PYTHONPATH=str(ROOT / "backend"), OMP_THREAD_LIMIT="1", OPENBLAS_NUM_THREADS="1")
    engine = settings().get("ZEIKAN_OCR")
    if engine in ("paddle-1.8", "paddle-mlx-6bit"):
        env["ZEIKAN_OCR"] = engine
    proc = subprocess.Popen(
        [sys.executable, "-m", "zeikan.reader"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=ROOT / "backend",
        env=env,
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(name.encode() + b"\n" + data, timeout=155)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        raise ValueError("Quá thời gian đọc tệp. Hãy chia nhỏ tài liệu.") from None
    if proc.returncode:
        raise ValueError("Không thể giải mã tài liệu.")
    result = json.loads(out)
    if "error" in result:
        raise ValueError(result["error"])
    for child in result["attachments"]:
        child["data"] = base64.b64decode(child["data"])
    return result


def ownership(db, task):
    job = db.scalar(select(Job).where(Job.id == task.job_id).with_for_update())
    file = db.scalar(
        select(Source)
        .where(
            Source.id == task.id,
            Source.lease == task.lease,
            Source.state == "PROCESSING",
            Source.available_at > now(),
            ~Source.ignored,
        )
        .with_for_update()
    )
    if not file:
        return None
    draft = db.scalar(select(Draft).filter_by(job_id=job.id))
    if draft.completed_at:
        return None
    return job, draft, file


def save_result(task, result):
    with session() as db:
        claim_data = ownership(db, task)
        if not claim_data:
            return
        job, draft, file = claim_data
        notices = list(result["warnings"])
        for item in result["documents"]:
            db.add(
                Document(
                    file_id=file.id,
                    job_id=job.id,
                    kind=item["kind"],
                    locator=item["locator"],
                    method=item["method"],
                    evidence=item,
                )
            )
        accepted = 0
        if result["attachments"]:
            count = db.scalar(
                select(func.count()).select_from(Source).where(Source.job_id == job.id)
            )
            for item in result["attachments"]:
                if file.depth >= 2 or count >= MAX_JOB_FILES:
                    notices.append("Một số tệp đính kèm vượt giới hạn.")
                    break
                try:
                    child = ingest(db, job, item["name"], item["data"], file)
                    count += int(not child["duplicate"])
                    accepted += 1
                except ValueError as e:
                    notices.append(str(e))
        file.state = "READY"
        file.warnings = list(dict.fromkeys(notices))
        file.error = file.lease = None
        record(
            db,
            job,
            draft,
            None,
            "extraction.ready",
            {
                "file_id": str(file.id),
                "documents": len(result["documents"]),
                "attachments": accepted,
                "attempt": file.attempts,
            },
        )
        db.commit()
        if accepted:
            notify_worker()


def failed(task, reason, *, transient):
    with session() as db:
        state = ownership(db, task)
        if not state:
            return
        job, draft, file = state
        retry = transient and file.attempts < MAX_ATTEMPTS
        file.state = "QUEUED" if retry else "FAILED"
        file.available_at = now() + timedelta(seconds=5 * file.attempts)
        file.error = reason
        file.lease = None
        record(
            db,
            job,
            draft,
            None,
            "extraction.retry" if retry else "extraction.failed",
            {"file_id": str(file.id), "attempt": file.attempts},
        )
        db.commit()


def run_one(reader=extract_limited):
    item = claim()
    if not item:
        return False
    file, blob = item
    try:
        if file.attempts > MAX_ATTEMPTS:
            raise ValueError("Đã hết số lần thử tự động.")
        result = reader(file.filename, read_blob(blob))
        save_result(file, result)
    except ValueError as exc:
        failed(file, str(exc)[:250], transient=False)
    except Exception as exc:
        log.warning("Extraction failure %s for task %s", type(exc).__name__, file.id)
        failed(file, "Lỗi tạm thời khi đọc hoặc lưu tệp.", transient=True)
    return True


def next_check():
    with session() as db:
        next_at = db.scalar(
            select(func.min(Source.available_at)).where(
                Source.state.in_(("QUEUED", "PROCESSING")), ~Source.ignored
            )
        )
        return max(0.1, min(3600, (next_at - now()).total_seconds())) if next_at else 3600


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    wake = STATE / "jobs.wake"
    heartbeat = STATE / "worker.pulse"
    wake.touch(exist_ok=True)
    last = 0
    check = 0
    while True:
        heartbeat.touch()
        try:
            stamp = wake.stat().st_mtime_ns
            if stamp != last or time.monotonic() >= check:
                last = stamp
                if run_one():
                    check = 0
                    continue
                check = time.monotonic() + next_check()
        except Exception as exc:
            log.warning("Worker retry after %s", type(exc).__name__)
            check = time.monotonic() + 10
        time.sleep(1)


if __name__ == "__main__":
    main()
