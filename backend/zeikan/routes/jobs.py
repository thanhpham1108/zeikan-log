from collections import defaultdict
from hashlib import sha256
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from zeikan import responses as out
from zeikan.contracts import (
    Change,
    Classification,
    Direction,
    DocumentOut,
    FileReview,
    JobIn,
    Status,
)
from zeikan.domain import fail, idempotency, job_for, missing, mutable, record
from zeikan.ingest import ingest, notify_worker
from zeikan.models import Blob, Document, Draft, Job, Occurrence, Source, now
from zeikan.routes.auth import DB, Actor, Editor
from zeikan.storage import MAX_BYTES, MAX_FILES, file_name, read_blob

router = APIRouter(tags=["Hồ sơ và chứng từ"])
Key = Annotated[str | None, Header(alias="Idempotency-Key", max_length=128)]


def job_data(job, draft):
    return dict(
        id=str(job.id),
        code=job.code,
        direction=job.direction,
        business=job.business,
        procedure=job.procedure,
        status=job.status,
        draft_id=str(draft.id),
        revision=draft.revision,
        created_at=job.created_at.isoformat(),
        updated_at=job.updated_at.isoformat(),
    )


@router.post("/jobs", status_code=201, response_model=out.JobInfo)
def create_job(req: JobIn, actor: Editor, db: DB, key: Key = None):
    receipt = idempotency(db, actor, "job", key, req.model_dump())
    if receipt and receipt.result:
        return receipt.result
    job = Job(org_id=actor.org_id, created_by=actor.id, **req.model_dump())
    db.add(job)
    try:
        db.flush()
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23505":
            fail(409, "Mã hồ sơ đã tồn tại trong đơn vị.")
        raise
    draft = Draft(job_id=job.id)
    db.add(draft)
    db.flush()
    result = job_data(job, draft)
    if receipt:
        receipt.result = result
    db.commit()
    return result


@router.get("/dashboard", response_model=out.Dashboard)
def dashboard(actor: Actor, db: DB):
    counts = db.execute(
        select(Job.direction, Job.status, func.count())
        .where(Job.org_id == actor.org_id)
        .group_by(Job.direction, Job.status)
    ).all()
    sizes = dict(IMPORT=0, EXPORT=0)
    states = dict(DRAFT=0, PROCESSING=0, REVIEW=0, COMPLETED=0)
    for direction, state, count in counts:
        sizes[direction] += count
        states[state] += count
    failed = db.scalar(
        select(func.count())
        .select_from(Source)
        .where(Source.org_id == actor.org_id, Source.state == "FAILED", ~Source.ignored)
    )
    return dict(
        total=sum(sizes.values()),
        by_direction=sizes,
        by_status=states,
        failed_files=failed,
        review_jobs=states["REVIEW"],
    )


@router.get("/jobs", response_model=out.JobPage)
def list_jobs(
    actor: Actor,
    db: DB,
    q: str = Query("", max_length=128, pattern=r"^[^\x00]*$"),
    direction: Direction | None = None,
    status: Status | None = None,
    page: int = Query(1, ge=1, le=100000),
    size: int = Query(20, ge=1, le=100),
):
    query = select(Job, Draft).join(Draft).where(Job.org_id == actor.org_id)
    if q.strip():
        query = query.where(
            Job.code.icontains(q.strip(), autoescape=True)
            | Job.business.icontains(q.strip(), autoescape=True)
        )
    if direction:
        query = query.where(Job.direction == direction)
    if status:
        query = query.where(Job.status == status)
    count = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(
        query.order_by(Job.updated_at.desc(), Job.id).offset((page - 1) * size).limit(size)
    )
    return dict(items=[job_data(*r) for r in rows], total=count, page=page, size=size)


def file_data(file):
    return dict(
        id=file.id,
        job_id=file.job_id,
        filename=file.filename,
        state=file.state,
        attempts=file.attempts,
        error=file.error,
        warnings=file.warnings,
        ignored=file.ignored,
    )


