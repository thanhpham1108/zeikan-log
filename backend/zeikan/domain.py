"""Serialization points for one job. All writers take the same parent row lock first."""

import hashlib
import json
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from zeikan.models import Document, Draft, Event, Job, Line, Receipt, Source, User, now


def fail(status: int, detail):
    raise HTTPException(status, detail)


def missing():
    fail(404, "Không tìm thấy dữ liệu trong đơn vị này.")


def job_for(db: Session, user: User, job_id: UUID, *, lock: bool = False) -> Job:
    q = select(Job).where(Job.id == job_id, Job.org_id == user.org_id)
    job = db.scalar(q.with_for_update() if lock else q)
    if not job:
        missing()
    return job


def context(db, user, draft_id, *, lock=False):
    q = (
        select(Job, Draft)
        .join(Draft, Draft.job_id == Job.id)
        .where(Job.org_id == user.org_id, Draft.id == draft_id)
    )
    row = db.execute(q.with_for_update(of=Job) if lock else q).first()
    if row is None:
        missing()
    job, draft = row
    # After waiting on another writer, reload the child snapshot in READ COMMITTED.
    if lock:
        db.refresh(draft)
    return job, draft


def mutable(draft, revision=None):
    if revision is not None and draft.revision != revision:
        fail(409, {"code": "STALE_REVISION", "current_revision": draft.revision})
    if draft.completed_at:
        fail(409, "Nháp đã hoàn tất. Hãy mở lại trước khi chỉnh sửa.")


def for_change(db, user, draft_id, revision):
    job, draft = context(db, user, draft_id, lock=True)
    mutable(draft, revision)
    return job, draft


def lines_for(db, draft):
    return list(
        db.scalars(
            select(Line).where(Line.draft_id == draft.id, ~Line.removed).order_by(Line.position)
        )
    )


def documents_for(db, job):
    return list(
        db.scalars(
            select(Document)
            .join(Source, Source.id == Document.file_id)
            .where(Document.job_id == job.id, ~Source.ignored, ~Document.ignored)
            .order_by(Document.created_at, Document.id)
        )
    )


def record(db, job, draft, user, action, detail):
    draft.revision += 1
    job.updated_at = now()
    if draft.completed_at:
        job.status = "COMPLETED"
    else:
        active = db.scalar(
            select(Source.id)
            .where(
                Source.job_id == job.id, ~Source.ignored, Source.state.in_(["QUEUED", "PROCESSING"])
            )
            .limit(1)
        )
        job.status = "PROCESSING" if active else "REVIEW"
    db.add(
        Event(
            draft_id=draft.id,
            revision=draft.revision,
            user_id=user.id if user else None,
            action=action,
            detail=detail,
        )
    )


def fingerprint(obj):
    return hashlib.sha256(
        json.dumps(
            obj, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":")
        ).encode()
    ).hexdigest()


def idempotency(db, user, operation, key, data):
    if not key:
        return None
    if not 1 <= len(key) <= 128 or not key.isascii() or not key.isprintable():
        fail(400, "Khóa gửi lại không hợp lệ.")
    identity = (str(user.id), operation, key)
    # Only serialize retries for this caller and operation, even before a record exists.
    lock = int.from_bytes(bytes.fromhex(fingerprint(identity))[:8], byteorder="big", signed=True)
    db.execute(select(func.pg_advisory_xact_lock(lock)))
    existing = db.scalar(select(Receipt).filter_by(user_id=user.id, operation=operation, key=key))
    digest = fingerprint(data)
    if existing:
        if existing.fingerprint != digest:
            fail(409, "Khóa gửi lại đã được dùng với nội dung khác.")
        return existing
    row = Receipt(user_id=user.id, operation=operation, key=key, fingerprint=digest, result={})
    db.add(row)
    return row
