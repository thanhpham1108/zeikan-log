"""Wire models for the authenticated job, file and account endpoints."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from zeikan.contracts import Direction, Status, TaskStatus


class Account(BaseModel):
    id: UUID
    username: str
    organization_id: UUID
    role: Literal["editor", "viewer"]


class JobInfo(BaseModel):
    id: UUID
    code: str
    direction: Direction
    business: str
    procedure: str
    status: Status
    draft_id: UUID
    revision: int
    created_at: datetime
    updated_at: datetime


class JobPage(BaseModel):
    items: list[JobInfo]
    total: int
    page: int
    size: int


class Dashboard(BaseModel):
    total: int
    by_direction: dict[Direction, int]
    by_status: dict[Status, int]
    failed_files: int
    review_jobs: int


class FileState(BaseModel):
    id: UUID
    job_id: UUID
    filename: str
    state: TaskStatus
    attempts: int
    error: str | None
    warnings: list[str]
    ignored: bool


class UpdatedFile(FileState):
    revision: int


class Origin(BaseModel):
    id: UUID
    filename: str
    parent_file_id: UUID | None


class DocumentSummary(BaseModel):
    id: UUID
    file_id: UUID
    kind: str
    locator: str
    method: str
    ignored: bool


class FileInfo(FileState):
    occurrences: list[Origin]
    documents: list[DocumentSummary]


class JobDetail(JobInfo):
    files: list[FileInfo]


class Accepted(BaseModel):
    file_id: UUID
    receipt_id: UUID
    filename: str
    duplicate: bool
    state: TaskStatus


class Rejected(BaseModel):
    filename: str
    state: Literal["REJECTED"]
    error: str


class UploadResult(BaseModel):
    job_id: UUID
    revision: int
    files: list[Accepted | Rejected]


class Classified(BaseModel):
    id: UUID
    revision: int
    kind: str
    ignored: bool


class Error(BaseModel):
    detail: str | dict | list[dict] = Field(
        description="Lỗi tổng quát, lỗi nghiệp vụ hoặc các trường cần chỉnh sửa."
    )
