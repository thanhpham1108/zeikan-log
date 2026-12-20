"""Input consistency at declaration, party, invoice and item scope."""

from __future__ import annotations

import re
from datetime import datetime

from .conditions import evaluate, normalize
from .models import as_number, iso_day
from .repository import hs_key
from .trace import Run, path_item, yes


def column_type(typ, x):
    try:
        if typ == "numeric":
            as_number(x)
            return "DATA-DECIMAL", True
        if typ == "date":
            iso_day(x)
            return "DATA-DATE", True
        if typ == "timestamp":
            if not isinstance(x, str) or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]{1,6})?)?", x
            ):
                return "DATA-TIME", False
            datetime.fromisoformat(x)
            return "DATA-TIME", True
        if typ == "integer":
            return "DATA-INTEGER", type(x) is int and -(2**31) <= x < 2**31
        if typ == "text":
            return "DATA-TEXT", isinstance(x, str) and bool(x.strip()) and "\x00" not in x
    except (ValueError, OverflowError, TypeError):
        return {"timestamp": "DATA-TIME", "date": "DATA-DATE", "numeric": "DATA-DECIMAL"}[
            typ
        ], False
    raise ValueError("Không phải chỉ tiêu nghiệp vụ")


def phase_rows(run):
    c = run.case
    for row in c.attributes:
        if row.item_id and row.item_id not in run.items:
            run.conflict(
                "CONFLICT-LINK",
                row.item_id,
                "Dòng bổ sung tham chiếu hàng không tồn tại.",
                [row.row_id],
                block=True,
            )
        for ident, value in row.attributes.items():
            a = run.s.attrs.get(ident)
            if a is None or a["kind"] == "Kỹ thuật":
                raise ValueError("Chỉ tiếp nhận mã nghiệp vụ của Phase 1")
            path = f"attributes[{row.row_id}].{ident}"
            fact = run.fact(path, value, ident)
            same = row.table == a["table"]
            obs = a["direction"]
            dr = c.trade
            specific = obs in ("IMPORT_ONLY", "EXPORT_ONLY") and dr and dr != obs[:-5]
            run.test(
                "DATA-ROLE",
                row.item_id,
                same and not specific,
                facts=[fact],
                scope=path,
                details={"table": a["table"], "observed_direction": obs},
            )
            key, valid = column_type(a["type"], value)
            if fact.state != "VALUE":
                run.check(
                    key,
                    row.item_id,
                    "INSUFFICIENT_INFORMATION",
                    facts=[fact],
                    scope=path,
                    miss=[path] if a["null"] == "Không" else [],
                    msg="Không có giá trị để kiểm tra kiểu dữ liệu.",
                    action="REQUEST_INFORMATION" if a["null"] == "Không" else "CONTINUE",
                )
            else:
                run.test(key, row.item_id, valid, facts=[fact], scope=path)
                if valid and ">= 0" in a["constraints"]:
                    structured(run, "DATA-COUNT", row.item_id, fact)
            if a["kind"] == "Chưa xác minh":
                run.check(
                    "DATA-UNRESOLVED",
                    row.item_id,
                    "NOT_EVALUATED",
                    facts=[fact],
                    scope=path,
                    action="HUMAN_REVIEW",
                )
            if not same or not valid or fact.state != "VALUE":
                continue
            typed = None
            norm = normalize(value)
            if row.item_id in run.items and a["table"] == "declaration_items":
                it = run.items[row.item_id]
                k = {
                    163: "line_number",
                    164: "hs_code",
                    167: "description",
                    177: "origin_country",
                }.get(int(ident[-4:]))
                if k:
                    typed = getattr(it, k)
                    if k == "hs_code":
                        typed = hs_key(typed) or typed
                        norm = hs_key(norm) or norm
            if ident == "ATTR-0002":
                norm = {"IMP": "IMPORT", "EXP": "EXPORT"}.get(value, value)
                typed = dr
                if value not in ("IMP", "EXP"):
                    run.check("VAL-DIRECTION", row.item_id, "FAIL", facts=[fact], scope=path)
            if ident == "ATTR-0003":
                typed = c.declaration_number
            if typed is not None and normalize(typed) != norm:
                run.dirty.add(row.item_id or "*")
                run.conflict(
                    "CONFLICT-FACT",
                    row.item_id,
                    "Giá trị có cấu trúc mâu thuẫn bản ghi Phase 1.",
                    [path, ident],
                    scope=path,
                )


