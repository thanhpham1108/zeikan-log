"""Strict data boundaries. All business decimals use decimal strings or JSON integers."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    WithJsonSchema,
    model_validator,
)


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, validate_default=True, validate_assignment=True
    )


Code = Annotated[StrictStr, Field(min_length=1, max_length=160, pattern=r"^[A-Za-z0-9_:.@/-]+$")]
Nonblank = Annotated[StrictStr, Field(min_length=1, max_length=2048, pattern=r"\S")]
Currency = Annotated[StrictStr, Field(pattern=r"^[A-Z]{3}$")]
Direction = Literal["IMPORT", "EXPORT"]
Stage = Literal["DRAFT", "REVIEW", "PRE_SUBMISSION"]
Applicability = Literal["APPLICABLE", "NOT_APPLICABLE", "UNKNOWN"]
Validation = Literal[
    "PASS", "FAIL", "NOT_EVALUATED", "INSUFFICIENT_INFORMATION", "CONFLICTING_EVIDENCE"
]
Action = Literal["CONTINUE", "WARNING", "BLOCK", "REQUEST_INFORMATION", "HUMAN_REVIEW"]
Verification = Literal["DECLARED", "UNVERIFIED", "VERIFIED", "DISPUTED", "SYNTHETIC"]
SourceStatus = Literal[
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "UNVERIFIED",
    "CONFLICTING_EVIDENCE",
    "SUPERSEDED",
    "REQUIRES_EXPERT_REVIEW",
]
DocState = Literal[
    "REQUIRED",
    "CONDITIONALLY_REQUIRED",
    "PROVIDED_UNVERIFIED",
    "SATISFIED",
    "MISSING",
    "EXPIRED",
    "NOT_APPLICABLE",
    "INSUFFICIENT_INFORMATION",
    "REQUIRES_REVIEW",
]
CalcState = Literal[
    "VERIFIED_CALCULATION",
    "ESTIMATED_CALCULATION",
    "INCOMPLETE",
    "UNSUPPORTED",
    "REQUIRES_EXPERT_REVIEW",
]
DECIMAL_PATTERN = r"^-?(?:0|[1-9][0-9]{0,25})(?:\.[0-9]{1,12})?$"


def as_number(x):
    if isinstance(x, Decimal):
        if not x.is_finite() or abs(x.as_tuple().exponent) > 38:
            raise ValueError("Số thập phân ngoài miền")
        x = format(x, "f")
    if type(x) not in (int, str) or not re.fullmatch(DECIMAL_PATTERN, str(x)):
        raise ValueError(
            "Dùng chuỗi thập phân hữu hạn numeric(38,12) hoặc số nguyên, không dùng float"
        )
    return Decimal(str(x))


def nonnegative(x):
    if x < 0:
        raise ValueError("Không chấp nhận giá trị âm tại chỉ tiêu này")
    return x


def positive(x):
    if x <= 0:
        raise ValueError("Mẫu số, trọng số hoặc tỷ giá phải lớn hơn 0")
    return x


Number = Annotated[
    Decimal,
    BeforeValidator(as_number),
    WithJsonSchema(
        {
            "anyOf": [
                {"type": "string", "pattern": DECIMAL_PATTERN},
                {"type": "integer", "minimum": -(10**26) + 1, "maximum": 10**26 - 1},
            ]
        },
        mode="validation",
    ),
]
Amount = Annotated[Number, AfterValidator(nonnegative)]
Positive = Annotated[Number, AfterValidator(positive)]


def iso_day(x):
    if type(x) is date:
        return x
    if not isinstance(x, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", x):
        raise ValueError("Ngày phải ở định dạng YYYY-MM-DD")
    return date.fromisoformat(x)


Day = Annotated[date, BeforeValidator(iso_day)]


def aware(x):
    if not isinstance(x, (str, datetime)):
        raise ValueError("Thời điểm phải là chuỗi ISO")
    if isinstance(x, str):
        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]{1,6})?)?(Z|[+-][0-9]{2}:[0-9]{2})",
            x,
        ):
            raise ValueError("Thiếu múi giờ hoặc sai ngày")
        x = datetime.fromisoformat(x)
    if x.utcoffset() is None:
        raise ValueError("Cần chỉ rõ múi giờ")
    return x


Instant = Annotated[datetime, BeforeValidator(aware)]


class Absent(Model):
    state: Literal["UNKNOWN", "NOT_APPLICABLE"]


Scalar = StrictBool | StrictInt | Annotated[StrictStr, Field(max_length=8192)] | Absent | None
Facts = dict[Code, Scalar]


class Provenance(Model):
    source: Nonblank
    status: Verification = "DECLARED"
    timestamp: Instant | None = None
    fact_id: Code | None = None
    attribute_id: Code | None = None
    original_value: Scalar = None


class Money(Model):
    amount: Amount | None = None
    currency: Currency | None = None


class Quantity(Model):
    value: Amount | None = None
    unit: Code | None = None


class Party(Model):
    party_id: Code
    role: Literal["IMPORTER", "EXPORTER", "BROKER", "CONSIGNEE", "CONSIGNOR", "OTHER"]
    code: StrictStr | None = None
    name: StrictStr | None = None
    country: StrictStr | None = None


class Shipment(Model):
    package_count: StrictInt | None = None
    package_unit: Code | None = None
    gross_weight: Quantity | None = None
    net_weight: Quantity | None = None
    arrival_date: Day | None = None
    departure_date: Day | None = None
    transport_mode: Code | None = None
    exporting_country: StrictStr | None = None
    destination_country: StrictStr | None = None


class InvoiceLine(Model):
    line_id: Code
    item_id: Code
    quantity: Quantity | None = None
    unit_price: Money | None = None
    price_unit: Code | None = None
    amount: Money | None = None
    simple_price: StrictBool | None = None


class Invoice(Model):
    invoice_id: Code
    invoice_number: StrictStr | None = None
    issue_date: Day | None = None
    incoterm: StrictStr | None = None
    total: Money | None = None
    complete_lines: StrictBool | None = None
    comparable: StrictBool | None = None
    lines: list[InvoiceLine] = Field(default_factory=list, max_length=10000)


class PhaseRow(Model):
    """Additional structured Phase 1 values at the row's own grain."""

    row_id: Code
    table: Code
    item_id: Code | None = None
    attributes: dict[Annotated[StrictStr, Field(pattern=r"^ATTR-[0-9]{4}$")], Scalar]


