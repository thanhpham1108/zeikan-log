"""Scoped Phase 2B research. Editorial or legal evidence is never an automatic release."""

from __future__ import annotations

from collections import defaultdict
from zoneinfo import ZoneInfo

from .conditions import MISSING, Probe, combine, evaluate, missing, normalize, ordered
from .documents import assess
from .models import RuleResult
from .repository import hs_key
from .trace import path_item, raw_field, yes

MEASURES = {
    "chemical_mass_kg",
    "parts_count_pieces",
    "mass_percent",
    "quantity",
    "viscosity_ml_per_g",
    "density_g_per_cm3",
    "lead_content_ppm",
    "wifi_24_eirp_mw",
    "wifi_5_eirp_mw",
}
RESERVED = {
    "hs_code",
    "trade_direction",
    "registration_date",
    "origin_country",
    "transport_mode",
    "exporting_country",
    "matches_legal_description",
}


def measurement_ok(k, v):
    if missing(v):
        return True
    if k in MEASURES:
        try:
            x = ordered(v)
            return (
                x >= 0
                and (k != "mass_percent" or x <= 100)
                and (k != "parts_count_pieces" or x == x.to_integral_value())
            )
        except (TypeError, ValueError, ArithmeticError):
            return False
    return True


def base_facts(run, it):
    c = run.case
    ident = it.item_id
    p = path_item(it) + "."
    fields = {}
    paths = {}
    invalid = set()

    def insert(k, x, path, att=None):
        f = run.fact(path, x, att)
        v = f.normalized_value
        if (
            f.state == "DISPUTED"
            or not measurement_ok(k, v)
            or (
                k in ("origin_country", "exporting_country")
                and not missing(v)
                and v not in run.s.codes["countries"]
            )
        ):
            invalid.add(k)
            v = None
        if (
            k in fields
            and fields[k] is not None
            and v is not None
            and (type(v) is not type(fields[k]) or normalize(v) != normalize(fields[k]))
        ):
            run.conflict(
                "CONFLICT-FACT",
                ident,
                "Thông tin đầu vào mâu thuẫn cùng thuộc tính.",
                [paths[k], path],
                scope=k,
            )
            invalid.add(k)
            v = None
        if k not in fields or v is not None or k in invalid:
            fields[k] = v
            paths[k] = path

    fixed = {
        "trade_direction": (c.trade, "direction", 2),
        "hs_code": (hs_key(it.hs_code), p + "hs_code", 164),
        "origin_country": (it.origin_country, p + "origin_country", 177),
    }
    for k, (v, path, a) in fixed.items():
        insert(k, v, path, a)
    if c.registered_at:
        d = c.registered_at.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
        run.fact(
            "registration_date", c.registered_at, 15, normalized=d, source="DERIVED_VIETNAM_TIME"
        )
        insert("registration_date", d, "registration_date", 15)
    for k in ("transport_mode", "exporting_country"):
        if c.shipment:
            insert(k, raw_field(c.shipment, k), "shipment." + k)
    for box, prefix in [
        (c.facts, "facts."),
        (it.characteristics, p + "characteristics."),
        (it.facts, p + "facts."),
    ]:
        for k, x in box.items():
            if k == "matches_legal_description":
                raise ValueError("Phải xác nhận mô tả theo từng scope_id")
            if k not in run.s.labels and box is not it.characteristics:
                raise ValueError("Không có dữ kiện trong bộ điều kiện " + k)
            if k not in run.s.labels:
                run.fact(prefix + k, x)
                continue
            insert(k, x, prefix + k)
    for name, group in it.rule_facts.items():
        if name not in run.s.registry.versions or run.s.registry.get(name).handler != "regulatory":
            raise ValueError("Không có quy tắc pháp lý " + name)
        if not set(group) <= set(run.s.registry.get(name).required_facts) or set(group) & RESERVED:
            raise ValueError("Dữ kiện riêng sai phạm vi quy tắc " + name)
    for sid, val in it.scope_matches.items():
        if sid not in run.s.scopes:
            raise ValueError("Sai mã phạm vi " + sid)
        run.fact(p + "scope_matches[" + sid + "]", val)
    if invalid:
        run.dirty.add(ident)
        for f in invalid:
            fields[f] = None
    return fields, paths, invalid


