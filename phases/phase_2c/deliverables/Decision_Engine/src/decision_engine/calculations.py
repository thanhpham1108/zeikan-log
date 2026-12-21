"""Explicit, versioned Decimal operations. A computed estimate never determines entitlement."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, Context, Decimal, localcontext

from .codec import digest
from .conditions import topological
from .models import Calculation
from .trace import Run, path_item, plain, yes

D = Decimal
ZERO = D(0)
ROUNDING = {"HALF_EVEN": ROUND_HALF_EVEN, "HALF_UP": ROUND_HALF_UP, "DOWN": ROUND_DOWN}


def fmt(v):
    if v is None:
        return None
    return format(v, "f")


def pack(o):
    if isinstance(o, dict):
        return {k: pack(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [pack(k) for k in o]
    return plain(o)


def ready(m):
    return bool(m is not None and m.amount is not None and m.currency)


def rounded(x, policy):
    return x.quantize(D(1).scaleb(-policy.scale), rounding=ROUNDING[policy.mode])


def prorate(amount, weights):
    """Stable residual holder. No implicit currency scaling."""
    if not weights or amount < 0 or any(w <= 0 for w in weights.values()):
        raise ValueError("Trọng số hoặc tổng sai")
    with localcontext(Context(prec=160, rounding=ROUND_HALF_EVEN)):
        total = sum(weights.values(), ZERO)
        order = sorted(weights)
        parts = {k: amount * weights[k] / total for k in order[:-1]}
        parts[order[-1]] = amount - sum(parts.values(), ZERO)
        if any(z < 0 for z in parts.values()) or sum(parts.values(), ZERO) != amount:
            raise ArithmeticError("Không bảo toàn phân bổ")
        return parts


class Calculator:
    def __init__(self, run: Run):
        self.r = run
        self.c = run.case
        self.s = run.s
        self.trade = self.c.trade
        self.on = run.day
        self.fx = {v.ref_id: v for v in self.c.fx_rates}
        self.rates = {v.ref_id: v for v in self.c.tariffs}
        self.by = {}
        self.parts = defaultdict(list)
        self.refused = defaultdict(list)
        self.values = {}
        self.charges = defaultdict(dict)
        self.deps = defaultdict(list)
        self.failed = False

    def supported_money(self, c):
        return c in self.s.codes["currencies"] and c not in self.s.codes["unsupported_currency"]

    def acceptable(self, ref):
        return (
            ref
            and ref.contains(self.on)
            and (
                ref.status == "VERIFIED" or self.c.mode == "SYNTHETIC" and ref.status == "SYNTHETIC"
            )
        )

    def put(
        self,
        key,
        item,
        inputs,
        value=None,
        *,
        middle=None,
        missing=(),
        reason=None,
        currency="VND",
        status=None,
        versions=None,
        rounding=None,
        parents=(),
        more=(),
        tag=None,
    ):
        code = "CAL-" + key
        f = self.s.formulas[code]
        primary = f["references"]
        if key == "ALLOC":
            primary = (
                ["VALUE-EXPORT"] if self.trade == "EXPORT" else [] if more else ["VALUE-ALLOC"]
            )
        if key == "FX" and inputs.get("money") and inputs["money"].currency == "VND":
            primary = []
        refs = [x for x in dict.fromkeys([*primary, *more]) if self.s.in_period(x, self.on)]
        self.r.refs.update(refs)
        if value is not None and value < 0:
            raise ValueError("Không nhận khoản đầu ra âm")
        if status is None:
            status = (
                "INCOMPLETE"
                if value is None
                else "VERIFIED_CALCULATION"
                if key in ("LINE", "INVOICE", "ROUND")
                else "ESTIMATED_CALCULATION"
            )
        if value is None and status not in ("UNSUPPORTED", "INCOMPLETE", "REQUIRES_EXPERT_REVIEW"):
            raise ValueError("Thiếu kết quả")
        missing = sorted(set(missing))
        self.r.missing.update(missing)
        cid = "C-" + digest([code, item, tag])[:19]
        if cid in self.by:
            raise ValueError("Trùng phép tính " + code)
        if value is not None and any(
            i not in self.by or self.by[i].amount is None for i in parents
        ):
            raise ValueError("Thiếu kết quả phụ thuộc")
        if status in ("REQUIRES_EXPERT_REVIEW", "UNSUPPORTED"):
            self.r.queue(code, item, reason or f["limits_vi"], refs, scope=str(tag or code))
        refs_used = {
            "evidence": self.s.versions["references"],
            "hs": self.s.version,
            **(versions or {}),
        }
        summary = reason or (
            f["name_vi"] + " · " + f["formula"]
            if value is not None
            else "Chưa thể tính " + f["name_vi"].lower() + "."
        )
        rec = Calculation(
            calculation_id=cid,
            formula_id=code,
            formula_version=f["version"],
            item_id=item,
            inputs=pack(inputs),
            reference_versions=refs_used,
            intermediate=pack(middle or {}),
            rounding=rounding,
            amount=fmt(value),
            currency=currency,
            evidence_ids=refs,
            missing=missing,
            explanation_vi=summary,
            status=status,
            depends_on=list(dict.fromkeys(parents)),
        )
        self.r.calcs.append(rec)
        self.by[cid] = rec
        return rec

    def convert(self, money, fx_ref, item, tag, path):
        fields = []
        if not money or money.amount is None:
            fields.append(path + ".amount")
        if not money or not money.currency:
            fields.append(path + ".currency")
        m = {"money": money, "fx_ref": fx_ref}
        if fields:
            return self.put("FX", item, m, missing=fields, tag=tag)
        if not self.supported_money(money.currency):
            return self.put(
                "FX",
                item,
                m,
                status="UNSUPPORTED",
                reason="Chưa có đồng tiền đủ điều kiện trong tập tham chiếu.",
                tag=tag,
            )
        if money.currency == "VND":
            if fx_ref:
                return self.put(
                    "FX",
                    item,
                    m,
                    status="REQUIRES_EXPERT_REVIEW",
                    reason="Khoản bằng VND không cần nhân tỷ giá. Kiểm tra tham chiếu.",
                    tag=tag,
                )
            return self.put(
                "FX", item, m, money.amount, middle={"conversion": "IDENTITY_VND"}, tag=tag
            )
        rate = self.fx.get(fx_ref)
        if not rate:
            return self.put(
                "FX",
                item,
                m,
                missing=[
                    path.rsplit(".", 1)[0] + ".fx_ref" if not fx_ref else "fx_rates[" + fx_ref + "]"
                ],
                tag=tag,
            )
        m["reference"] = rate
        refs = {rate.ref_id: rate.version}
        legal = self.s.evidence["FX-WEEK"]["effective_from"]
        if (
            not self.acceptable(rate)
            or rate.currency != money.currency
            or rate.basis == "OTHER"
            or (legal and self.on < date.fromisoformat(legal))
        ):
            return self.put(
                "FX",
                item,
                m,
                status="REQUIRES_EXPERT_REVIEW",
                reason="Tỷ giá sai đồng tiền, cơ sở, trạng thái hoặc kỳ. Không tự thay tỷ giá.",
                versions=refs,
                tag=tag,
            )
        return self.put(
            "FX",
            item,
            m,
            money.amount * rate.vnd_per_unit,
            middle={"foreign_amount": money.amount, "vnd_per_unit": rate.vnd_per_unit},
            versions=refs,
            tag=tag,
        )

    def commercial(self):
        hist = defaultdict(list)
        for invoice in self.c.invoices:
            p = "invoices[" + invoice.invoice_id + "]."
            parents = []
            comparable = (
                invoice.complete_lines is True
                and invoice.comparable is True
                and invoice.invoice_id not in self.r.link_errors
            )
            for row in invoice.lines:
                i = row.item_id
                d = row.amount
                q = row.quantity
                price = row.unit_price
                tag = (invoice.invoice_id, row.line_id)
                hist[i].append((d, comparable, p + "lines[" + row.line_id + "].amount"))
                if row.simple_price is not True:
                    continue
                line_path = p + "lines[" + row.line_id + "]."
                missed = [
                    line_path + k
                    for k, v in (
                        ("quantity.value", q and q.value),
                        ("quantity.unit", q and q.unit),
                        ("unit_price.amount", price and price.amount),
                        ("unit_price.currency", price and price.currency),
                        ("price_unit", row.price_unit),
                    )
                    if v is None
                ]
                if missed:
                    self.put(
                        "LINE",
                        i,
                        {"line": row},
                        missing=missed,
                        tag=tag,
                        currency=price.currency if price else None,
                    )
                    continue
                if (
                    q.unit != row.price_unit
                    or not self.supported_money(price.currency)
                    or q.unit not in self.s.codes["units"]
                ):
                    self.put(
                        "LINE",
                        i,
                        {"line": row},
                        status="UNSUPPORTED",
                        reason="Không có căn cứ chuyển đổi đơn vị giá, line_pathượng hoặc đồng tiền.",
                        tag=tag,
                        currency=price.currency,
                    )
                    self.r.check(
                        "CROSS-PRICE",
                        i,
                        "NOT_EVALUATED",
                        "Không so sánh đơn giá trên hai đơn vị khác nhau.",
                        action="HUMAN_REVIEW",
                        scope=line_path,
                    )
                    continue
                price_value = q.value * price.amount
                rec = self.put(
                    "LINE",
                    i,
                    {"line": row, "invoice_id": invoice.invoice_id},
                    price_value,
                    middle={"quantity": q.value, "unit_price": price.amount},
                    tag=tag,
                    currency=price.currency,
                )
                parents.append(rec.calculation_id)
                if ready(d) and d.currency == price.currency:
                    self.r.test(
                        "CROSS-PRICE",
                        i,
                        d.amount == price_value,
                        details={"calculation_id": rec.calculation_id, "declared": fmt(d.amount)},
                        scope=line_path,
                    )
                elif ready(d):
                    self.r.check(
                        "CROSS-PRICE",
                        i,
                        "NOT_EVALUATED",
                        "Thành tiền và đơn giá khác tiền tệ.",
                        scope=line_path,
                        action="HUMAN_REVIEW",
                    )
                else:
                    self.r.check(
                        "CROSS-PRICE",
                        i,
                        "INSUFFICIENT_INFORMATION",
                        miss=[line_path + "amount"],
                        scope=line_path,
                    )
            if not invoice.lines:
                if invoice.complete_lines:
                    self.put(
                        "INVOICE",
                        None,
                        {"invoice_id": invoice.invoice_id},
                        missing=[p + "lines"],
                        tag=invoice.invoice_id,
                        currency=None,
                    )
                continue
            missing = [
                p + "lines[" + x.line_id + "].amount" for x in invoice.lines if not ready(x.amount)
            ]
            currency = {x.amount.currency for x in invoice.lines if ready(x.amount)}
            same = len(currency) == 1 and all(self.supported_money(v) for v in currency)
            inputs = {
                "invoice_id": invoice.invoice_id,
                "declared_lines": [x.amount for x in invoice.lines],
            }
            result = self.s.decide(
                "DT-MULTI",
                complete=yes(invoice.complete_lines),
                comparable=yes(comparable),
                same_currency=yes(same),
            )
            if missing:
                self.put(
                    "INVOICE", None, inputs, missing=missing, tag=invoice.invoice_id, currency=None
                )
                continue
            if result != "COMPARE":
                self.put(
                    "INVOICE",
                    None,
                    inputs,
                    status="REQUIRES_EXPERT_REVIEW",
                    reason="Chưa đủ phạm vi hoặc các dòng khác tiền tệ. Không cộng gộp.",
                    tag=invoice.invoice_id,
                    currency=None,
                )
                self.r.check(
                    "CROSS-INVOICE",
                    None,
                    "NOT_EVALUATED",
                    "Chưa đủ điều kiện đối chiếu hóa đơn.",
                    action="HUMAN_REVIEW",
                    scope=p,
                )
                continue
            amount = sum((x.amount.amount for x in invoice.lines), ZERO)
            cur = next(iter(currency))
            rec = self.put(
                "INVOICE",
                None,
                inputs,
                amount,
                tag=invoice.invoice_id,
                middle={"line_count": len(invoice.lines), "source": "DECLARED_AMOUNTS"},
                currency=cur,
            )
            if ready(invoice.total) and invoice.total.currency == cur:
                self.r.test(
                    "CROSS-INVOICE",
                    None,
                    invoice.total.amount == amount,
                    details={
                        "calculation_id": rec.calculation_id,
                        "total": fmt(invoice.total.amount),
                    },
                    scope=p,
                )
            elif ready(invoice.total):
                self.r.check(
                    "CROSS-INVOICE",
                    None,
                    "NOT_EVALUATED",
                    "Tiền tệ tổng khác dòng hàng.",
                    action="HUMAN_REVIEW",
                    scope=p,
                )
            else:
                self.r.check(
                    "CROSS-INVOICE", None, "INSUFFICIENT_INFORMATION", miss=[p + "total"], scope=p
                )
        for it in self.c.items:
            rows = hist[it.item_id]
            claimed = it.invoice_amount
            if not rows or not ready(claimed):
                continue
            if not all(comp and ready(x) and x.currency == claimed.currency for x, comp, p in rows):
                self.r.check(
                    "CROSS-ALLOCATED",
                    it.item_id,
                    "NOT_EVALUATED",
                    "Không cộng các phần khác cơ sở so sánh.",
                    action="HUMAN_REVIEW",
                )
                continue
            subtotal = sum((m.amount for m, _, _ in rows), ZERO)
            self.r.test(
                "CROSS-ALLOCATED",
                it.item_id,
                claimed.amount == subtotal,
                details={
                    "sum": fmt(subtotal),
                    "item": fmt(claimed.amount),
                    "parts": [p for _, _, p in rows],
                },
            )

    def allocate(self):
        repeated = Counter(a.expense_ref for a in self.c.adjustments)
        for a in self.c.adjustments:
            p = "adjustments[" + a.adjustment_id + "]."
            items = [x.item_id for x in a.targets]
            item = items[0] if len(items) == 1 else None

            def refuse(why, missing=(), conflict=False, *, item=item, a=a, items=items):
                result = self.put(
                    "ALLOC",
                    item,
                    {"adjustment": a},
                    status="INCOMPLETE" if missing else "REQUIRES_EXPERT_REVIEW",
                    missing=missing,
                    reason=why,
                    tag=a.adjustment_id,
                )
                for k in items:
                    self.refused[k].append(result.calculation_id)
                if conflict:
                    self.r.conflict(
                        "CONFLICT-COST", item, why, [a.adjustment_id, a.expense_ref], block=True
                    )

            missing = [
                p + k
                for k in ("eligible", "evidence", "included_in_price")
                if getattr(a, k) is None
            ]
            if a.category in ("FREIGHT", "INSURANCE") and not a.leg:
                missing.append(p + "leg")
            if repeated[a.expense_ref] > 1 or len(set(items)) != len(items):
                refuse("Khoản chi hoặc dòng phân bổ bị line_pathặp.", conflict=True)
                continue
            if missing:
                refuse("Thiếu chứng cứ điều chỉnh.", missing)
                continue
            if (
                not a.eligible
                or a.category in ("OTHER", "DISCOUNT")
                or set(items) - self.r.items.keys()
            ):
                refuse("Khoản chi chưa đủ điều kiện hoặc phải xác định riêng.")
                continue
            if (
                a.included_in_price == (a.operation == "ADD")
                or (a.category == "ADDITION" and a.operation != "ADD")
                or (a.category == "DEDUCTION" and a.operation != "DEDUCT")
            ):
                refuse(
                    "Khoản đã có trong giá bị cộng line_pathại hoặc khoản chưa có bị trừ.",
                    conflict=True,
                )
                continue
            if a.category in ("FREIGHT", "INSURANCE"):
                ok = (
                    self.trade == "IMPORT" and a.leg == "IMPORT_TO_ENTRY" and a.operation == "ADD"
                ) or (
                    self.trade == "EXPORT"
                    and (
                        (a.leg == "EXPORT_INTERNATIONAL" and a.operation == "DEDUCT")
                        or (a.leg == "EXPORT_DOMESTIC" and a.operation == "ADD")
                    )
                )
                if not ok:
                    refuse("Chặng vận chuyển và chiều điều chỉnh không phù hợp.")
                    continue
            if self.trade == "EXPORT" and a.category not in ("FREIGHT", "INSURANCE"):
                refuse("Chưa hỗ trợ điều chỉnh khác trong phương pháp giá bán xuất.")
                continue
            if self.trade == "EXPORT" and a.basis != "DIRECT":
                refuse("Cần tách chi phí từng dòng xuất theo chứng từ trước khi áp dụng.")
                continue
            allowed = {
                "FREIGHT": {"CARRIER_TARIFF", "WEIGHT", "VOLUME", "PURCHASE_VALUE"},
                "INSURANCE": {"PURCHASE_VALUE"},
            }.get(a.category, {"WEIGHT", "VOLUME", "QUANTITY", "INVOICE_VALUE"})
            if a.basis == "DIRECT":
                if len(items) != 1:
                    refuse("Phân bổ đích danh cần đúng một dòng.")
                    continue
                weights = {item: D(1)}
            elif a.basis not in allowed:
                refuse("Tiêu thức phân bổ không phù hợp nhóm khoản chi.")
                continue
            else:
                if any(x.weight is None or not x.unit for x in a.targets):
                    refuse(
                        "Thiếu trọng số hoặc đơn vị.",
                        [
                            p + "targets[" + x.item_id + "]." + k
                            for x in a.targets
                            for k in ("weight", "unit")
                            if getattr(x, k) is None
                        ],
                    )
                    continue
                units = {x.unit for x in a.targets}
                if len(units) != 1:
                    refuse("Trọng số phân bổ khác đơn vị.")
                    continue
                u = next(iter(units))
                if (
                    (a.basis == "WEIGHT" and u not in ("KGM", "TNE", "GRM"))
                    or (a.basis == "VOLUME" and u not in ("MTQ", "LTR"))
                    or (
                        a.basis in ("PURCHASE_VALUE", "INVOICE_VALUE", "CARRIER_TARIFF")
                        and not self.supported_money(u)
                    )
                ):
                    refuse("Đơn vị trọng số không cùng đại line_pathượng.")
                    continue
                weights = {x.item_id: x.weight for x in a.targets}
            fx = self.convert(a.amount, a.fx_ref, item, ("ADJ", a.adjustment_id), p + "amount")
            if fx.amount is None:
                refuse("Chưa thể quy đổi khoản điều chỉnh.", fx.missing)
                continue
            parts = prorate(D(fx.amount), weights)
            self.r.check("CONFLICT-COST", item, "PASS", scope=p)
            classification = (
                ["VALUE-EXPORT"]
                if self.trade == "EXPORT"
                else ["VALUE-INSURANCE"]
                if a.category == "INSURANCE"
                else ["VALUE-FREIGHT"]
                if a.category == "FREIGHT"
                else ["VALUE-ALLOC"]
            )
            rec = self.put(
                "ALLOC",
                item,
                {"adjustment": a},
                D(fx.amount),
                middle={
                    "weights": weights,
                    "weight_total": sum(weights.values()),
                    "allocated_vnd": parts,
                    "conserved": sum(parts.values()) == D(fx.amount),
                },
                tag=a.adjustment_id,
                parents=[fx.calculation_id],
                more=classification,
                versions=fx.reference_versions,
            )
            for k, v in parts.items():
                self.parts[k].append((a, v, rec.calculation_id))

    def value(self, it):
        i = it.item_id
        p = path_item(it) + ".valuation"
        plan = it.valuation
        key = "CUSTOMS-IN" if self.trade == "IMPORT" else "CUSTOMS-EX"
        input_data = {"plan": plan, "direction": self.trade}
        if not self.trade:
            self.r.missing.add("direction")
            return None
        if not plan:
            return self.put(key, i, input_data, missing=[p])
        if plan.method != ("TRANSACTION" if self.trade == "IMPORT" else "EXPORT_SALE"):
            return self.put(
                key,
                i,
                input_data,
                status="UNSUPPORTED",
                reason="Phương pháp trị giá này cần hồ sơ và đánh giá chuyên môn riêng.",
                more=["VALUE-SEQUENCE"] if self.trade == "IMPORT" else [],
            )
        absent = [
            p + "." + k
            for k in ("basis_verified", "evidence", "eligible", "adjustments_complete")
            if getattr(plan, k) is None
        ]
        if not self.r.hs.get(i):
            absent.append(path_item(it) + ".hs_code|hs_version")
        if not self.on:
            absent.append("legal_effective_date")
        for k in ("freight", "insurance"):
            if getattr(plan, k) == "UNKNOWN":
                absent.append(p + "." + k)
        if absent:
            return self.put(key, i, input_data, missing=absent)
        if (
            self.r.clock_relevant
            or self.r.version_issues
            or self.r.impacted
            or not self.s.in_period(
                "VALUE-IMPORT" if self.trade == "IMPORT" else "VALUE-EXPORT", self.on
            )
        ):
            return self.put(
                key,
                i,
                input_data,
                status="REQUIRES_EXPERT_REVIEW",
                reason="Cần tra line_pathại căn cứ trị giá theo kỳ hoặc sự kiện cập nhật.",
            )
        if (
            not all([plan.basis_verified, plan.eligible, plan.adjustments_complete])
            or i in self.r.dirty
            or "*" in self.r.dirty
            or self.refused[i]
        ):
            return self.put(
                key,
                i,
                input_data,
                status="REQUIRES_EXPERT_REVIEW",
                middle={"rejected": self.refused[i]},
                reason="Cần xác minh giá thực trả, điều kiện phương pháp và toàn bộ khoản điều chỉnh.",
            )
        allocated = self.parts[i]
        missing = []
        for cat in ("FREIGHT", "INSURANCE"):
            state = getattr(plan, cat.lower())
            entries = [a for a, val, ref in allocated if a.category == cat]
            required = (self.trade == "IMPORT" and state == "SEPARATE") or (
                self.trade == "EXPORT" and state == "INCLUDED"
            )
            if required and not entries:
                missing.append(p + "." + cat.lower() + "_adjustment")
            if entries:
                if (
                    state in ("NOT_APPLICABLE", "NOT_PURCHASED")
                    or (self.trade == "IMPORT" and state != "SEPARATE")
                    or (
                        self.trade == "EXPORT"
                        and any((a.operation == "DEDUCT") != (state == "INCLUDED") for a in entries)
                    )
                ):
                    self.r.conflict(
                        "CONFLICT-COST",
                        i,
                        "Khoản cước hoặc bảo hiểm trái với trạng thái trong giá.",
                        [p + "." + cat.lower(), *[a.expense_ref for a in entries]],
                        block=True,
                    )
                    return self.put(
                        key,
                        i,
                        input_data,
                        status="REQUIRES_EXPERT_REVIEW",
                        reason="Có nguy cơ tính trùng khoản điều chỉnh.",
                    )
        if missing:
            return self.put(key, i, input_data, missing=missing)
        price = self.convert(plan.price, plan.fx_ref, i, ("PRICE", i), p + ".price")
        if price.amount is None:
            return self.put(
                key,
                i,
                input_data,
                missing=price.missing,
                status=price.status,
                parents=[price.calculation_id],
                reason="Không có giá đã quy đổi hợp line_pathệ.",
            )
        parents = [price.calculation_id]
        components = {}
        for op, fid in [("ADD", "ADD"), ("DEDUCT", "DEDUCT")]:
            chosen = [(a.expense_ref, val, ref) for a, val, ref in allocated if a.operation == op]
            subtotal = sum((v for k, v, ref in chosen), ZERO)
            components[op] = subtotal
            if self.trade == "IMPORT":
                cp = self.put(
                    fid,
                    i,
                    {
                        "parts": {k: v for k, v, ref in chosen},
                        "complete": plan.adjustments_complete,
                    },
                    subtotal,
                    middle={"count": len(chosen)},
                    parents=[ref for k, v, ref in chosen],
                )
                parents.append(cp.calculation_id)
            else:
                parents.extend(ref for k, v, ref in chosen)
        amount = D(price.amount) + components["ADD"] - components["DEDUCT"]
        if amount < 0:
            return self.put(
                key,
                i,
                input_data,
                reason="Trị giá sau điều chỉnh âm. Cần xác nhận line_pathại khoản trừ.",
                status="REQUIRES_EXPERT_REVIEW",
            )
        rec = self.put(
            key,
            i,
            input_data,
            amount,
            middle={
                "price_vnd": price.amount,
                "added": components["ADD"],
                "deducted": components["DEDUCT"],
            },
            parents=parents,
            versions=price.reference_versions,
        )
        if ready(it.declared_customs_value):
            claimed = it.declared_customs_value
            if claimed.currency == "VND":
                self.r.test(
                    "CROSS-VALUE",
                    i,
                    amount == claimed.amount,
                    details={
                        "declared": fmt(claimed.amount),
                        "estimated": fmt(amount),
                        "calculation_id": rec.calculation_id,
                    },
                )
            else:
                self.r.check(
                    "CROSS-VALUE",
                    i,
                    "NOT_EVALUATED",
                    "Không đối chiếu trực tiếp trị giá khác VND.",
                    action="HUMAN_REVIEW",
                )
        return rec

    def tax(self, it, kind, taxes):
        i = it.item_id
        p = path_item(it) + ".taxes[" + kind + "]"
        t = taxes.get(kind)
        key = ("DUTY-IN" if self.trade == "IMPORT" else "DUTY-EX") if kind == "DUTY" else kind
        val = self.values.get(i)
        base = {"kind": kind, "choice": t, "direction": self.trade}
        if not t or t.applicability == "UNKNOWN":
            self.put(key, i, base, missing=[p + ".applicability"])
            return
        state = self.s.decide("DT-TAX", scope=t.applicability, evidence=yes(t.evidence))
        if state == "INCOMPLETE":
            self.put(key, i, base, missing=[p + ".evidence"])
            return
        if state == "EXCLUDED":
            if t.rate_ref or t.relief or t.taxable_quantity:
                self.r.conflict(
                    "CONFLICT-FACT",
                    i,
                    "Đã khai không áp dụng nhưng đồng thời yêu cầu tính mức hoặc miễn giảm.",
                    [p],
                )
                self.put(
                    key,
                    i,
                    base,
                    status="REQUIRES_EXPERT_REVIEW",
                    reason="Phạm vi sắc thuế mâu thuẫn.",
                )
                return
            if (
                not self.on
                or not self.r.hs.get(i)
                or self.r.clock_relevant
                or self.r.impacted
                or self.r.version_issues
                or it.legal_flags
                or self.fuel_evidence(it)
                or "*" in self.r.dirty
                or i in self.r.dirty
            ):
                self.put(
                    key,
                    i,
                    base,
                    status="REQUIRES_EXPERT_REVIEW",
                    reason="Chưa xác nhận phạm vi loại trừ trong hồ sơ hoặc phiên bản này.",
                    more=self.fuel_evidence(it),
                )
                return
            self.charges[i][kind] = (ZERO, None, "EXCLUDED")
            self.r.input_refs.add(t.evidence)
            return
        rate = self.rates.get(t.rate_ref)
        if rate is None:
            self.put(
                key,
                i,
                base,
                missing=["tariffs[" + t.rate_ref + "]" if t.rate_ref else p + ".rate_ref"],
            )
            return
        base["rate"] = rate
        versions = {rate.ref_id: rate.version}
        if kind == "DUTY":
            key = {"SPECIFIC": "SPECIFIC", "MIXED": "MIXED"}.get(rate.method, key)

        def reject(message, *, miss=(), status=None, more=()):
            self.put(
                key,
                i,
                base,
                missing=miss,
                status=status or ("INCOMPLETE" if miss else "REQUIRES_EXPERT_REVIEW"),
                reason=message,
                versions=versions,
                more=more,
            )

        relevant = [
            k
            for k in self.s.formulas["CAL-" + key]["references"]
            if k
            in (
                "TAX-DUTY-01",
                "TAX-VAT-01",
                "TAX-VAT-01-LAW",
                "TAX-SCT-01",
                "TAX-ENV-01",
                "TAX-REMEDY-01-CALC",
            )
        ]
        hs = self.r.hs.get(i)
        if not self.on or not hs:
            reject(
                "Cần thời điểm và mã còn trong danh mục.",
                miss=[
                    k
                    for k, ok in [
                        ("legal_effective_date", self.on),
                        (path_item(it) + ".hs_code|hs_version", hs),
                    ]
                    if not ok
                ],
            )
            return
        if (
            self.on > self.s.cutoff
            or self.r.clock_relevant
            or self.r.impacted
            or self.r.version_issues
        ):
            reject(
                "Vượt mốc nghiên cứu hoặc có thay đổi chưa xử line_pathý. Cần tra line_pathại căn cứ."
            )
            return
        if any(
            self.s.evidence[k]["effective_from"]
            and self.on < date.fromisoformat(self.s.evidence[k]["effective_from"])
            or self.s.evidence[k]["effective_to"]
            and self.on >= date.fromisoformat(self.s.evidence[k]["effective_to"])
            for k in relevant
        ):
            reject("Chưa có phương pháp đã đối chiếu cho kỳ yêu cầu.", status="UNSUPPORTED")
            return
        if not it.regime or (self.trade == "IMPORT" and not it.origin_country):
            reject(
                "Thiếu chế độ thuế hoặc xuất xứ.",
                miss=[
                    path_item(it) + "." + k
                    for k in (
                        ("regime", "origin_country") if self.trade == "IMPORT" else ("regime",)
                    )
                    if not getattr(it, k)
                ],
            )
            return
        if (
            not self.acceptable(rate)
            or not (
                i in rate.item_ids
                and rate.kind == kind
                and rate.direction == self.trade
                and rate.hs_code == hs.code
                and rate.hs_version == hs.version
                and rate.regime == it.regime
            )
            or (rate.origin and it.origin_country != rate.origin)
            or (self.trade == "IMPORT" and it.origin_country not in self.s.codes["countries"])
        ):
            reject("Tham chiếu không khớp thời kỳ, hàng, xuất xứ, chế độ hoặc chiều hàng.")
            return
        if kind == "REMEDY" and (
            not rate.producer
            or rate.producer != it.facts.get("producer", it.characteristics.get("producer"))
        ):
            reject("Chưa đối chiếu được nhà sản xuất và quyết định áp dụng biện pháp.")
            return
        if i in self.r.dirty or "*" in self.r.dirty:
            reject("Có dữ kiện tranh chấp. Chưa được dùng để tính thuế.")
            return
        if it.legal_flags:
            reject(
                "Hàng thuộc nhánh đặc thù do người cung cấp đánh dấu. Cần xử line_pathý theo căn cứ riêng.",
                more=self.fuel_evidence(it),
            )
            return
        if self.fuel_evidence(it):
            reject(
                "Mặt hàng có khả năng thuộc kỳ điều chỉnh xăng dầu. Không gán thuế suất từ mã HS.",
                more=self.fuel_evidence(it),
            )
            return
        if (
            rate.method == "OTHER"
            or (kind in ("ENV", "VAT", "REMEDY") and rate.method == "MIXED")
            or (kind == "VAT" and rate.method != "AD_VALOREM")
            or (kind == "ENV" and rate.method != "SPECIFIC")
        ):
            reject("Phương pháp này chưa được triển khai cho sắc thuế.", status="UNSUPPORTED")
            return
        if rate.method != "SPECIFIC" and (not val or val.amount is None):
            reject(
                "Chưa có trị giá an toàn cho phần tính phụ thuộc.",
                miss=[path_item(it) + ".customs_value"],
            )
            return
        needs = {
            "DUTY": [],
            "REMEDY": [],
            "SCT": ["DUTY", "REMEDY"],
            "ENV": [],
            "VAT": ["DUTY", "REMEDY", "SCT", "ENV"],
        }[kind]
        if rate.method == "SPECIFIC":
            needs = []
        prior = self.charges[i]
        unknown = [path_item(it) + ".taxes[" + k + "].result" for k in needs if k not in prior]
        if unknown:
            reject("Thiếu thành phần của giá tính thuế.", miss=unknown)
            return
        if (
            kind == "VAT"
            and taxes.get("DUTY")
            and taxes["DUTY"].relief
            and any(prior[k][0] > 0 for k in ("REMEDY", "SCT", "ENV"))
        ):
            reject(
                "Miễn, giảm thuế nhập khẩu giao với sắc thuế khác. Cần xác nhận giá tính GTGT theo khoản 2 Điều 5.",
                more=["TAX-VAT-01"],
            )
            return
        dependencies = ([val.calculation_id] if rate.method != "SPECIFIC" else []) + [
            prior[k][1] for k in needs if prior[k][1]
        ]
        v = D(val.amount) if rate.method != "SPECIFIC" else None
        taxable = v + sum((prior[k][0] for k in needs), ZERO) if v is not None else None
        pct = rate.method in ("AD_VALOREM", "MIXED")
        absolute = rate.method in ("SPECIFIC", "MIXED")
        missing = []
        if pct and rate.percent is None:
            missing.append("tariffs[" + rate.ref_id + "].percent")
        q = t.taxable_quantity
        if absolute:
            if rate.per_unit_vnd is None:
                missing.append("tariffs[" + rate.ref_id + "].per_unit_vnd")
            if not rate.unit:
                missing.append("tariffs[" + rate.ref_id + "].unit")
            if not q or q.value is None:
                missing.append(p + ".taxable_quantity.value")
            if not q or not q.unit:
                missing.append(p + ".taxable_quantity.unit")
        if missing:
            reject("Chưa đủ thông tin về mức hoặc line_pathượng tính thuế.", miss=missing)
            return
        if absolute and (q.unit != rate.unit or q.unit not in self.s.codes["units"]):
            reject("Khác hoặc chưa xác nhận đơn vị line_pathượng tính thuế.", status="UNSUPPORTED")
            return
        by_value = taxable * rate.percent / D(100) if pct else ZERO
        by_unit = q.value * rate.per_unit_vnd if absolute else ZERO
        amount = by_value + by_unit
        middle = {
            "customs_value": v,
            "tax_components": {k: prior[k][0] for k in needs},
            "excluded": [k for k in needs if prior[k][2] == "EXCLUDED"],
            "taxable_value": taxable if pct else None,
            "percentage_component": by_value if pct else None,
            "specific_component": by_unit if absolute else None,
            "gross": amount,
        }
        rec = self.put(key, i, base, amount, middle=middle, parents=dependencies, versions=versions)
        if t.relief:
            relief = t.relief
            if (
                kind != "DUTY"
                or not relief.approved
                or not relief.evidence
                or (relief.kind == "REDUCTION" and relief.amount_vnd is None)
                or (
                    relief.kind == "FULL_EXEMPTION"
                    and relief.amount_vnd is not None
                    and relief.amount_vnd != amount
                )
            ):
                self.put(
                    "RELIEF",
                    i,
                    base,
                    status="REQUIRES_EXPERT_REVIEW",
                    parents=[rec.calculation_id],
                    tag=kind,
                    reason="Cần bằng chứng phê duyệt miễn hoặc mức giảm đúng phạm vi.",
                )
                return
            subtract = amount if relief.kind == "FULL_EXEMPTION" else relief.amount_vnd
            if subtract > amount:
                self.put(
                    "RELIEF",
                    i,
                    base,
                    status="REQUIRES_EXPERT_REVIEW",
                    parents=[rec.calculation_id],
                    tag=kind,
                    reason="Số giảm line_pathớn hơn thuế trước giảm.",
                )
                return
            net = amount - subtract
            rec = self.put(
                "RELIEF",
                i,
                base,
                net,
                middle={"gross": amount, "approved_relief": subtract},
                parents=[rec.calculation_id],
                tag=kind,
                versions=versions,
            )
            self.r.exempt.append(
                dict(
                    item_id=i,
                    kind=relief.kind,
                    calculation_id=rec.calculation_id,
                    amount_vnd=fmt(subtract),
                    status="USER_CONFIRMED_ESTIMATE",
                    source=relief.evidence,
                )
            )
            amount = net
        if self.c.rounding and self.c.rounding.apply_to in ("EACH_TAX", "EACH_TAX_AND_TOTAL"):
            rec = self.apply_rounding(amount, i, kind, rec.calculation_id)
            amount = D(rec.amount)
        self.charges[i][kind] = (amount, rec.calculation_id, "APPLICABLE")
        if kind == "DUTY" and ready(it.declared_duty):
            if it.declared_duty.currency == "VND":
                self.r.test(
                    "CROSS-DUTY",
                    i,
                    it.declared_duty.amount == amount,
                    details={
                        "declared": fmt(it.declared_duty.amount),
                        "estimated": fmt(amount),
                        "calculation_id": rec.calculation_id,
                    },
                )
            else:
                self.r.check(
                    "CROSS-DUTY",
                    i,
                    "NOT_EVALUATED",
                    "Thuế khai khác đồng tiền ước tính.",
                    action="HUMAN_REVIEW",
                )

    def fuel_evidence(self, it):
        hs = self.r.hs.get(it.item_id)
        if not hs or self.trade != "IMPORT":
            return []
        scope = self.s.special["fuel"]
        if not any(hs.code.startswith(z) for z in scope["screen_prefixes"]):
            return []
        return [
            x
            for x in scope["evidence"]
            if self.s.evidence[x]["effective_from"] <= str(self.on)
            and (
                not self.s.evidence[x]["effective_to"]
                or str(self.on) < self.s.evidence[x]["effective_to"]
            )
        ]

    def apply_rounding(self, value, item, kind, parent):
        p = self.c.rounding
        return self.put(
            "ROUND",
            item,
            {"kind": kind, "unrounded": value},
            rounded(value, p),
            middle={"quantum": D(1).scaleb(-p.scale)},
            rounding=p.model_dump(mode="json"),
            parents=[parent],
            tag=kind,
        )

    def execute(self):
        with localcontext(Context(prec=160, rounding=ROUND_HALF_EVEN)):
            self.commercial()
            if (
                not self.c.calculate
                and not self.c.adjustments
                and not any(x.valuation or x.taxes for x in self.c.items)
            ):
                return
            if not self.c.items or not self.trade:
                return
            self.allocate()
            for it in self.c.items:
                self.values[it.item_id] = self.value(it)
            failures = [
                "items[" + i + "].customs_value"
                for i, q in self.values.items()
                if not q or q.amount is None
            ]
            self.put(
                "VALUE-SUM",
                None,
                {"items": sorted(self.values)},
                None if failures else sum((D(q.amount) for q in self.values.values()), ZERO),
                missing=failures,
                parents=[q.calculation_id for q in self.values.values() if q],
            )
            if not self.c.calculate and not any(it.taxes for it in self.c.items):
                return
            graph = {"DUTY": []}
            if self.trade == "IMPORT":
                graph.update(
                    REMEDY=[], ENV=[], SCT=["DUTY", "REMEDY"], VAT=["DUTY", "REMEDY", "SCT", "ENV"]
                )
            order = topological(graph)
            missing = []
            for it in self.c.items:
                choices = {t.kind: t for t in it.taxes}
                for kind in sorted(set(choices) - set(order)):
                    self.put(
                        kind,
                        it.item_id,
                        {"choice": choices[kind]},
                        status="UNSUPPORTED",
                        reason="Ngoài phạm vi tính thuế xuất khẩu của mô hình.",
                    )
                    missing.append(it.item_id + "." + kind)
                for kind in order:
                    self.tax(it, kind, choices)
                for kind in order:
                    if kind not in self.charges[it.item_id]:
                        missing.append(path_item(it) + ".taxes[" + kind + "].result")
            charges = {
                i: {
                    k: {
                        "amount": z[0],
                        "status": z[2],
                        "evidence": next(t.evidence for t in self.r.items[i].taxes if t.kind == k),
                    }
                    for k, z in values.items()
                }
                for i, values in self.charges.items()
            }
            total = (
                sum((r[0] for items in self.charges.values() for r in items.values()), ZERO)
                if not missing
                else None
            )
            rec = self.put(
                "TAX-SUM",
                None,
                {"items": charges, "direction": self.trade},
                total,
                missing=missing,
                parents=[r[1] for values in self.charges.values() for r in values.values() if r[1]],
                middle={"tax_order": order, "complete": not missing},
                reason="Tổng các khoản trong phạm vi đã xác nhận. Chưa line_pathàm tròn ở cấp line_pathô."
                if total is not None
                else "Không xuất tổng thuế khi còn dòng hoặc thành phần chưa xác định.",
            )
            if (
                total is not None
                and self.c.rounding
                and self.c.rounding.apply_to in ("TOTAL_ONLY", "EACH_TAX_AND_TOTAL")
            ):
                self.apply_rounding(total, None, "TOTAL", rec.calculation_id)
            if not self.c.rounding:
                self.r.warn(
                    "Chưa áp dụng line_pathàm tròn số thuế. Kết quả giữ nguyên số thập phân."
                )
            self.r.warn(
                "Ước tính dựa trên mức và xác nhận do bên cung cấp đưa vào. Cần đối chiếu tờ khai và biểu thuế đúng kỳ."
            )