@router.get("/jobs/{job_id}", response_model=out.JobDetail)
def job_detail(job_id: UUID, actor: Actor, db: DB):
    job = job_for(db, actor, job_id)
    draft = db.scalar(select(Draft).where(Draft.job_id == job.id))
    sources = list(
        db.scalars(select(Source).where(Source.job_id == job.id).order_by(Source.created_at))
    )
    records = defaultdict(list)
    docs = defaultdict(list)
    for rec in db.scalars(
        select(Occurrence).where(Occurrence.job_id == job.id).order_by(Occurrence.created_at)
    ):
        records[rec.file_id].append(
            dict(id=rec.id, filename=rec.filename, parent_file_id=rec.parent_file_id)
        )
    for doc in db.execute(
        select(
            Document.id,
            Document.file_id,
            Document.kind,
            Document.locator,
            Document.method,
            Document.ignored,
        )
        .where(Document.job_id == job.id)
        .order_by(Document.created_at)
    ):
        docs[doc.file_id].append(dict(doc._mapping))
    return {
        **job_data(job, draft),
        "files": [
            {**file_data(f), "occurrences": records[f.id], "documents": docs[f.id]} for f in sources
        ],
    }


@router.post(
    "/jobs/{job_id}/files",
    status_code=202,
    response_model=out.UploadResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["files"],
                        "properties": {
                            "files": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": MAX_FILES,
                                "items": {"type": "string", "format": "binary"},
                            }
                        },
                    }
                }
            },
        }
    },
)
async def upload_files(job_id: UUID, request: Request, actor: Editor, db: DB, key: Key = None):
    """Tải 1–30 tệp, 20 MiB/tệp và 64 MiB/yêu cầu. Kiểm tra kết quả tiếp nhận từng tệp."""
    # Authentication happens before the first multipart byte is spooled to disk.
    async with request.form(max_files=MAX_FILES, max_fields=0) as form:
        files = form.getlist("files")
        if len(files) != len(form.multi_items()) or not all(
            isinstance(f, UploadFile) for f in files
        ):
            fail(422, "Các tệp phải được gửi qua trường files.")
        return await run_in_threadpool(receive_batch, job_id, files, actor, db, key)


def receive_batch(job_id, files, actor, db, key):
    if not 1 <= len(files) <= MAX_FILES:
        fail(422, "Chọn từ 1 đến 30 tệp.")
    batch = []
    for item in files:
        name = file_name(item.filename or "")
        data = item.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            fail(413, "Một tệp vượt 20 MiB.")
        batch.append((name, data))
    receipt = idempotency(
        db, actor, "upload/" + str(job_id), key, [(n, sha256(b).hexdigest()) for n, b in batch]
    )
    if receipt and receipt.result:
        return receipt.result
    job = job_for(db, actor, job_id, lock=True)
    draft = db.scalar(select(Draft).filter_by(job_id=job.id))
    mutable(draft)
    count = db.scalar(select(func.count()).select_from(Source).filter_by(job_id=job.id))
    if count + len(files) > 150:
        fail(422, "Một hồ sơ nhận tối đa 150 tệp.")
    results = []
    for name, body in batch:
        try:
            results.append(ingest(db, job, name, body))
        except ValueError as exc:
            results.append({"filename": name, "state": "REJECTED", "error": str(exc)})
    if not any("receipt_id" in i for i in results):
        fail(422, {"code": "NO_FILES_ACCEPTED", "files": results})
    record(
        db,
        job,
        draft,
        actor,
        "files.received",
        {"receipts": [i.get("receipt_id") for i in results if "receipt_id" in i]},
    )
    response = dict(files=results, revision=draft.revision, job_id=str(job_id))
    if receipt:
        receipt.result = response
    db.commit()
    notify_worker()
    return response


def file_for(db, actor, file_id):
    file = db.scalar(select(Source).where(Source.id == file_id, Source.org_id == actor.org_id))
    if not file:
        missing()
    return file