class Reference(Model):
    ref_id: Code
    version: Code
    source: Nonblank
    valid_from: Day
    valid_to: Day | None = None
    status: Literal["VERIFIED", "UNVERIFIED", "SYNTHETIC", "SUPERSEDED"]

    @model_validator(mode="after")
    def chronological(self):
        if self.valid_to and self.valid_to <= self.valid_from:
            raise ValueError("Khoảng hiệu lực rỗng hoặc đảo")
        return self

    def contains(self, day):
        return (
            day is not None
            and self.valid_from <= day
            and (not self.valid_to or day < self.valid_to)
        )


class FxRate(Reference):
    currency: Currency
    vnd_per_unit: Positive
    basis: Literal["CUSTOMS_WEEK", "CUSTOMS_CROSS", "OTHER"]


TaxKind = Literal["DUTY", "REMEDY", "SCT", "ENV", "VAT"]


class Tariff(Reference):
    kind: TaxKind
    direction: Direction
    hs_code: Annotated[StrictStr, Field(pattern=r"^[0-9]{8}$")]
    hs_version: Code
    item_ids: list[Code] = Field(min_length=1)
    origin: StrictStr | None = None
    regime: Code
    producer: StrictStr | None = None
    method: Literal["AD_VALOREM", "SPECIFIC", "MIXED", "OTHER"]
    percent: Amount | None = None
    per_unit_vnd: Amount | None = None
    unit: Code | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.method == "SPECIFIC" and self.percent is not None:
            raise ValueError("Không dùng thuế suất tỷ lệ cho phương pháp tuyệt đối")
        if self.method == "AD_VALOREM" and (self.per_unit_vnd is not None or self.unit):
            raise ValueError("Thuế tỷ lệ không nhận mức tuyệt đối")
        return self


