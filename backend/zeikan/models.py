"""SQL is authoritative for declarations. Extracted evidence remains an independent snapshot."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now():
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


Id = Annotated[UUID, mapped_column(primary_key=True, default=uuid4)]
Created = Annotated[datetime, mapped_column(DateTime(timezone=True), default=now)]
Number = Annotated[Decimal, mapped_column(Numeric(30, 10))]
Payload = Annotated[dict, mapped_column(JSONB, default=dict)]
TenantId = Annotated[UUID, mapped_column(ForeignKey("organizations.id"), index=True)]


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[Id]
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str]


class User(Base):
    __tablename__ = "app_users"
    __table_args__ = (
        UniqueConstraint("org_id", "username"),
        UniqueConstraint("org_id", "id"),
        CheckConstraint("role IN ('editor','viewer')"),
    )
    id: Mapped[Id]
    org_id: Mapped[TenantId]
    username: Mapped[str]
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(default="editor")
    active: Mapped[bool] = mapped_column(default=True)


class Login(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("org_id", "code"),
        UniqueConstraint("org_id", "id"),
        CheckConstraint("direction IN ('IMPORT','EXPORT')"),
        CheckConstraint("status IN ('DRAFT','PROCESSING','REVIEW','COMPLETED')"),
        Index("jobs_worklist", "org_id", "status", "updated_at"),
    )
    id: Mapped[Id]
    org_id: Mapped[TenantId]
    code: Mapped[str] = mapped_column(String(80))
    business: Mapped[str]
    direction: Mapped[str]
    procedure: Mapped[str]
    status: Mapped[str] = mapped_column(default="DRAFT")
    created_at: Mapped[Created]
    updated_at: Mapped[Created]
    created_by: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))


class Blob(Base):
    __tablename__ = "file_blobs"
    __table_args__ = (UniqueConstraint("org_id", "sha256"), UniqueConstraint("org_id", "id"))
    id: Mapped[Id]
    org_id: Mapped[TenantId]
    sha256: Mapped[str] = mapped_column(String(64))
    object_key: Mapped[str] = mapped_column(unique=True)
    size: Mapped[int] = mapped_column(BigInteger)
    media_type: Mapped[str]
    created_at: Mapped[Created]


class Source(Base):
    """One processing unit per unique file in a job. The task doubles as a durable queue row."""

    __tablename__ = "job_files"
    __table_args__ = (
        ForeignKeyConstraint(["org_id", "job_id"], ["jobs.org_id", "jobs.id"]),
        ForeignKeyConstraint(["org_id", "blob_id"], ["file_blobs.org_id", "file_blobs.id"]),
        UniqueConstraint("job_id", "blob_id"),
        UniqueConstraint("job_id", "id"),
        CheckConstraint("state IN ('QUEUED','PROCESSING','READY','FAILED')"),
        Index("job_files_queue", "state", "available_at", "created_at"),
    )
    id: Mapped[Id]
    org_id: Mapped[TenantId]
    job_id: Mapped[UUID]
    blob_id: Mapped[UUID]
    filename: Mapped[str]
    state: Mapped[str] = mapped_column(default="QUEUED")
    created_at: Mapped[Created]
    available_at: Mapped[Created]
    attempts: Mapped[int] = mapped_column(default=0)
    lease: Mapped[UUID | None]
    error: Mapped[str | None]
    warnings: Mapped[list[str]] = mapped_column(JSONB, default=list)
    depth: Mapped[int] = mapped_column(default=0)
    ignored: Mapped[bool] = mapped_column(default=False)


class Occurrence(Base):
    __tablename__ = "file_occurrences"
    __table_args__ = (
        ForeignKeyConstraint(["job_id", "file_id"], ["job_files.job_id", "job_files.id"]),
        ForeignKeyConstraint(["job_id", "parent_file_id"], ["job_files.job_id", "job_files.id"]),
        Index("receipts_job", "job_id", "file_id"),
    )
    id: Mapped[Id]
    job_id: Mapped[UUID]
    file_id: Mapped[UUID]
    parent_file_id: Mapped[UUID | None]
    filename: Mapped[str]
    created_at: Mapped[Created]


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(["job_id", "file_id"], ["job_files.job_id", "job_files.id"]),
        UniqueConstraint("job_id", "id"),
        Index("documents_file", "job_id", "file_id"),
    )
    id: Mapped[Id]
    job_id: Mapped[UUID]
    file_id: Mapped[UUID]
    kind: Mapped[str]
    locator: Mapped[str]
    method: Mapped[str]
    schema_version: Mapped[int] = mapped_column(default=1)
    extractor: Mapped[str] = mapped_column(default="local-v1")
    evidence: Mapped[Payload]
    ignored: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[Created]


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (
        UniqueConstraint("job_id"),
        UniqueConstraint("job_id", "id"),
        ForeignKeyConstraint(["job_id", "invoice_id"], ["documents.job_id", "documents.id"]),
        CheckConstraint("completed_at IS NULL OR invoice_id IS NOT NULL"),
        CheckConstraint("revision > 0"),
    )
    id: Mapped[Id]
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id"))
    revision: Mapped[int] = mapped_column(default=1)
    invoice_id: Mapped[UUID | None]
    as_of: Mapped[date | None]
    container_required: Mapped[bool | None]
    permit_required: Mapped[bool | None]
    origin_proof_required: Mapped[bool | None]
    customs_office: Mapped[str | None]
    exporter_code: Mapped[str | None]
    exporter_address: Mapped[str | None]
    exporter_country: Mapped[str | None]
    importer_code: Mapped[str | None]
    importer_address: Mapped[str | None]
    importer_country: Mapped[str | None]
    invoice_kind: Mapped[str | None]
    incoterm: Mapped[str | None]
    warehouse_code: Mapped[str | None]
    final_place: Mapped[str | None]
    package_unit: Mapped[str | None]
    weight_unit: Mapped[str | None]
    bill_kind: Mapped[str | None]
    booking_number: Mapped[str | None]
    payment_method: Mapped[str | None]
    processing_unit: Mapped[str | None]
    permit_reference: Mapped[str | None]
    origin_proof: Mapped[str | None]
    broker_code: Mapped[str | None]
    shipper: Mapped[str | None]
    consignee: Mapped[str | None]
    invoice_number: Mapped[str | None]
    invoice_date: Mapped[date | None]
    exporter: Mapped[str | None]
    importer: Mapped[str | None]
    country_of_origin: Mapped[str | None]
    currency: Mapped[str | None]
    total_amount: Mapped[Number | None]
    total_packages: Mapped[Number | None]
    gross_weight: Mapped[Number | None]
    net_weight: Mapped[Number | None]
    bl_number: Mapped[str | None]
    container_number: Mapped[str | None]
    vessel: Mapped[str | None]
    voyage: Mapped[str | None]
    eta: Mapped[date | None]
    etd: Mapped[date | None]
    port_of_loading: Mapped[str | None]
    port_of_discharge: Mapped[str | None]
    provenance: Mapped[Payload]
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Line(Base):
    __tablename__ = "line_items"
    __table_args__ = (UniqueConstraint("draft_id", "position"), CheckConstraint("position > 0"))
    id: Mapped[Id]
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id"))
    position: Mapped[int]
    item_number: Mapped[str | None]
    attributes: Mapped[str | None]
    unit2: Mapped[str | None]
    weight_unit: Mapped[str | None]
    quantity2: Mapped[Number | None]
    price_basis: Mapped[Number | None]
    description: Mapped[str | None] = mapped_column(Text)
    hs_code: Mapped[str | None] = mapped_column(String(8))
    quantity: Mapped[Number | None]
    unit: Mapped[str | None]
    unit_price: Mapped[Number | None]
    amount: Mapped[Number | None]
    country_of_origin: Mapped[str | None]
    net_weight: Mapped[Number | None]
    gross_weight: Mapped[Number | None]
    provenance: Mapped[Payload]
    removed: Mapped[bool] = mapped_column(default=False)


class Event(Base):
    __tablename__ = "draft_events"
    __table_args__ = (UniqueConstraint("draft_id", "revision"),)
    id: Mapped[Id]
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id"))
    revision: Mapped[int]
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("app_users.id"))
    action: Mapped[str]
    detail: Mapped[Payload]
    created_at: Mapped[Created]


class Resolution(Base):
    __tablename__ = "issue_responses"
    __table_args__ = (UniqueConstraint("draft_id", "fingerprint"),)
    id: Mapped[Id]
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id"))
    fingerprint: Mapped[str]
    field: Mapped[str]
    reason: Mapped[str]
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))
    created_at: Mapped[Created]


class Chat(Base):
    __tablename__ = "hs_conversations"
    id: Mapped[Id]
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"), index=True)
    title: Mapped[str]
    created_at: Mapped[Created]


class Message(Base):
    __tablename__ = "hs_messages"
    id: Mapped[Id]
    chat_id: Mapped[UUID] = mapped_column(ForeignKey("hs_conversations.id"), index=True)
    role: Mapped[str]
    content: Mapped[str]
    detail: Mapped[Payload]
    created_at: Mapped[Created]


class HSDecision(Base):
    __tablename__ = "hs_decisions"
    id: Mapped[Id]
    line_id: Mapped[UUID] = mapped_column(ForeignKey("line_items.id"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))
    message_id: Mapped[UUID | None] = mapped_column(ForeignKey("hs_messages.id"))
    code: Mapped[str]
    evidence: Mapped[Payload]
    reason: Mapped[str]
    created_at: Mapped[Created]


class Receipt(Base):
    __tablename__ = "request_receipts"
    __table_args__ = (UniqueConstraint("user_id", "operation", "key"),)
    id: Mapped[Id]
    user_id: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))
    operation: Mapped[str]
    key: Mapped[str]
    fingerprint: Mapped[str]
    result: Mapped[Payload]
    created_at: Mapped[Created]
