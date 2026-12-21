"""User-private HS conversations, independent of document jobs."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from zeikan.contracts import HS, HSApply, HSAsk
from zeikan.domain import fail, for_change, missing, record
from zeikan.hs import lookup, respond
from zeikan.models import Chat, HSDecision, Message
from zeikan.routes.auth import DB, Actor, Editor, throttle
from zeikan.routes.drafts import PREFIX, ChangeOut, line_for, saved

router = APIRouter(tags=["Tra cứu HS"])
SINCE = date(2022, 12, 30)


class Entry(BaseModel):
    code: HS
    description: str
    source: str
    release: str


class Answer(BaseModel):
    conversation_id: UUID
    message_id: UUID
    answer: str
    questions: list[str]
    candidates: list[Entry]


class ThreadOut(BaseModel):
    id: UUID
    title: str
    created_at: datetime


class Msg(BaseModel):
    id: UUID
    role: str
    content: str
    detail: dict
    created_at: datetime


class DecisionOut(BaseModel):
    id: UUID
    user_id: UUID
    code: HS
    message_id: UUID | None
    reason: str
    evidence: dict
    created_at: datetime


@router.get("/hs/codes/{code}", response_model=Entry)
def code_detail(code: HS, actor: Actor):
    """Tra mã tám chữ số như một chuỗi để bảo toàn số 0 ở đầu."""
    result = lookup(code)
    if not result:
        fail(404, "Mã không có trong danh mục tham khảo đã nạp.")
    return result


def thread(db, actor, thread_id, *, lock=False):
    q = select(Chat).where(Chat.id == thread_id, Chat.user_id == actor.id)
    result = db.scalar(q.with_for_update() if lock else q)
    if result is None:
        missing()
    return result


@router.post("/hs/queries", response_model=Answer, status_code=201)
def ask(req: HSAsk, actor: Actor, db: DB):
    """Tra cứu ngoại tuyến bằng mô tả hoặc mã. Không cần hồ sơ và không đổi dữ liệu khai báo."""
    throttle("ask:" + str(actor.id), 60, 60)
    if req.conversation_id:
        chat = thread(db, actor, req.conversation_id, lock=True)
    else:
        chat = Chat(user_id=actor.id, title=req.question[:110])
        db.add(chat)
        db.flush()
    messages = (
        db.execute(
            select(Message.role, Message.content)
            .where(Message.chat_id == chat.id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(8)
        )
        .mappings()
        .all()
    )
    reply = respond(req.question, [dict(x) for x in reversed(messages)])
    request = Message(chat_id=chat.id, role="user", content=req.question)
    db.add(request)
    db.flush()
    result = Message(
        chat_id=chat.id,
        role="assistant",
        content=reply["answer"],
        detail={"candidates": reply["candidates"], "questions": reply["questions"]},
    )
    db.add(result)
    db.commit()
    return dict(conversation_id=chat.id, message_id=result.id, **reply)


@router.get("/hs/conversations", response_model=list[ThreadOut])
def conversations(
    actor: Actor, db: DB, offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)
):
    return list(
        db.scalars(
            select(Chat)
            .where(Chat.user_id == actor.id)
            .order_by(Chat.created_at.desc(), Chat.id.desc())
            .offset(offset)
            .limit(limit)
        )
    )


@router.get("/hs/conversations/{conversation_id}/messages", response_model=list[Msg])
def messages(
    conversation_id: UUID,
    actor: Actor,
    db: DB,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    thread(db, actor, conversation_id)
    return list(
        db.scalars(
            select(Message)
            .where(Message.chat_id == conversation_id)
            .order_by(Message.created_at, Message.id)
            .offset(offset)
            .limit(limit)
        )
    )


DECISIONS = PREFIX + "/lines/{line_id}/hs-decisions"


@router.post(DECISIONS, response_model=ChangeOut, status_code=201)
def confirm_code(draft_id: UUID, line_id: UUID, req: HSApply, actor: Editor, db: DB):
    """Xác nhận trên đúng một dòng, nhập trực tiếp hoặc chọn một gợi ý của chính mình."""
    job, draft = for_change(db, actor, draft_id, req.expected_revision)
    line = line_for(db, draft, line_id)
    entry = lookup(req.code)
    if not entry:
        fail(422, "Mã chưa có trong danh mục. Cần tra cứu lại.")
    if draft.as_of and draft.as_of < SINCE:
        fail(422, "Ngày khai nằm trước phiên bản danh mục đang dùng.")
    if req.message_id:
        selected = db.scalar(
            select(Message)
            .join(Chat)
            .where(
                Message.id == req.message_id, Message.role == "assistant", Chat.user_id == actor.id
            )
        )
        if not selected:
            missing()
        if not any(c.get("code") == req.code for c in selected.detail.get("candidates", [])):
            fail(422, "Mã chưa được đề xuất trong phản hồi đã chọn.")
    decision = HSDecision(
        line_id=line.id,
        user_id=actor.id,
        message_id=req.message_id,
        code=req.code,
        reason=req.reason,
        evidence=dict(
            entry=entry,
            as_of=draft.as_of.isoformat() if draft.as_of else None,
            item_number=line.item_number,
            description=line.description,
            attributes=line.attributes,
        ),
    )
    db.add(decision)
    db.flush()
    previous = line.hs_code
    line.hs_code = req.code
    line.provenance = {
        **line.provenance,
        "hs_code": dict(
            origin="conversation" if req.message_id else "manual",
            decision_id=str(decision.id),
            user_id=str(actor.id),
            release=entry["release"],
            source=entry["source"],
        ),
    }
    record(
        db,
        job,
        draft,
        actor,
        "hs.confirmed",
        dict(
            line_id=str(line.id),
            decision_id=str(decision.id),
            previous=previous,
            code=req.code,
            reason=req.reason,
        ),
    )
    return saved(db, job, draft, line)


@router.get(DECISIONS, response_model=list[DecisionOut])
def decisions(draft_id: UUID, line_id: UUID, actor: Actor, db: DB):
    from zeikan.domain import context

    _, draft = context(db, actor, draft_id)
    line_for(db, draft, line_id)
    return list(
        db.scalars(
            select(HSDecision)
            .where(HSDecision.line_id == line_id)
            .order_by(HSDecision.created_at.desc())
        )
    )
