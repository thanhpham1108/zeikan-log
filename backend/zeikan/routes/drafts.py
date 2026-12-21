"""Declaration review. Raw evidence is immutable, corrections belong to the draft."""

from collections import Counter
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, text

from zeikan.contracts import (
    Change,
    DraftOut,
    Header,
    HeaderChange,
    InvoiceSelection,
    IssueOut,
    ItemRead,
    LineChange,
    Resolve,
    Revision,
    Status,
)
from zeikan.domain import context, documents_for, fail, for_change, lines_for, missing, record
from zeikan.models import Draft, Event, Job, Line, Resolution, now
from zeikan.routes.auth import DB, Actor, Editor
from zeikan.rules import (
    LINE_REQUIRED,
    PROFILES,
    check,
    header_data,
    header_sources,
    line_data,
    normalized,
)

router = APIRouter(tags=["Tờ khai nháp"])
PREFIX = "/drafts/{draft_id}"


class ChangeOut(BaseModel):
    revision: int
    status: Status
    line_id: UUID | None = None


class HistoryEntry(BaseModel):
    revision: int
    created_at: datetime
    user_id: UUID | None
    action: str
    detail: dict


class CandidateInvoice(BaseModel):
    document_id: UUID
    file_id: UUID
    locator: str
    fields: dict
    line_count: int
    selected: bool
    similar_to: list[UUID]


class MappingOut(BaseModel):
    revision: int
    invoices: list[CandidateInvoice]
    header: dict[str, list[dict]]


class ProfilesOut(BaseModel):
    version: str
    required_header: dict[str, list[str]]
    required_item: list[str]
    conditions: dict[str, str]
    invoices_per_draft: int


class Preview(BaseModel):
    field: str
    status: str
    message: str


class AlertOut(BaseModel):
    job_id: UUID
    code: str
    draft_id: UUID
    revision: int
    blocking: dict[str, int]
    examples: list[Preview]


def saved(db, job, draft, line=None):
    result = ChangeOut(
        revision=draft.revision, status=job.status, line_id=line.id if line else None
    )
    db.commit()
    return result


def line_for(db, draft, line_id):
    row = db.scalar(
        select(Line).where(Line.draft_id == draft.id, Line.id == line_id, ~Line.removed)
    )
    if row is None:
        missing()
    return row


def next_position(db, draft):
    return (db.scalar(select(func.max(Line.position)).where(Line.draft_id == draft.id)) or 0) + 1


def snapshot(db, job, draft):
    lines = lines_for(db, draft)
    issues = check(db, job, draft, lines, documents_for(db, job))
    return DraftOut(
        id=draft.id,
        job_id=job.id,
        revision=draft.revision,
        status=job.status,
        invoice_id=draft.invoice_id,
        header=header_data(draft),
        provenance=draft.provenance,
        lines=[
            dict(id=x.id, position=x.position, provenance=x.provenance, **line_data(x))
            for x in lines
        ],
        issues=issues,
        can_complete=not draft.completed_at and not any(i["blocking"] for i in issues),
    )


@router.get("/rules", response_model=ProfilesOut)
def rules(actor: Actor):
    """Hai tình huống đường biển của bản mô phỏng. Các cờ áp dụng phải được người lập xác nhận."""
    return dict(
        version="sea-1",
        required_header=PROFILES,
        required_item=LINE_REQUIRED,
        conditions={
            "container_required": "container_number",
            "permit_required": "permit_reference",
            "origin_proof_required": "origin_proof",
            "bl_number": "bill_kind",
        },
        invoices_per_draft=1,
    )


@router.get("/dashboard/alerts", response_model=list[AlertOut], tags=["Hồ sơ và chứng từ"])
def dashboard_alerts(
    actor: Actor, db: DB, offset: int = Query(0, ge=0), size: int = Query(3, ge=1, le=5)
):
    """Các hồ sơ đang rà soát, số lỗi chặn theo loại và tối đa ba vị trí cần chú ý mỗi hồ sơ."""
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    page = db.execute(
        select(Job, Draft)
        .join(Draft)
        .where(Job.org_id == actor.org_id, Job.status == "REVIEW")
        .order_by(Job.updated_at.desc(), Job.id)
        .offset(offset)
        .limit(size)
    ).all()
    result = []
    for job, draft in page:
        issues = check(db, job, draft, lines_for(db, draft), documents_for(db, job))
        blocking = [i for i in issues if i["blocking"]]
        result.append(
            dict(
                job_id=job.id,
                code=job.code,
                draft_id=draft.id,
                revision=draft.revision,
                blocking=Counter(i["status"] for i in blocking),
                examples=blocking[:3],
            )
        )
    return result


@router.get(PREFIX, response_model=DraftOut)
def read_draft(draft_id: UUID, response: Response, actor: Actor, db: DB):
    job, draft = context(db, actor, draft_id, lock=True)
    result = snapshot(db, job, draft)
    response.headers["ETag"] = f'"{draft.revision}"'
    return result


