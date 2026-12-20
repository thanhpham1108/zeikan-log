"""Selective invalidation. An impact signal is never proof of repeal."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field, model_validator

from .models import Code, Day, Model, Nonblank
from .repository import hs_key


class Update(Model):
    event_id: Code
    state: Literal["PENDING", "INVALIDATED", "DEACTIVATED", "SUPERSEDED", "PARTIAL_REPEAL", "STALE"]
    effective_from: Day | None = None
    effective_to: Day | None = None
    rule_ids: list[Code] = Field(default_factory=list)
    versions: list[Code] = Field(default_factory=list)
    hs_prefixes: list[Code] = Field(default_factory=list)
    scope_ids: list[Code] = Field(default_factory=list)
    provision_ids: list[Code] = Field(default_factory=list)
    requirement_ids: list[Code] = Field(default_factory=list)
    full_release: bool = False
    reason_vi: Nonblank

    @model_validator(mode="after")
    def scope(self):
        if not self.full_release and not any(
            (
                self.rule_ids,
                self.versions,
                self.hs_prefixes,
                self.scope_ids,
                self.provision_ids,
                self.requirement_ids,
            )
        ):
            raise ValueError("Thiếu đối tượng cập nhật")
        if any(not re.fullmatch(r"(?:[0-9]{2}){1,4}", s) for s in self.hs_prefixes):
            raise ValueError("Tiền tố không hợp lệ")
        if self.effective_to and self.effective_from and self.effective_to <= self.effective_from:
            raise ValueError("Đảo kỳ")
        return self

    def active(self, on):
        return on is None or (
            (not self.effective_from or self.effective_from <= on)
            and (not self.effective_to or on < self.effective_to)
        )


def matching(events, on, rule, item, mappings, snapshot=None):
    hits = []
    for e in events:
        if not e.active(on):
            continue
        if e.full_release:
            hits.append(e)
            continue
        if e.rule_ids and rule.rule_id not in e.rule_ids:
            continue
        if (
            e.versions
            and rule.source_version_id not in e.versions
            and rule.rule_version not in e.versions
        ):
            continue
        if e.scope_ids and not any(m.scope_id in e.scope_ids for m in mappings):
            continue
        if e.hs_prefixes and not any(
            (hs_key(item.hs_code) or "").startswith(z) for z in e.hs_prefixes
        ):
            continue
        if e.provision_ids and not (
            set(rule.legal_reference_ids)
            | (
                {snapshot.scopes[m.scope_id].provision_id for m in mappings}
                if snapshot is not None
                else set()
            )
        ).intersection(e.provision_ids):
            continue
        if e.requirement_ids and not any(
            d.requirement_id in e.requirement_ids for d in rule.requirements
        ):
            continue
        hits.append(e)
    return hits


def from_phase2b(event: dict, impacts: list[dict], snapshot):
    """Translate impact rows independently. Categories are alternatives, not a conjunction."""
    key = event["change_event_id"]
    flags = set(event.get("change_flags", [])) | {event.get("change_type", "")}
    if flags <= {"", "FORMATTING_ONLY", "BASELINE_OBSERVED"}:
        return ()
    state = "PARTIAL_REPEAL" if flags & {"PARTIAL_REPEAL", "PARTIALLY_REPEALS"} else "PENDING"
    rows = [r for r in impacts if r.get("change_event_id") == key]
    groups = {
        "versions": set(),
        "hs_prefixes": set(),
        "provision_ids": set(),
        "requirement_ids": set(),
    }
    unknown = False
    for row in rows:
        kind = row["entity_type"]
        value = row["entity_id"]
        if kind == "RULE_VERSION" and value in snapshot.registry.by_source:
            groups["versions"].add(value)
        elif kind == "HS_HEADING" and re.fullmatch(r"[0-9]{4}", value):
            groups["hs_prefixes"].add(value)
        elif kind == "PROVISION" and (
            value in snapshot.evidence or value in snapshot.scope_refs["locations"]
        ):
            groups["provision_ids"].add(value)
        elif kind == "DOCUMENT_REQUIREMENT" and value in snapshot.requirements:
            groups["requirement_ids"].add(value)
        else:
            unknown = True
    base = dict(
        state=state,
        effective_from=event.get("effective_from"),
        reason_vi="Tín hiệu thay đổi từ Phase 2B. Kiểm tra phạm vi trước khi dùng lại.",
    )
    if unknown or not any(groups.values()):
        return (Update(event_id=key, full_release=True, **base),)
    return tuple(
        Update(event_id=key + "-" + k, **{k: sorted(v)}, **base) for k, v in groups.items() if v
    )


def touches_input(event, c):
    return event.active(c.legal_effective_date) and (
        event.full_release
        or not event.hs_prefixes
        or any((hs_key(it.hs_code) or "").startswith(tuple(event.hs_prefixes)) for it in c.items)
    )


def affects(event, d):
    if not event.active(d.legal_effective_date):
        return False
    if event.full_release:
        return True
    if event.hs_prefixes and not any(
        (i.get("hs_code") or "").startswith(tuple(event.hs_prefixes)) for i in d.evaluated_items
    ):
        return False
    if event.hs_prefixes and not any(
        (
            event.rule_ids,
            event.versions,
            event.scope_ids,
            event.provision_ids,
            event.requirement_ids,
        )
    ):
        return True
    for record in d.validation_results:
        if event.rule_ids and record.rule_id not in event.rule_ids:
            continue
        if (
            event.versions
            and record.rule_version not in event.versions
            and record.conditions.get("source_version") not in event.versions
        ):
            continue
        if event.scope_ids and not set(record.scope_ids) & set(event.scope_ids):
            continue
        if event.provision_ids and not set(record.evidence_ids) & set(event.provision_ids):
            continue
        if event.requirement_ids and not set(record.requirement_ids) & set(event.requirement_ids):
            continue
        return True
    return bool(set(event.provision_ids) & {x.reference_id for x in d.legal_references})