def structured(run, key, item, fact):
    rule = run.s.registry.get(key)
    if not run.require(key, item, [fact], scope=fact.path):
        return
    result = evaluate(
        rule.validation_conditions, {rule.required_facts[0]: fact.normalized_value}, checked=True
    )
    run.test(key, item, result.value is True, facts=[fact], scope=fact.path)


def validate_code(run, kind, fact, item=None):
    val = fact.normalized_value
    if fact.state != "VALUE":
        if kind in ("PROCEDURE", "OFFICE") and run.case.stage == "PRE_SUBMISSION":
            run.require("VAL-" + kind, item, [fact])
        return
    rules = run.s.codes
    if kind in ("PROCEDURE", "OFFICE"):
        ok = isinstance(val, str) and bool(re.fullmatch(r"[A-Z0-9]+", val))
        run.check(
            "VAL-" + kind,
            item,
            "NOT_EVALUATED" if ok else "FAIL",
            facts=[fact],
            scope=fact.path,
            action="HUMAN_REVIEW",
            details={"syntax": ok, "membership": "NOT_VERIFIED"},
        )
        return
    keys = {"COUNTRY": "countries", "CURRENCY": "currencies", "UNIT": "units"}
    ok = val in rules[keys[kind]] and (
        kind != "CURRENCY" or val not in rules["unsupported_currency"]
    )
    run.test("VAL-" + kind, item, ok, facts=[fact], scope=fact.path)


def identifier(run, f, item=None):
    if f.state == "MISSING":
        return
    x = f.original_value
    ok = isinstance(x, str) and bool(x.strip()) and not re.search(r"[\x00-\x1f\x7f]", x)
    run.test("VAL-IDENTIFIER", item, ok, facts=[f], scope=f.path)


def pair(run, owner, field, prefix, item, number=None, unit=None, currency=False):
    obj = getattr(owner, field)
    if obj is None:
        if field in owner.model_fields_set:
            run.field(owner, field, prefix, number)
        return
    k = "amount" if currency else "value"
    u = "currency" if currency else "unit"
    p = prefix + field + "."
    f = run.field(obj, k, p, number)
    g = run.field(obj, u, p, unit)
    if run.require("VAL-PAIR", item, [f, g], scope=prefix + field):
        run.check("VAL-PAIR", item, "PASS", facts=[f, g], scope=prefix + field)
    validate_code(run, "CURRENCY" if currency else "UNIT", g, item)
    return f, g


def check_item(run, it, lines):
    c = run.case
    item = it.item_id
    p = path_item(it) + "."
    line = run.field(it, "line_number", p, 163)
    name = run.field(it, "description", p, 167)
    for rule, f in [("VAL-LINE", line), ("VAL-DESCRIPTION", name)]:
        if c.stage == "PRE_SUBMISSION" or f.state == "VALUE":
            structured(run, rule, item, f)
    if line.state == "VALUE":
        if line.normalized_value in lines:
            run.conflict(
                "CONFLICT-DUPLICATE",
                item,
                "Số dòng xuất hiện nhiều lần.",
                [line.path, lines[line.normalized_value]],
                block=True,
            )
        lines[line.normalized_value] = line.path
    hs = run.field(it, "hs_code", p, 164, normalized=hs_key(it.hs_code) or it.hs_code)
    ver = (
        run.field(it, "hs_version", p)
        if "hs_version" in it.model_fields_set
        else run.field(c, "hs_version")
    )
    if c.hs_version and it.hs_version and c.hs_version != it.hs_version:
        run.dirty.add(item)
        run.conflict(
            "CONFLICT-FACT",
            item,
            "Phiên bản ở dòng khác phiên bản của hồ sơ.",
            [ver.path, "hs_version"],
        )
    structured(run, "VAL-HS-VERSION", item, ver)
    dt = run.facts["legal_effective_date"]
    status, row = run.look(hs.normalized_value, ver.normalized_value)
    if hs.state != "VALUE" or ver.state != "VALUE" or dt.state != "VALUE":
        run.require("VAL-HS", item, [hs, ver, dt])
        row = None
    else:
        action = run.s.decide("DT-HS", status=status)
        result = (
            "PASS"
            if status == "MATCH"
            else "FAIL"
            if status == "INVALID_FORMAT"
            else "NOT_EVALUATED"
        )
        run.check(
            "VAL-HS",
            item,
            result,
            action=action,
            details={
                "status": status,
                "code": hs.normalized_value,
                "version": ver.normalized_value,
            },
            facts=[hs, ver, dt],
        )
    run.hs[item] = row
    p1 = run.field(it, "origin_country", p, 177)
    validate_code(run, "COUNTRY", p1, item)
    if it.facts.get("claims_special_tariff", c.facts.get("claims_special_tariff")) is not None:
        val = it.facts.get("claims_special_tariff", c.facts.get("claims_special_tariff"))
        out = run.s.decide(
            "DT-ORIGIN",
            claim="TRUE" if val is True else "FALSE" if val is False else "UNKNOWN",
            origin_known=yes(p1.normalized_value in run.s.codes["countries"]),
        )
        if out == "REQUEST_INFORMATION":
            run.missing.add(p1.path if val is True else p + "facts.claims_special_tariff")
            run.queue(
                "ORIGIN_PROOF",
                item,
                "Cần xác nhận xuất xứ và điều kiện ưu đãi, không dùng nước xuất khẩu thay thế.",
                ["HQ-ORIGIN-DOC"],
            )
            run.refs.add("HQ-ORIGIN-DOC")
    for k, a, b in [
        ("quantity_1", 168, 169),
        ("quantity_2", 170, 171),
        ("declared_taxable_quantity", 197, 198),
    ]:
        pair(run, it, k, p, item, a, b)
    for k, a, b in [
        ("unit_price", 174, 175),
        ("invoice_amount", 173, None),
        ("declared_customs_value", None, None),
        ("declared_duty", 204, 205),
    ]:
        pair(run, it, k, p, item, a, b, True)
    if it.unit_price or it.price_unit:
        unit = run.field(it, "price_unit", p, 176)
        validate_code(run, "UNIT", unit, item)
        run.require(
            "VAL-PAIR", item, [unit, run.field(it, "unit_price", p)], scope=p + "unit_price"
        )
    for tax in it.taxes:
        key = p + "taxes[" + tax.kind + "]."
        pair(
            run,
            tax,
            "taxable_quantity",
            key,
            item,
            197 if tax.kind == "DUTY" else 218,
            198 if tax.kind == "DUTY" else None,
        )