@router.get(PREFIX + "/issues", response_model=list[IssueOut])
def list_issues(draft_id: UUID, actor: Actor, db: DB, blocking_only: bool = False):
    job, draft = context(db, actor, draft_id, lock=True)
    return [
        i
        for i in check(db, job, draft, lines_for(db, draft), documents_for(db, job))
        if i["blocking"] or not blocking_only
    ]


@router.get(PREFIX + "/history", response_model=list[HistoryEntry])
def history(
    draft_id: UUID,
    actor: Actor,
    db: DB,
    before: int | None = Query(None, gt=0),
    limit: int = Query(50, ge=1, le=100),
):
    context(db, actor, draft_id)
    q = select(Event).where(Event.draft_id == draft_id)
    if before:
        q = q.where(Event.revision < before)
    return list(db.scalars(q.order_by(Event.revision.desc()).limit(limit)))


@router.get(PREFIX + "/mapping", response_model=MappingOut)
def mapping(draft_id: UUID, actor: Actor, db: DB):
    """Đề xuất đối chiếu phiên bản trùng số hóa đơn. Không gom hoặc xóa chứng từ."""
    job, draft = context(db, actor, draft_id, lock=True)
    docs = documents_for(db, job)
    invoices = [d for d in docs if d.kind == "INVOICE"]
    numbers = {
        i.id: normalized(
            "invoice_number", i.evidence.get("fields", {}).get("invoice_number", {}).get("value")
        )
        for i in invoices
    }
    return dict(
        revision=draft.revision,
        header=header_sources(docs, draft.invoice_id),
        invoices=[
            dict(
                document_id=i.id,
                file_id=i.file_id,
                locator=i.locator,
                fields=i.evidence.get("fields", {}),
                line_count=len(i.evidence.get("lines", [])),
                selected=draft.invoice_id == i.id,
                similar_to=[
                    k for k, v in numbers.items() if v and v == numbers[i.id] and k != i.id
                ],
            )
            for i in invoices
        ],
    )


def convert(model, key, value):
    if key not in model.model_fields or value in (None, ""):
        return None
    try:
        return getattr(model.model_validate({key: value}), key)
    except (ValidationError, ValueError, OverflowError):
        return None


def assign_header(draft, docs, invoice):
    # Refresh only values previously imported. Explicit edits, including clearing a field, take precedence.
    sources = dict(draft.provenance)
    for key, ref in list(sources.items()):
        if ref.get("origin") == "document":
            setattr(draft, key, None)
            del sources[key]
    for key, options in header_sources(docs, invoice.id).items():
        if key in sources:
            continue
        selected = next((o for o in options if o["document_id"] == str(invoice.id)), None)
        if not selected and len({normalized(key, o["value"]) for o in options}) != 1:
            continue
        selected = selected or options[0]
        value = convert(Header, key, selected["value"])
        if value is None:
            continue
        setattr(draft, key, value)
        sources[key] = {"origin": "document", **selected}
    draft.provenance = sources


def import_lines(db, draft, invoice):
    start = next_position(db, draft)
    for row, fields in enumerate(invoice.evidence.get("lines", [])):
        data = {}
        provenance = {}
        for key, field in fields.items():
            value = convert(ItemRead, key, field.get("value"))
            if value is None:
                continue
            data[key] = value
            provenance[key] = {
                "origin": "document",
                "document_id": str(invoice.id),
                "row": row + 1,
                **field,
            }
        db.add(Line(draft_id=draft.id, position=start + row, provenance=provenance, **data))


@router.post(PREFIX + "/invoice", response_model=ChangeOut)
def confirm_invoice(draft_id: UUID, req: InvoiceSelection, actor: Editor, db: DB):
    """Chọn một hóa đơn. Đổi hóa đơn có dòng hàng cần replace_lines. Các bản khác mặc định chờ rà soát."""
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    docs = documents_for(db, job)
    invoice = next((d for d in docs if d.id == req.document_id and d.kind == "INVOICE"), None)
    if invoice is None:
        fail(422, "Cần hóa đơn đang dùng thuộc hồ sơ này.")
    previous = draft.invoice_id
    removed = []
    aside = []
    if previous != invoice.id or req.replace_lines:
        old = lines_for(db, draft)
        if old and not req.replace_lines:
            fail(409, "Cần xác nhận thay các dòng hiện có bằng replace_lines.")
        for line in old:
            line.removed = True
            removed.append(str(line.id))
        import_lines(db, draft, invoice)
    if req.other_invoices == "set_aside":
        for doc in docs:
            if doc.kind == "INVOICE" and doc.id != invoice.id:
                doc.ignored = True
                aside.append(str(doc.id))
    before = header_data(draft)
    draft.invoice_id = invoice.id
    assign_header(draft, docs, invoice)
    record(
        db,
        job,
        draft,
        actor,
        "invoice.selected",
        dict(
            reason=req.reason,
            document_id=str(invoice.id),
            previous=str(previous) if previous else None,
            set_aside=aside,
            removed_lines=removed,
            header_before=before,
            header_after=header_data(draft),
        ),
    )
    return saved(db, job, draft)


