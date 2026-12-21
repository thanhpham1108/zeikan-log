"""Validated, versioned, bounded declarative rule registry."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import Field

from .conditions import InvalidRule, inspect_expr, topological
from .models import Action, Code, Day, Model, Nonblank, SourceStatus


class ExceptionSpec(Model):
    exception_id: Code
    condition_id: Code
    evidence_id: Code
    description_vi: Nonblank
    condition: dict[str, Any]


class RequirementSpec(Model):
    requirement_id: Code
    type_code: Code
    name_vi: Nonblank
    scope: Code
    role: Code
    evidence_id: Code
    condition: dict[str, Any] | None = None
    condition_id: Code | None = None
    alternative_vi: str | None = None
    timing_vi: str | None = None
    issuer_vi: str | None = None
    validity_vi: str | None = None


class Rule(Model):
    schema_version: Literal["1.0"] = "1.0"
    rule_id: Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{2,95}$")]
    rule_version: Code
    rule_type: Literal[
        "MANDATORY",
        "FORMAT_VALIDATION",
        "REFERENCE_VALIDATION",
        "CONDITIONAL",
        "CROSS_FIELD",
        "CALCULATION",
        "REGULATORY_APPLICABILITY",
        "DOCUMENT_REQUIREMENT",
        "EXEMPTION",
        "CONFLICT_DETECTION",
        "WORKFLOW",
        "HUMAN_REVIEW",
    ]
    name_vi: Nonblank
    description_vi: Nonblank
    business_scope: Code
    applicable_trade_directions: list[Literal["IMPORT", "EXPORT"]] = Field(
        min_length=1, max_length=2
    )
    required_facts: list[str]
    attribute_ids: list[str]
    applicability_conditions: dict[str, Any] | None
    validation_conditions: dict[str, Any] | None
    action: Action
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
    exceptions: list[ExceptionSpec]
    dependencies: list[str]
    effective_from: Day | None
    effective_to: Day | None
    legal_reference_ids: list[str]
    verification_status: SourceStatus
    execution_method: Literal[
        "DATABASE_CONSTRAINT",
        "APPLICATION_CODE",
        "DECISION_TABLE",
        "REFERENCE_LOOKUP",
        "STRUCTURED_RULE",
        "HUMAN_REVIEW",
    ]
    volatility: Literal["STABLE", "PERIODIC", "DYNAMIC"]
    authority: Literal[
        "LEGAL_REQUIREMENT",
        "TECHNICAL_SPECIFICATION",
        "BUSINESS_POLICY",
        "DATA_INTEGRITY",
        "RECOMMENDATION",
    ]
    reference_strategy: Literal[
        "LOCAL", "VERSIONED_LOCAL", "VERIFIED_CACHE", "EXTERNAL_LOOKUP", "NOT_APPLICABLE"
    ]
    enforcement_stage: Code
    pseudocode: Nonblank
    error_vi: Nonblank
    evidence: Nonblank
    handler: Code
    domain: Code | None = None
    requirement_type: Code | None = None
    requirements: list[RequirementSpec] = Field(default_factory=list)
    primary_ids: list[str] = Field(default_factory=list)
    source_version_id: Code | None = None
    temporal_status: str | None = None
    trigger_id: Code | None = None
    known_from: str | None = None
    known_to: str | None = None
    status: Literal["ACTIVE", "PENDING", "SUPERSEDED", "INACTIVE"] = "ACTIVE"
    examples: dict[str, Any] = Field(default_factory=dict)

    @property
    def key(self):
        return self.rule_id + "@" + self.rule_version

    def effective(self, day):
        return (
            day is not None
            and (self.effective_from is None or self.effective_from <= day)
            and (self.effective_to is None or day < self.effective_to)
        )


class Registry:
    def __init__(self, rules, *, attributes, facts, evidence, domains, handlers, document_types):
        self.rules = {}
        self.versions = defaultdict(list)
        self.by_source = defaultdict(list)
        self.attrs = attributes
        self.facts = facts
        self.evidence = evidence
        graph = {}
        owners = {}
        for row in rules:
            rule = Rule.model_validate(row)

            def require(ok, reason, rule=rule):
                if not ok:
                    raise InvalidRule(f"{rule.key} · {reason}")

            require(rule.key not in self.rules, "Phiên bản bị trùng")
            require(rule.handler in handlers, "Không có bộ xử lý")
            require(
                not rule.effective_to
                or (rule.effective_from and rule.effective_to > rule.effective_from),
                "Kỳ hiệu lực không hợp lệ",
            )
            require(
                len(set(rule.applicable_trade_directions)) == len(rule.applicable_trade_directions),
                "Chiều hàng bị lặp",
            )
            require(set(rule.attribute_ids) <= set(attributes), "Sai khóa Phase 1")
            require(all(x in evidence for x in rule.legal_reference_ids), "Thiếu căn cứ")
            require(
                set(rule.primary_ids) <= set(rule.legal_reference_ids), "Căn cứ chính không tồn tại"
            )
            require(set(rule.required_facts) <= set(facts), "Trường điều kiện không tồn tại")
            if rule.authority == "LEGAL_REQUIREMENT":
                require(
                    bool(rule.primary_ids) and rule.effective_from is not None,
                    "Thiếu chứng cứ, ngày áp dụng",
                )
                require(
                    rule.action != "BLOCK" and rule.verification_status != "VERIFIED",
                    "Phạm vi này không có duyệt pháp lý",
                )
            if rule.verification_status != "VERIFIED":
                require(rule.action != "BLOCK", "Ứng viên không được chặn")
            if rule.handler == "regulatory":
                require(
                    rule.domain in domains
                    and rule.source_version_id
                    and rule.trigger_id
                    and rule.applicability_conditions,
                    "Thiếu miền, phiên bản hoặc điều kiện",
                )
                self.by_source[rule.source_version_id].append(rule)
            conditions = [rule.applicability_conditions, rule.validation_conditions]
            used = set()
            seen = set()
            for link in [*rule.requirements, *rule.exceptions]:
                key = (
                    link.requirement_id if isinstance(link, RequirementSpec) else link.exception_id
                )
                require(
                    key not in seen and owners.setdefault(key, rule.rule_id) == rule.rule_id,
                    "Khóa con trùng hoặc sai cha",
                )
                seen.add(key)
                require(
                    link.evidence_id in rule.legal_reference_ids, "Căn cứ nhánh không được khai báo"
                )
                if isinstance(link, RequirementSpec):
                    require(link.type_code in document_types, "Sai mã chứng từ")
                conditions.append(link.condition)
            for expr in conditions:
                if expr is not None:
                    used.update(inspect_expr(expr, facts))
            require(used <= set(rule.required_facts), "Thiếu khai báo dữ kiện dùng trong biểu thức")
            if rule.handler == "validation" and rule.execution_method == "STRUCTURED_RULE":
                require(rule.validation_conditions is not None, "Thiếu điều kiện kiểm tra")
            self.rules[rule.key] = rule
            self.versions[rule.rule_id].append(rule)
            if rule.rule_id in graph:
                require(
                    graph[rule.rule_id] == rule.dependencies,
                    "Phụ thuộc thay đổi giữa hai phiên bản",
                )
            graph[rule.rule_id] = rule.dependencies
        self.order = topological(graph)
        for name, versions in self.versions.items():
            active = sorted(
                (v for v in versions if v.status in ("ACTIVE", "PENDING")),
                key=lambda v: v.effective_from or date.min,
            )
            for i, r in enumerate(active):
                for other in active[i + 1 :]:
                    if (
                        not r.effective_to or (other.effective_from or date.min) < r.effective_to
                    ) and set(r.applicable_trade_directions) & set(
                        other.applicable_trade_directions
                    ):
                        raise InvalidRule("Kỳ hiệu lực chồng lấn " + name)

    def get(self, name):
        return self.versions[name][0]

    def for_date(self, day, trade):
        for key in self.order:
            for r in self.versions[key]:
                if (
                    r.status in ("ACTIVE", "PENDING")
                    and r.effective(day)
                    and trade in r.applicable_trade_directions
                ):
                    yield r