def select(run, it, base):
    s = run.s
    trade = run.case.trade
    day = run.day
    hs = run.hs.get(it.item_id)
    if not day or not trade or not hs or run.knowledge_gap:
        return []
    grouped = defaultdict(list)
    aliases = set()
    extensions = defaultdict(list)
    for rule in s.regulations:
        if rule.temporal_status == "EXTENSION_CANDIDATE" and rule.effective(day):
            extensions[rule.source_version_id].append(rule)
    for m in s.mapping.get(hs.code, ()):
        if m.start <= day and (not m.end or day < m.end) or m.source_version in extensions:
            grouped[m.source_version].append(m)
            aliases.add(m.scope_id)
    extraneous = set(it.scope_matches) - aliases
    if extraneous:
        run.queue(
            "SCOPE_OUTSIDE_ITEM",
            it.item_id,
            "Phạm vi khai thêm chưa liên kết với mã trong kỳ. Không tự gán.",
            sorted(extraneous),
        )
        run.warn("Có phạm vi chưa nối với đúng mã và ngày.")
    out = []
    unassigned = []
    for r in s.regulations:
        if (
            trade not in r.applicable_trade_directions
            or not r.effective(day)
            or r.status not in ("PENDING", "ACTIVE")
        ):
            continue
        sensitive = (
            r.requirement_type in ("LICENSE", "PROHIBITION")
            or r.rule_id == "VN-R-SPECIAL-BAN-APPLICATION"
        )
        if run.case.domains and r.domain not in run.case.domains and not sensitive:
            continue
        maps = grouped.get(r.source_version_id, [])
        if r.business_scope != "GENERAL_APPLICABILITY" and not maps:
            if r.source_version_id not in s.mapped_versions:
                unassigned.append(r.rule_id)
            continue
        out.append((r, maps))
    if unassigned:
        run.scope_info[it.item_id] = sorted(set(unassigned))
        run.queue(
            "UNMAPPED_LIST",
            it.item_id,
            "Có danh mục chưa đối chiếu được từng mã. Tra cứu thêm theo mô tả và điều kiện.",
            sorted(set(unassigned)),
        )
    return out