class Relief(Model):
    kind: Literal["FULL_EXEMPTION", "REDUCTION"]
    approved: StrictBool | None = None
    evidence: Nonblank | None = None
    amount_vnd: Amount | None = None


class TaxChoice(Model):
    kind: TaxKind
    applicability: Applicability = "UNKNOWN"
    rate_ref: Code | None = None
    evidence: Nonblank | None = None
    taxable_quantity: Quantity | None = None
    relief: Relief | None = None


class ValuePlan(Model):
    method: Literal[
        "TRANSACTION",
        "EXPORT_SALE",
        "IDENTICAL",
        "SIMILAR",
        "DEDUCTIVE",
        "COMPUTED",
        "FALLBACK",
        "OTHER",
    ]
    eligible: StrictBool | None = None
    basis_verified: StrictBool | None = None
    evidence: Nonblank | None = None
    price: Money | None = None
    fx_ref: Code | None = None
    adjustments_complete: StrictBool | None = None
    freight: Literal["INCLUDED", "SEPARATE", "NOT_APPLICABLE", "UNKNOWN"] = "UNKNOWN"
    insurance: Literal["INCLUDED", "SEPARATE", "NOT_PURCHASED", "UNKNOWN"] = "UNKNOWN"


class Allocation(Model):
    item_id: Code
    weight: Positive | None = None
    unit: Code | None = None


class Adjustment(Model):
    adjustment_id: Code
    expense_ref: Code
    category: Literal["FREIGHT", "INSURANCE", "ADDITION", "DEDUCTION", "DISCOUNT", "OTHER"]
    operation: Literal["ADD", "DEDUCT"]
    leg: Literal["IMPORT_TO_ENTRY", "EXPORT_DOMESTIC", "EXPORT_INTERNATIONAL", "OTHER"] | None = (
        None
    )
    amount: Money
    basis: Literal[
        "DIRECT",
        "PURCHASE_VALUE",
        "WEIGHT",
        "VOLUME",
        "QUANTITY",
        "CARRIER_TARIFF",
        "INVOICE_VALUE",
    ]
    targets: list[Allocation] = Field(min_length=1)
    included_in_price: StrictBool | None = None
    eligible: StrictBool | None = None
    evidence: Nonblank | None = None
    fx_ref: Code | None = None


class Item(Model):
    item_id: Code
    line_number: StrictStr | None = None
    hs_code: StrictStr | None = None
    hs_version: Code | None = None
    description: StrictStr | None = None
    origin_country: StrictStr | None = None
    quantity_1: Quantity | None = None
    quantity_2: Quantity | None = None
    invoice_amount: Money | None = None
    unit_price: Money | None = None
    price_unit: Code | None = None
    declared_customs_value: Money | None = None
    declared_taxable_quantity: Quantity | None = None
    declared_duty: Money | None = None
    characteristics: Facts = Field(default_factory=dict)
    facts: Facts = Field(default_factory=dict)
    rule_facts: dict[Code, Facts] = Field(default_factory=dict)
    scope_matches: dict[Code, StrictBool | None] = Field(default_factory=dict)
    valuation: ValuePlan | None = None
    taxes: list[TaxChoice] = Field(default_factory=list, max_length=16)
    regime: Code | None = None
    legal_flags: list[Code] = Field(default_factory=list)


class EvidenceLink(Model):
    requirement_id: Code
    item_ids: list[Code] = Field(min_length=1)
    reference: Nonblank | None = None
    verified: StrictBool = False


