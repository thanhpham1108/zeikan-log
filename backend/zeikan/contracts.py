"""Public JSON contracts for phase one. No values are inferred by Pydantic."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=650)]
Number = Annotated[Decimal, Field(ge=0, max_digits=30, decimal_places=10, allow_inf_nan=False)]
HS = Annotated[str, Field(pattern=r"^[0-9]{8}$")]
Direction = Literal["IMPORT", "EXPORT"]
Status = Literal["DRAFT", "PROCESSING", "REVIEW", "COMPLETED"]
TaskStatus = Literal["QUEUED", "PROCESSING", "READY", "FAILED"]
Kind = Literal[
    "INVOICE",
    "PACKING_LIST",
    "BOOKING",
    "BILL_OF_LADING",
    "ARRIVAL_NOTICE",
    "EDO",
    "SI",
    "VGM",
    "CUSTOMS_DECLARATION",
    "ISF",
    "CONTAINER_DETAIL",
    "WEIGHT_TICKET",
    "WAREHOUSE_RELEASE",
    "PURCHASE_ORDER",
    "ITEM_MASTER",
    "EMAIL",
    "BOM",
    "OTHER",
    "UNKNOWN",
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def valid_text(cls, value):
        if isinstance(value, str) and (
            "\x00" in value or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
        ):
            raise ValueError("Ký tự văn bản không hợp lệ.")
        return value


class LoginIn(Input):
    workspace: Name
    username: Name
    password: SecretStr = Field(min_length=1, max_length=256)


class LoginOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class JobIn(Input):
    code: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_.-][a-zA-Z0-9_. /-]*$")
    business: Name
    direction: Direction
    procedure: Name

    @field_validator("code")
    @classmethod
    def normalize(cls, s):
        return s.strip().upper()


class Header(Input):
    as_of: date | None = None
    container_required: bool | None = None
    permit_required: bool | None = None
    origin_proof_required: bool | None = None
    customs_office: Label | None = None
    exporter_code: Label | None = None
    exporter_address: Label | None = None
    exporter_country: Label | None = None
    importer_code: Label | None = None
    importer_address: Label | None = None
    importer_country: Label | None = None
    invoice_kind: Label | None = None
    incoterm: Label | None = None
    warehouse_code: Label | None = None
    final_place: Label | None = None
    package_unit: Label | None = None
    weight_unit: Label | None = None
    bill_kind: Label | None = None
    booking_number: Label | None = None
    payment_method: Label | None = None
    processing_unit: Label | None = None
    permit_reference: Label | None = None
    origin_proof: Label | None = None
    broker_code: Label | None = None
    shipper: Label | None = None
    consignee: Label | None = None
    invoice_number: Name | None = None
    invoice_date: date | None = None
    exporter: Label | None = None
    importer: Label | None = None
    country_of_origin: Name | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    total_amount: Number | None = None
    total_packages: Number | None = None
    gross_weight: Number | None = None
    net_weight: Number | None = None
    bl_number: Name | None = None
    container_number: Label | None = None
    vessel: Name | None = None
    voyage: Name | None = None
    eta: date | None = None
    etd: date | None = None
    port_of_loading: Name | None = None
    port_of_discharge: Name | None = None


class Item(Input):
    attributes: Label | None = None
    unit2: Label | None = None
    weight_unit: Label | None = None
    quantity2: Number | None = None
    price_basis: Number | None = None
    item_number: Name | None = None
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]
        | None
    ) = None
    quantity: Number | None = None
    unit: Name | None = None
    unit_price: Number | None = None
    amount: Number | None = None
    country_of_origin: Name | None = None
    net_weight: Number | None = None
    gross_weight: Number | None = None


class ItemRead(Item):
    hs_code: HS | None = None


class Revision(Input):
    expected_revision: int = Field(ge=1)


class Change(Revision):
    reason: Reason


class InvoiceSelection(Change):
    document_id: UUID
    replace_lines: bool = False
    other_invoices: Literal["review", "set_aside"] = "review"


class HeaderChange(Change):
    fields: Header


class LineChange(Change):
    fields: Item


class Classification(Change):
    kind: Kind | None = None
    ignored: bool | None = None

    @model_validator(mode="after")
    def has_change(self):
        if self.kind is None and self.ignored is None:
            raise ValueError("Cần phân loại hoặc chọn trạng thái.")
        return self


class FileReview(Change):
    ignored: bool


class HSAsk(Input):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2400)
    ]
    conversation_id: UUID | None = None


class HSApply(Change):
    code: HS
    message_id: UUID | None = None


class Resolve(Change):
    fingerprint: str = Field(pattern="^[0-9a-f]{64}$")


class Observation(BaseModel):
    raw: str
    value: str
    locator: str
    confidence: float | None = Field(description="Độ tin cậy OCR 0–1 khi bộ đọc cung cấp.")


class ClassificationReason(BaseModel):
    reason: str
    supporting_fields: list[str]


class DocumentEvidence(BaseModel):
    kind: str
    method: str
    locator: str
    text: str
    fields: dict[str, Observation]
    lines: list[dict[str, Observation]]
    classification: ClassificationReason
    languages: list[str]


class DocumentOut(BaseModel):
    id: UUID
    file_id: UUID
    job_id: UUID
    kind: str
    locator: str
    method: str
    ignored: bool
    schema_version: int
    extractor: str
    evidence: DocumentEvidence


class IssueOut(BaseModel):
    field: str
    status: Literal["MATCH", "MISMATCH", "MISSING", "REVIEW"]
    message: str
    blocking: bool
    resolvable: bool
    fingerprint: str
    sources: list[dict]
    resolution: str | None = None


class DraftLine(ItemRead):
    id: UUID
    position: int
    provenance: dict


class DraftOut(BaseModel):
    id: UUID
    job_id: UUID
    revision: int
    status: Status
    invoice_id: UUID | None
    header: Header
    provenance: dict
    lines: list[DraftLine]
    issues: list[IssueOut]
    can_complete: bool