def validate(run: Run):
    c = run.case
    for k, att in [
        ("direction", 2),
        ("legal_effective_date", None),
        ("registered_at", 15),
        ("amended_at", 16),
        ("declared_item_count", 21),
        ("representative_code", 11),
        ("declaration_number", 3),
        ("procedure_code", 9),
        ("customs_office", 13),
        ("hs_version", None),
    ]:
        run.field(c, k, "", att, **({"normalized": c.trade} if k == "direction" else {}))
    structured(run, "VAL-DIRECTION", None, run.facts["direction"])
    structured(run, "VAL-DATE", None, run.facts["legal_effective_date"])
    validate_code(run, "PROCEDURE", run.facts["procedure_code"])
    validate_code(run, "OFFICE", run.facts["customs_office"])
    identifier(run, run.facts["declaration_number"])
    if c.amended_at:
        dates = [run.facts["registered_at"], run.facts["amended_at"]]
        if run.require("CROSS-DATE", None, dates):
            run.test("CROSS-DATE", None, c.amended_at >= c.registered_at, facts=dates)
    count = run.fact("items.count", len(c.items), source="DERIVED")
    structured(run, "VAL-ITEMS", None, count)
    if not c.items:
        run.missing.add("items")
    if c.declared_item_count is not None:
        fc = run.facts["declared_item_count"]
        structured(run, "DATA-COUNT", None, fc)
        run.test("CROSS-COUNT", None, len(c.items) == c.declared_item_count, facts=[count, fc])
    if c.domains:
        for k in c.domains:
            if k not in run.s.domains or k == "OTHER":
                run.warn("Chưa có phạm vi quy tắc cho " + k)
                run.queue("UNSUPPORTED_DOMAIN", None, "Cần nghiên cứu lĩnh vực " + k, [k])
    for obj in c.parties:
        p = f"parties[{obj.party_id}]."
        code = run.field(obj, "code", p, 28)
        name = run.field(obj, "name", p, 29)
        role = run.field(obj, "role", p, 27)
        validate_code(run, "COUNTRY", run.field(obj, "country", p, 33))
        identifier(run, code)
        if name.state != "VALUE" and code.state != "VALUE":
            run.check(
                "VAL-PARTY",
                None,
                "INSUFFICIENT_INFORMATION",
                facts=[code, name, role],
                scope=p,
                miss=[p + "code|name"],
            )
        else:
            run.check("VAL-PARTY", None, "PASS", facts=[code, name, role], scope=p)
    if c.shipment:
        s = c.shipment
        p = "shipment."
        for k, at in [
            ("arrival_date", 91),
            ("departure_date", 92),
            ("transport_mode", None),
            ("exporting_country", None),
            ("destination_country", None),
        ]:
            fact = run.field(s, k, p, at)
            if k.endswith("country"):
                validate_code(run, "COUNTRY", fact)
        if s.package_count is not None or s.package_unit:
            f = run.field(s, "package_count", p, 74)
            g = run.field(s, "package_unit", p, 75)
            run.require("VAL-PAIR", None, [f, g], scope=p + "package_count")
            if s.package_count is not None:
                structured(run, "DATA-COUNT", None, f)
        g = pair(run, s, "gross_weight", p, None, 76, 77)
        n = pair(run, s, "net_weight", p, None)
        if n and not g:
            run.missing.add("shipment.gross_weight")
        if n and g and all(f.state == "VALUE" for f in [*g, *n]):
            if s.gross_weight.unit == s.net_weight.unit:
                run.test(
                    "CROSS-WEIGHT", None, s.gross_weight.value >= s.net_weight.value, facts=[*g, *n]
                )
            else:
                run.check(
                    "CROSS-WEIGHT",
                    None,
                    "NOT_EVALUATED",
                    "Khác đơn vị khối lượng. Cần hệ số có căn cứ.",
                    facts=[*g, *n],
                    action="HUMAN_REVIEW",
                )
    lines = {}
    for item in c.items:
        check_item(run, item, lines)
    for inv in c.invoices:
        p = f"invoices[{inv.invoice_id}]."
        identifier(run, run.field(inv, "invoice_number", p, 119))
        run.field(inv, "issue_date", p, 111)
        run.field(inv, "incoterm", p, 113)
        pair(run, inv, "total", p, None, 115, 114, True)
        for line in inv.lines:
            x = p + f"lines[{line.line_id}]."
            if line.item_id not in run.items:
                run.link_errors.add(inv.invoice_id)
                run.conflict(
                    "CONFLICT-LINK",
                    line.item_id,
                    "Dòng hóa đơn chưa có dòng hàng tương ứng.",
                    [x + "item_id"],
                    block=True,
                )
            pair(run, line, "quantity", x, line.item_id)
            pair(run, line, "unit_price", x, line.item_id, 174, 175, True)
            pair(run, line, "amount", x, line.item_id, 173, None, True)
            if line.unit_price:
                run.require("VAL-PAIR", line.item_id, [run.field(line, "price_unit", x, 176)])
    phase_rows(run)
    for t in c.tariffs:
        for ident in sorted(set(t.item_ids) - run.items.keys()):
            run.conflict(
                "CONFLICT-LINK", ident, "Tham chiếu thuế liên kết sai dòng.", [t.ref_id], block=True
            )
    for a in c.adjustments:
        for t in a.targets:
            if t.item_id not in run.items:
                run.conflict(
                    "CONFLICT-LINK",
                    t.item_id,
                    "Phân bổ tới dòng không tồn tại.",
                    [a.adjustment_id],
                    block=True,
                )
    # Financial bases and document identities remain distinct from the Phase 1 declared amounts.
    for i in c.items:
        p = path_item(i) + "."
        if i.valuation:
            pair(run, i.valuation, "price", p + "valuation.", i.item_id, currency=True)
            for k in (
                "eligible",
                "evidence",
                "basis_verified",
                "method",
                "freight",
                "insurance",
                "adjustments_complete",
                "fx_ref",
            ):
                run.field(i.valuation, k, p + "valuation.")
        for choice in i.taxes:
            q = p + "taxes[" + choice.kind + "]."
            for k in ("rate_ref", "applicability", "evidence", "relief"):
                run.field(choice, k, q)
    for category, rows, identity in [
        ("documents", c.documents, "document_id"),
        ("adjustments", c.adjustments, "adjustment_id"),
        ("tariffs", c.tariffs, "ref_id"),
        ("fx_rates", c.fx_rates, "ref_id"),
    ]:
        for record in rows:
            p = category + "[" + getattr(record, identity) + "]."
            for k in sorted(record.model_fields_set):
                if k not in ("links", "targets", "item_ids"):
                    run.field(record, k, p)
    if run.disputed:
        run.dirty.add("*")
    for path, origin in c.provenance.items():
        if origin.status == "DISPUTED":
            run.dirty.add("*")
    return run