class Document(Model):
    document_id: Code
    type_code: Code | None = None
    title: StrictStr | None = None
    number: StrictStr | None = None
    issuer: StrictStr | None = None
    issued_on: Day | None = None
    expires_on: Day | None = None
    no_expiry_confirmed: StrictBool = False
    verification: Verification = "UNVERIFIED"
    replacement_of: Code | None = None
    links: list[EvidenceLink] = Field(default_factory=list)
    verification_ref: Nonblank | None = None


class Confirmation(Model):
    confirmation_id: Code
    kind: Literal["REQUIREMENT", "ALTERNATIVE_DOCUMENT", "FACT_CHECK"]
    reference: Nonblank
    reviewer: Nonblank
    recorded_at: Instant
    item_ids: list[Code] = Field(min_length=1)
    requirement_id: Code | None = None
    rule_version: Code | None = None
    document_id: Code | None = None
    valid_on: Day
    confirmed: StrictBool


class Rounding(Model):
    mode: Literal["HALF_UP", "HALF_EVEN", "DOWN"]
    scale: Annotated[StrictInt, Field(ge=0, le=12)]
    policy_ref: Nonblank
    apply_to: Literal["EACH_TAX", "TOTAL_ONLY", "EACH_TAX_AND_TOTAL"]


class Case(Model):
    schema_version: Literal["1.0"] = "1.0"
    case_id: Code
    mode: Literal["RESEARCH", "SYNTHETIC"] = "RESEARCH"
    evaluation_date: Day
    legal_effective_date: Day | None = None
    knowledge_at: Instant | None = None
    direction: Literal["IMPORT", "EXPORT", "IMP", "EXP"] | None = None
    stage: Stage = "DRAFT"
    procedure_code: StrictStr | None = None
    customs_office: StrictStr | None = None
    declaration_number: StrictStr | None = None
    registered_at: Instant | None = None
    amended_at: Instant | None = None
    declared_item_count: StrictInt | None = None
    representative_code: StrictStr | None = None
    hs_version: Code | None = None
    parties: list[Party] = Field(default_factory=list)
    shipment: Shipment | None = None
    invoices: list[Invoice] = Field(default_factory=list, max_length=10000)
    items: list[Item] = Field(default_factory=list, max_length=10000)
    documents: list[Document] = Field(default_factory=list)
    facts: Facts = Field(default_factory=dict)
    attributes: list[PhaseRow] = Field(default_factory=list)
    provenance: dict[StrictStr, Provenance] = Field(default_factory=dict)
    confirmations: list[Confirmation] = Field(default_factory=list)
    fx_rates: list[FxRate] = Field(default_factory=list)
    tariffs: list[Tariff] = Field(default_factory=list)
    adjustments: list[Adjustment] = Field(default_factory=list)
    rounding: Rounding | None = None
    domains: list[Code] | None = None
    calculate: StrictBool = False

    @property
    def trade(self):
        return {"IMP": "IMPORT", "EXP": "EXPORT"}.get(self.direction, self.direction)

    @model_validator(mode="after")
    def identity(self):
        for rows, key in (
            (self.parties, "party_id"),
            (self.invoices, "invoice_id"),
            (self.items, "item_id"),
            (self.documents, "document_id"),
            (self.confirmations, "confirmation_id"),
            (self.attributes, "row_id"),
            (self.adjustments, "adjustment_id"),
            ([*self.fx_rates, *self.tariffs], "ref_id"),
        ):
            keys = [getattr(v, key) for v in rows]
            if len(set(keys)) != len(keys):
                raise ValueError("Trùng định danh " + key)
        if self.mode != "SYNTHETIC" and any(
            t.status == "SYNTHETIC" for t in [*self.fx_rates, *self.tariffs]
        ):
            raise ValueError("Tách tham chiếu giả lập khỏi hồ sơ nghiên cứu")
        for invoice in self.invoices:
            if len(set(row.line_id for row in invoice.lines)) != len(invoice.lines):
                raise ValueError("Trùng khóa dòng hóa đơn")
        for row in self.items:
            if len({s.kind for s in row.taxes}) != len(row.taxes):
                raise ValueError("Cần gộp rõ căn cứ hoặc tách biện pháp trước khi tính")
        if self.domains is not None and not self.domains:
            raise ValueError("Danh sách lĩnh vực rỗng")
        return self