def compute(run, it, r, maps, base):
    s = run.s
    i = it.item_id
    p = path_item(it) + "."
    supplied, base_paths, bad = base
    facts = supplied.copy()
    paths = base_paths.copy()
    invalid = set(bad) & set(r.required_facts)
    for k, x in it.rule_facts.get(r.rule_id, {}).items():
        path = p + "rule_facts[" + r.rule_id + "]." + k
        f = run.fact(path, x)
        v = f.normalized_value
        if (
            k in facts
            and not missing(facts[k])
            and not missing(v)
            and (type(facts[k]) is not type(v) or facts[k] != v)
        ):
            invalid.add(k)
            run.conflict(
                "CONFLICT-FACT",
                i,
                "Xung đột dữ kiện chung và dữ kiện riêng của quy tắc.",
                [paths[k], path],
                scope=k,
            )
        if not measurement_ok(k, v) or f.state == "DISPUTED":
            invalid.add(k)
        facts[k] = v if k not in invalid else None
        paths[k] = path
    for k in r.required_facts:
        if k == "matches_legal_description":
            continue
        if k not in paths:
            paths[k] = p + "facts." + k
            if k == "registration_date":
                paths[k] = "registered_at"
            run.fact(paths[k])
    evidence = list(r.primary_ids)
    for ref in r.legal_reference_ids:
        if not ref.startswith("PV-") and ref not in evidence and s.in_period(ref, run.day):
            evidence.append(ref)
    if (
        r.rule_id == "VN-R-EX-INVOICE"
        and not s.fixture
        and s.in_period("HQ-ELECTRONIC-COMMERCIAL-INVOICE", run.day)
    ):
        evidence.append("HQ-ELECTRONIC-COMMERCIAL-INVOICE")
    if (
        r.rule_id in ("VN-R-IM-ENTRY", "VN-R-EX-ENTRY", "VN-R-IM-INVOICE", "VN-R-EX-INVOICE")
        and not s.fixture
        and s.in_period("HQ-PRESENTATION", run.day)
    ):
        evidence.append("HQ-PRESENTATION")
    scope_ids = []
    scope_state = {}
    scope_facts = []
    scope_unknown = []
    if maps:
        for m in maps:
            sid = m.scope_id
            scope_ids.append(sid)
            scope = s.scopes[sid]
            evidence.append(scope.provision_id)
            f = run.fact(p + "scope_matches[" + sid + "]", it.scope_matches.get(sid, MISSING))
            scope_facts.append(f.fact_id)
            match = (
                "TRUE"
                if f.normalized_value is True
                else "FALSE"
                if f.normalized_value is False
                else "UNKNOWN"
            )
            scope_state[sid] = s.decide("DT-SCOPE", mapped="YES", match=match)
            if f.state == "DISPUTED":
                invalid.add("matches_legal_description")
            if match == "UNKNOWN":
                scope_unknown.append(f.path)
        facts["matches_legal_description"] = (
            True if "MATCHED" in scope_state.values() else (None if scope_unknown else False)
        )
    affected = run.update_issue(r, it, maps)
    if affected:
        run.queue(
            "UPDATE_PENDING",
            i,
            "Quy tắc hoặc phạm vi có cập nhật. Không sử dụng kết luận cũ.",
            affected,
            scope=r.rule_id,
        )
    if affected and any(
        e.state in ("INVALIDATED", "DEACTIVATED", "SUPERSEDED") and e.event_id in affected
        for e in run.events
    ):
        run.add_result(
            RuleResult(
                rule_id=r.rule_id,
                rule_version=r.rule_version,
                name_vi=r.name_vi,
                scope=r.business_scope,
                item_id=i,
                applicability="UNKNOWN",
                validation="NOT_EVALUATED",
                action="HUMAN_REVIEW",
                severity=r.severity,
                verification_status="SUPERSEDED",
                conditions={"events": affected, "source_version": r.source_version_id},
                evidence_ids=evidence,
                scope_ids=scope_ids,
                source_urls=sorted({s.citation(k)["url"] for k in evidence}),
                effective_from=str(r.effective_from),
                effective_to=str(r.effective_to) if r.effective_to else None,
                explanation_vi="Đã ngưng sử dụng phiên bản theo sự kiện. Cần văn bản và quyết định thay thế.",
            )
        )
        return None
    trigger = evaluate(r.applicability_conditions, facts, checked=True)
    exceptions = [evaluate(x.condition, facts, checked=True) for x in r.exceptions]
    exception = combine("OR", exceptions) if exceptions else Probe(False, count=0)
    negative = Probe(
        None if exception.value is None else not exception.value,
        exception.missing,
        exception.invalid,
        exception.used,
        exception.count,
    )
    final = combine("AND", [trigger, negative])
    result = s.decide("DT-EXCEPT", trigger=trigger.truth, exception=exception.truth)
    if result != final.truth:
        raise ValueError("Không nhất quán điều kiện và bảng ngoại lệ")
    run.evaluations += final.count
    matched = [e.exception_id for e, z in zip(r.exceptions, exceptions) if z.value is True]
    if trigger.value is not False:
        for e, z in zip(r.exceptions, exceptions):
            if z.value is not False:
                evidence.append(e.evidence_id)
            if z.value is True:
                run.exempt.append(
                    {
                        "rule_id": r.rule_id,
                        "rule_version": r.rule_version,
                        "item_id": i,
                        "exception_id": e.exception_id,
                        "evidence_id": e.evidence_id,
                        "status": "CANDIDATE_ONLY" if trigger.value else "UNKNOWN",
                        "description_vi": e.description_vi,
                    }
                )
        if not r.exceptions and r.rule_type == "EXEMPTION" and trigger.value:
            run.exempt.append(
                {
                    "rule_id": r.rule_id,
                    "rule_version": r.rule_version,
                    "item_id": i,
                    "status": "CANDIDATE_ONLY",
                    "evidence_ids": evidence.copy(),
                    "description_vi": r.description_vi,
                }
            )

    def resolve(fields):
        return sorted(
            set(
                [paths.get(k, p + "facts." + k) for k in fields if k != "matches_legal_description"]
                + (scope_unknown if "matches_legal_description" in fields else [])
            )
        )

    misses = resolve(final.missing)
    invalid.update(final.invalid)
    danger = bool(run.clock_relevant or invalid or affected or i in run.dirty or "*" in run.dirty)
    doc_keys = []
    used = final.used.copy()
    for req in r.requirements:
        z = final
        if req.condition:
            extra = evaluate(req.condition, facts, checked=True)
            z = combine("AND", [final, extra])
            used.update(extra.used)
            run.evaluations += extra.count
        doc_keys.append(req.requirement_id)
        assess(run, r, i, req, z.truth, resolve(z.missing), danger or z.invalid, evidence)
        if z.invalid:
            invalid.update(z.invalid)
    if r.requirement_type == "TIME_LIMIT" and final.value is True:
        run.queue(
            "TIMING_REVIEW",
            i,
            "Đối chiếu mốc nộp, đăng ký và trường hợp chuyển tiếp với nguồn.",
            evidence,
            scope=r.rule_id,
        )
    if invalid:
        run.conflict(
            "CONFLICT-FACT",
            i,
            "Kiểu hoặc giá trị điều kiện không hợp lệ.",
            sorted(invalid),
            scope=r.rule_id,
        )
    if final.value is True and not danger:
        run.found.add(i)
    if final.value is not False or danger:
        run.rule_effects.setdefault(i, []).append(r.rule_id)
    app = (
        "UNKNOWN"
        if danger
        else {"TRUE": "APPLICABLE", "FALSE": "NOT_APPLICABLE", "UNKNOWN": "UNKNOWN"}[result]
    )
    validation = (
        "CONFLICTING_EVIDENCE"
        if invalid
        else "INSUFFICIENT_INFORMATION"
        if misses
        else "NOT_EVALUATED"
    )
    action = s.decide("DT-MISSING", state=result, invalid=yes(danger))
    if matched and trigger.value is not False:
        action = "HUMAN_REVIEW"
    if danger:
        message = "Dữ kiện hoặc căn cứ cần đối chiếu trước khi dùng kết quả."
    elif trigger.value is False:
        message = "Điều kiện kích hoạt không khớp ở dòng này."
    elif matched:
        message = "Có dấu hiệu ngoại lệ. Phải xác minh căn cứ trước khi miễn nghĩa vụ."
    elif misses:
        labels = [s.labels.get(k, k) for k in sorted(final.missing)]
        message = "Cần bổ sung " + ", ".join(labels) + "."
    else:
        message = "Khớp điều kiện ứng viên. " + r.description_vi
    facts_used = sorted(
        {run.facts[paths[k]].fact_id for k in used if k in paths} | set(scope_facts)
    )
    evidence = list(dict.fromkeys(evidence))
    run.add_result(
        RuleResult(
            rule_id=r.rule_id,
            rule_version=r.rule_version,
            name_vi=r.name_vi,
            scope=r.business_scope,
            item_id=i,
            applicability=app,
            validation=validation,
            action=action,
            severity=r.severity,
            verification_status=r.verification_status,
            conditions={
                "trigger": trigger.truth,
                "exception": exception.truth,
                "scope": scope_state,
                "events": affected,
                "trigger_id": r.trigger_id,
                "status": r.temporal_status,
                "exception_predicates": {x.exception_id: x.condition for x in r.exceptions},
                "predicate": r.applicability_conditions,
                "mappings": {
                    m.mapping_id: {
                        "scope_id": m.scope_id,
                        "source": s.scopes[m.scope_id].provision_id,
                        "expression": s.scopes[m.scope_id].description,
                        "status": m.status,
                        "method": m.method,
                    }
                    for m in maps
                },
                "source_version": r.source_version_id,
                "domain": r.domain,
                "matched_mappings": [m.mapping_id for m in maps],
                "exceptions": {x.exception_id: y.truth for x, y in zip(r.exceptions, exceptions)},
            },
            fact_ids=facts_used,
            missing=misses,
            evidence_ids=evidence,
            requirement_ids=doc_keys,
            effective_from=str(r.effective_from),
            effective_to=str(r.effective_to) if r.effective_to else None,
            source_urls=sorted({s.citation(k)["url"] for k in evidence}),
            explanation_vi=message,
            scope_ids=scope_ids,
            exception_ids=matched,
        )
    )
    if final.value is True or (danger and final.value is not False):
        if r.requirement_type == "PROHIBITION":
            return "ban"
        if r.requirement_type == "LICENSE" or r.rule_id == "VN-R-SPECIAL-BAN-APPLICATION":
            return "permit"
    return None