def apply_edits(target, fields, actor):
    changes = fields.model_dump(exclude_unset=True)
    if not changes:
        fail(422, "Chưa chọn trường cần chỉnh sửa.")
    sources = dict(target.provenance)
    for key, value in changes.items():
        setattr(target, key, value)
        sources[key] = {"origin": "manual", "user_id": str(actor.id)}
    target.provenance = sources
    return fields.model_dump(mode="json", exclude_unset=True)


def invalidate_hs(line):
    if line.provenance.get("hs_code", {}).get("decision_id"):
        line.provenance = {**line.provenance, "hs_code": {"origin": "needs_reconfirmation"}}


@router.patch(PREFIX, response_model=ChangeOut)
def edit_header(draft_id: UUID, req: HeaderChange, actor: Editor, db: DB):
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    before = header_data(draft)
    updates = apply_edits(draft, req.fields, actor)
    if "as_of" in updates and before["as_of"] != updates["as_of"]:
        for line in lines_for(db, draft):
            invalidate_hs(line)
    record(
        db,
        job,
        draft,
        actor,
        "header.changed",
        dict(reason=req.reason, fields=updates, previous={key: before[key] for key in updates}),
    )
    return saved(db, job, draft)


@router.post(PREFIX + "/lines", response_model=ChangeOut, status_code=201)
def add_line(draft_id: UUID, req: LineChange, actor: Editor, db: DB):
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    line = Line(draft_id=draft_id, position=next_position(db, draft), provenance={})
    updates = apply_edits(line, req.fields, actor)
    db.add(line)
    db.flush()
    record(
        db,
        job,
        draft,
        actor,
        "line.created",
        dict(line_id=str(line.id), reason=req.reason, fields=updates),
    )
    return saved(db, job, draft, line)


@router.patch(PREFIX + "/lines/{line_id}", response_model=ChangeOut)
def edit_line(draft_id: UUID, line_id: UUID, req: LineChange, actor: Editor, db: DB):
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    line = line_for(db, draft, line_id)
    before = line_data(line)
    updates = apply_edits(line, req.fields, actor)
    if any(
        key in updates and before[key] != updates[key]
        for key in ("item_number", "description", "attributes")
    ):
        invalidate_hs(line)
    record(
        db,
        job,
        draft,
        actor,
        "line.changed",
        dict(
            line_id=str(line.id),
            reason=req.reason,
            fields=updates,
            previous={k: before[k] for k in updates},
        ),
    )
    return saved(db, job, draft, line)


@router.post(PREFIX + "/lines/{line_id}/remove", response_model=ChangeOut)
def remove_line(draft_id: UUID, line_id: UUID, req: Change, actor: Editor, db: DB):
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    line = line_for(db, draft, line_id)
    line.removed = True
    record(
        db,
        job,
        draft,
        actor,
        "line.removed",
        dict(line_id=str(line.id), reason=req.reason, previous=line_data(line)),
    )
    return saved(db, job, draft, line)


@router.post(PREFIX + "/issues/responses", response_model=ChangeOut)
def resolve(draft_id: UUID, req: Resolve, actor: Editor, db: DB):
    """Xác nhận riêng một chênh lệch có thể giải trình. Thay đổi dữ liệu liên quan sẽ tạo mã mới."""
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    issues = check(db, job, draft, lines_for(db, draft), documents_for(db, job))
    conflict = next(
        (
            i
            for i in issues
            if i["fingerprint"] == req.fingerprint and i["resolvable"] and i["blocking"]
        ),
        None,
    )
    if not conflict:
        fail(409, "Chênh lệch đã thay đổi hoặc cần bổ sung dữ liệu trực tiếp.")
    db.add(
        Resolution(
            draft_id=draft_id,
            fingerprint=req.fingerprint,
            field=conflict["field"],
            reason=req.reason,
            user_id=actor.id,
        )
    )
    record(
        db,
        job,
        draft,
        actor,
        "issue.resolved",
        dict(
            fingerprint=req.fingerprint,
            reason=req.reason,
            field=conflict["field"],
            message=conflict["message"],
        ),
    )
    return saved(db, job, draft)


@router.post(PREFIX + "/complete", response_model=ChangeOut)
def complete(draft_id: UUID, req: Revision, actor: Editor, db: DB):
    """Chốt trạng thái nội bộ của bản nháp. Không truyền tờ khai."""
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    issues = check(db, job, draft, lines_for(db, draft), documents_for(db, job))
    blockers = [i for i in issues if i["blocking"]]
    if blockers:
        fail(422, {"code": "NEEDS_REVIEW", "issues": blockers})
    draft.completed_at = now()
    record(db, job, draft, actor, "draft.completed", {"profile": "sea-1"})
    return saved(db, job, draft)


@router.post(PREFIX + "/reopen", response_model=ChangeOut)
def reopen(draft_id: UUID, req: Change, actor: Editor, db: DB):
    job, draft = context(db, actor, draft_id, lock=True)
    if draft.revision != req.expected_revision or not draft.completed_at:
        fail(409, "Bản nháp đã đổi hoặc chưa hoàn tất.")
    draft.completed_at = None
    record(db, job, draft, actor, "draft.reopened", dict(reason=req.reason))
    return saved(db, job, draft)