@router.get("/tasks/{file_id}", response_model=out.FileState)
def progress(file_id: UUID, actor: Actor, db: DB):
    """The task ID equals the file ID. Polling does not start new OCR jobs."""
    return file_data(file_for(db, actor, file_id))


@router.get(
    "/files/{file_id}/content",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        }
    },
)
def download(file_id: UUID, actor: Actor, db: DB):
    file = file_for(db, actor, file_id)
    blob = db.get(Blob, file.blob_id)
    db.commit()
    return Response(
        read_blob(blob),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.filename, safe="")
        },
    )


def write_file(db, actor, file_id, req):
    file = file_for(db, actor, file_id)
    job = job_for(db, actor, file.job_id, lock=True)
    db.refresh(file, with_for_update=True)
    draft = db.scalar(select(Draft).filter_by(job_id=job.id))
    mutable(draft, req.expected_revision)
    return job, draft, file


@router.post("/tasks/{file_id}/retry", status_code=202, response_model=out.UpdatedFile)
def retry(file_id: UUID, req: Change, actor: Editor, db: DB):
    job, draft, file = write_file(db, actor, file_id, req)
    if file.state != "FAILED" or file.ignored:
        fail(409, "Chỉ thử lại tệp lỗi đang được sử dụng.")
    file.state = "QUEUED"
    file.available_at = now()
    file.attempts = 0
    file.error = None
    record(db, job, draft, actor, "file.retry", {"file_id": str(file.id), "reason": req.reason})
    db.commit()
    notify_worker()
    return {**file_data(file), "revision": draft.revision}


@router.patch("/files/{file_id}", response_model=out.UpdatedFile)
def exclude_file(file_id: UUID, req: FileReview, actor: Editor, db: DB):
    job, draft, file = write_file(db, actor, file_id, req)
    if file.state not in ("READY", "FAILED"):
        fail(409, "Tệp chưa đọc xong.")
    if req.ignored and draft.invoice_id and db.get(Document, draft.invoice_id).file_id == file.id:
        fail(409, "Hãy chọn hóa đơn khác trước khi loại tệp nguồn.")
    file.ignored = req.ignored
    record(
        db,
        job,
        draft,
        actor,
        "file.review",
        {"file_id": str(file.id), "reason": req.reason, "ignored": file.ignored},
    )
    db.commit()
    return {**file_data(file), "revision": draft.revision}


def doc_for(db, actor, doc_id):
    doc = db.scalar(
        select(Document)
        .join(Job, Job.id == Document.job_id)
        .where(Document.id == doc_id, Job.org_id == actor.org_id)
    )
    if not doc:
        missing()
    return doc


@router.get("/documents/{document_id}/observations", response_model=DocumentOut)
def observations(document_id: UUID, actor: Actor, db: DB):
    return doc_for(db, actor, document_id)


@router.patch("/documents/{document_id}", response_model=out.Classified)
def classify(document_id: UUID, req: Classification, actor: Editor, db: DB):
    doc = doc_for(db, actor, document_id)
    job = job_for(db, actor, doc.job_id, lock=True)
    db.refresh(doc)
    draft = db.scalar(select(Draft).filter_by(job_id=job.id))
    mutable(draft, req.expected_revision)
    if doc.id == draft.invoice_id and (req.ignored or req.kind not in (None, "INVOICE")):
        fail(409, "Không thể bỏ hóa đơn đã xác nhận.")
    old = dict(kind=doc.kind, ignored=doc.ignored)
    if req.kind:
        doc.kind = req.kind
    if req.ignored is not None:
        doc.ignored = req.ignored
    record(
        db,
        job,
        draft,
        actor,
        "document.classified",
        dict(
            document_id=str(doc.id),
            previous=old,
            kind=doc.kind,
            ignored=doc.ignored,
            reason=req.reason,
        ),
    )
    db.commit()
    return dict(revision=draft.revision, id=doc.id, kind=doc.kind, ignored=doc.ignored)