def regulations(run):
    for it in run.case.items:
        base = base_facts(run, it)
        sides = defaultdict(list)
        for r, maps in select(run, it, base):
            side = compute(run, it, r, maps, base)
            run.regulatory_rows += 1
            if side:
                sides[side].append(r.key)
        if (
            run.s.decide(
                "DT-CONFLICT", prohibition=yes(sides["ban"]), permission=yes(sides["permit"])
            )
            == "HUMAN_REVIEW"
        ):
            run.conflict(
                "CONFLICT-CONTROL",
                it.item_id,
                "Có tín hiệu cấm đồng thời với nhánh giấy phép. Cần xác định đúng phạm vi, ngoại lệ và cơ quan xử lý.",
                [*sides["ban"], *sides["permit"]],
            )
        if it.item_id not in run.found:
            run.queue(
                "NO_VERIFIED_OBLIGATION",
                it.item_id,
                "Chưa đủ bằng chứng để khẳng định có hay không có nghĩa vụ cho dòng hàng.",
            )
        if run.scope_info.get(it.item_id):
            run.warn("Một số danh mục cần tra theo mô tả vì chưa nối được đến mã HS.")
    if not run.regulatory_rows:
        run.warn("Chưa tra được quy tắc trong phạm vi đã chọn. Không thể kết luận miễn nghĩa vụ.")