class TraceFact(Model):
    fact_id: str
    path: str
    attribute_id: str | None = None
    original_value: Any = None
    normalized_value: Any = None
    state: Literal["MISSING", "NULL", "EMPTY", "UNKNOWN", "NOT_APPLICABLE", "VALUE", "DISPUTED"]
    source: str
    verification_status: str
    timestamp: str | None = None


class Citation(Model):
    reference_id: str
    document: str
    article: str
    url: str
    effective_from: str | None = None
    effective_to: str | None = None
    claim_vi: str
    limitations_vi: str
    provision_id: str | None = None
    source_sha256: str | None = None


class RuleResult(Model):
    rule_id: str
    rule_version: str
    name_vi: str
    scope: str
    item_id: str | None = None
    applicability: Applicability
    validation: Validation
    action: Action
    severity: str
    verification_status: SourceStatus
    conditions: dict[str, Any] = Field(default_factory=dict)
    fact_ids: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    requirement_ids: list[str] = Field(default_factory=list)
    effective_from: str | None = None
    effective_to: str | None = None
    source_urls: list[str] = Field(default_factory=list)
    explanation_vi: str
    scope_ids: list[str] = Field(default_factory=list)
    exception_ids: list[str] = Field(default_factory=list)


class DocResult(Model):
    requirement_id: str
    rule_id: str
    rule_version: str
    item_id: str
    type_code: str
    name_vi: str
    scope: str
    obligation: DocState
    status: DocState
    document_ids: list[str]
    evidence_ids: list[str]
    missing: list[str]
    explanation_vi: str
    role: str
    candidate: bool = True


class Issue(Model):
    code: str
    item_id: str | None = None
    scope: str | None = None
    message_vi: str
    references: list[str] = Field(default_factory=list)
    severity: str = "HIGH"


class Calculation(Model):
    calculation_id: str
    formula_id: str
    formula_version: str
    item_id: str | None = None
    status: CalcState
    inputs: dict[str, Any]
    reference_versions: dict[str, str]
    intermediate: dict[str, Any]
    rounding: dict[str, Any] | None = None
    amount: str | None = None
    currency: str | None = None
    evidence_ids: list[str]
    missing: list[str]
    explanation_vi: str
    depends_on: list[str] = Field(default_factory=list)


class Decision(Model):
    schema_version: Literal["1.0"] = "1.0"
    decision_id: str
    case_id: str
    engine_version: str
    evaluation_date: date
    legal_effective_date: date | None
    mode: Literal["RESEARCH", "SYNTHETIC", "FIXTURE"]
    overall_status: Literal[
        "BLOCKED", "INSUFFICIENT_INFORMATION", "CONFLICTING_EVIDENCE", "REQUIRES_REVIEW", "PARTIAL"
    ]
    coverage_status: Literal[
        "PARTIAL", "NOT_RESEARCHED", "INSUFFICIENT_INFORMATION", "CONFLICTING_EVIDENCE"
    ]
    evaluated_items: list[dict[str, Any]]
    verified_rules: list[str]
    candidate_rules: list[str]
    validation_results: list[RuleResult]
    required_documents: list[DocResult]
    shipment_checklist: list[dict[str, Any]]
    missing_documents: list[str]
    missing_attributes: list[str]
    calculation_results: list[Calculation]
    applicable_exemptions: list[dict[str, Any]]
    conflicts: list[Issue]
    warnings: list[str]
    legal_references: list[Citation]
    human_review_required: bool
    review_queue: list[Issue]
    data_versions: dict[str, Any]
    audit_reference: str
    fact_trace: list[TraceFact]
    audit: dict[str, Any]
    explanation_vi: str
    authorization: Literal["NO_CUSTOMS_CLEARANCE"] = "NO_CUSTOMS_CLEARANCE"
