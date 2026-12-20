from copy import deepcopy
from decimal import Decimal as D

import pytest
from decision_engine.calculations import rounded
from decision_engine.models import Rounding


def rec(d, formula, item=None):
    return next(
        r
        for r in d.calculation_results
        if r.formula_id == "CAL-" + formula and (item is None or r.item_id == item)
    )


def val(d, f, item=None):
    x = rec(d, f, item).amount
    return D(x) if x is not None else None


def exp(tax):
    it = tax["items"][0]
    tax["direction"] = "EXPORT"
    tax["tariffs"] = tax["tariffs"][:1]
    tax["tariffs"][0].update(direction="EXPORT", percent="3")
    it["taxes"] = it["taxes"][:1]
    it["valuation"]["method"] = "EXPORT_SALE"
    return it


def adj(id, category, amount, op="ADD", leg="IMPORT_TO_ENTRY"):
    return dict(
        adjustment_id=id,
        expense_ref=id,
        category=category,
        operation=op,
        leg=leg,
        amount=dict(currency="VND", amount=str(amount)),
        basis="DIRECT",
        targets=[{"item_id": "A"}],
        eligible=True,
        evidence="SYNTHETIC",
        included_in_price=op == "DEDUCT",
    )


@pytest.mark.parametrize(
    "f,expected",
    [
        ("DUTY-IN", "500"),
        ("REMEDY", "200"),
        ("SCT", "1070"),
        ("ENV", "100"),
        ("VAT", "949.60"),
        ("TAX-SUM", "2819.60"),
    ],
)
def test_components(eng, tax, f, expected):
    d = eng.evaluate(tax)
    assert val(d, f) == D(expected)
    assert rec(d, f).status == "ESTIMATED_CALCULATION"
    ids = set()
    for x in d.calculation_results:
        assert set(x.depends_on) <= ids
        assert x.calculation_id not in ids
        ids.add(x.calculation_id)
    assert d.authorization == "NO_CUSTOMS_CLEARANCE"


def test_invoice(eng, ship):
    d = eng.evaluate(ship)
    assert val(d, "LINE") == D("31.00") and val(d, "INVOICE") == 50
    assert [
        (r.amount, r.currency) for r in d.calculation_results if r.formula_id == "CAL-INVOICE"
    ] == [("50", "USD"), ("33", "EUR")]
    ship["invoices"][0]["total"]["amount"] = "31"
    ship["invoices"][0]["lines"][0]["unit_price"]["amount"] = "31"
    ship["items"][0]["invoice_amount"]["amount"] = "50"
    d = eng.evaluate(ship)
    assert {"CROSS-PRICE", "CROSS-INVOICE", "CROSS-ALLOCATED"} <= {
        r.rule_id for r in d.validation_results if r.validation == "FAIL"
    }
    ship["invoices"][0]["lines"][1]["amount"]["currency"] = "EUR"
    assert val(eng.evaluate(ship), "INVOICE") is None


def test_import_adjustments(eng, tax):
    p = tax["items"][0]["valuation"]
    p.update(freight="SEPARATE", insurance="SEPARATE")
    tax["adjustments"] = [
        adj("F", "FREIGHT", 120),
        adj("I", "INSURANCE", 35),
        adj("M", "DEDUCTION", 45, "DEDUCT"),
    ]
    d = eng.evaluate(tax)
    assert [val(d, f) for f in ("ADD", "DEDUCT", "CUSTOMS-IN")] == [155, 45, 10110]
    p["freight"] = "INCLUDED"
    d = eng.evaluate(tax)
    assert val(d, "CUSTOMS-IN") is None and any(x.code == "CONFLICT-COST" for x in d.conflicts)
    p["freight"] = "SEPARATE"
    tax["adjustments"][2]["expense_ref"] = "I"
    assert val(eng.evaluate(tax), "CUSTOMS-IN") is None


def test_export(eng, tax):
    i = exp(tax)
    p = i["valuation"]
    assert val(eng.evaluate(tax), "DUTY-EX") == 300
    p.update(freight="INCLUDED", insurance="INCLUDED", price=dict(amount=11000, currency="VND"))
    tax["adjustments"] = [
        adj("F", "FREIGHT", 250, "DEDUCT", "EXPORT_INTERNATIONAL"),
        adj("I", "INSURANCE", 100, "DEDUCT", "EXPORT_INTERNATIONAL"),
    ]
    assert val(eng.evaluate(tax), "CUSTOMS-EX") == 10650
    tax["adjustments"][0]["leg"] = "IMPORT_TO_ENTRY"
    assert val(eng.evaluate(tax), "CUSTOMS-EX") is None


def test_distribution(eng, tax):
    a = tax["items"][0]
    b = deepcopy(a)
    b.update(item_id="B", line_number="02")
    a["valuation"]["price"]["amount"] = "9000"
    b["valuation"]["price"]["amount"] = "1110"
    tax["items"].append(b)
    assert val(eng.evaluate(tax), "VALUE-SUM") == 10110
    x = adj("A", "FREIGHT", 100)
    x.update(
        basis="WEIGHT",
        targets=[
            dict(item_id="B", weight="3", unit="KGM"),
            dict(item_id="A", weight="1", unit="KGM"),
        ],
    )
    tax["adjustments"] = [x]
    for it in (a, b):
        it["valuation"]["freight"] = "SEPARATE"
    d = eng.evaluate(tax)
    assert (
        rec(d, "ALLOC").intermediate["allocated_vnd"] == {"A": "25", "B": "75"}
        and val(d, "VALUE-SUM") == 10210
    )
    x["targets"][1]["unit"] = "GRM"
    assert val(eng.evaluate(tax), "VALUE-SUM") is None


def test_currency(eng, tax):
    p = tax["items"][0]["valuation"]
    p.update(price=dict(amount="100", currency="USD"))
    d = eng.evaluate(tax)
    assert val(d, "FX") is None and val(d, "ENV") == 100
    assert "items[A].valuation.fx_ref" in d.missing_attributes
    p.update(fx_ref="USD")
    fx = dict(
        ref_id="USD",
        version="v3",
        source="TEST",
        valid_from="2026-12-14",
        valid_to="2026-12-21",
        status="SYNTHETIC",
        currency="USD",
        vnd_per_unit="25123.45",
        basis="CUSTOMS_WEEK",
    )
    tax.update(fx_rates=[fx])
    d = eng.evaluate(tax)
    assert val(d, "FX") == D("2512345.00") and rec(d, "FX").reference_versions["USD"] == "v3"
    fx["currency"] = "EUR"
    assert val(eng.evaluate(tax), "FX") is None
    fx.update(currency="USD", valid_from="2026-12-15")
    assert val(eng.evaluate(tax), "FX") is None
    p["price"]["currency"] = "XAU"
    assert rec(eng.evaluate(tax), "FX").status == "UNSUPPORTED"


@pytest.mark.parametrize("method,result", [("SPECIFIC", 140), ("MIXED", 640)])
def test_quantity(eng, tax, method, result):
    i = tax["items"][0]
    r = tax["tariffs"][0]
    r.update(method=method, unit="H87", per_unit_vnd="20")
    if method == "SPECIFIC":
        r.pop("percent")
    i.update(
        quantity_1=dict(value=19, unit="H87"),
        quantity_2=dict(value=21, unit="KGM"),
        declared_taxable_quantity=dict(value=22, unit="H87"),
    )
    q = dict(value=7, unit="H87")
    i["taxes"][0]["taxable_quantity"] = q
    assert val(eng.evaluate(tax), method) == result
    q["unit"] = "KGM"
    assert val(eng.evaluate(tax), method) is None
    q.pop("value")
    assert rec(eng.evaluate(tax), method).status == "INCOMPLETE"


def test_exemption(eng, tax):
    t = tax["items"][0]["taxes"][0]
    t.update(relief=dict(kind="REDUCTION", amount_vnd=100, approved=True, evidence="TEST"))
    d = eng.evaluate(tax)
    assert val(d, "RELIEF") == 400 and val(d, "VAT") is None and val(d, "TAX-SUM") is None
    t["relief"].update(amount_vnd=501)
    assert val(eng.evaluate(tax), "RELIEF") is None
    t["relief"] = dict(kind="FULL_EXEMPTION", approved=True, evidence="TEST")
    assert val(eng.evaluate(tax), "RELIEF") == 0
    t["relief"]["approved"] = False
    assert val(eng.evaluate(tax), "RELIEF") is None


@pytest.mark.parametrize(
    "field,wrong",
    [
        ("valid_to", "2026-12-14"),
        ("origin", "CN"),
        ("regime", "OTHER"),
        ("hs_code", "04090000"),
        ("direction", "EXPORT"),
        ("status", "UNVERIFIED"),
        ("version", None),
        ("percent", None),
        ("item_ids", ["X"]),
    ],
)
def test_wrong_tariff(eng, tax, field, wrong):
    tax["tariffs"][0][field] = wrong
    if field == "version":
        with pytest.raises(ValueError):
            eng.evaluate(tax)
        return
    d = eng.evaluate(tax)
    assert val(d, "DUTY-IN") is None and val(d, "TAX-SUM") is None


def test_zero_not_missing(eng, tax):
    r = tax["tariffs"][0]
    r["percent"] = "0"
    i = tax["items"][0]
    i.update(
        declared_duty=dict(amount="50", currency="VND"),
        declared_customs_value=dict(amount=9999, currency="VND"),
    )
    d = eng.evaluate(tax)
    assert val(d, "DUTY-IN") == 0 and val(d, "TAX-SUM") is not None
    assert {"CROSS-DUTY", "CROSS-VALUE"} <= {
        x.rule_id for x in d.validation_results if x.validation == "FAIL"
    }
    r.pop("percent")
    d = eng.evaluate(tax)
    assert val(d, "DUTY-IN") is None and val(d, "TAX-SUM") is None
    assert val(d, "ENV") == 100 and val(d, "REMEDY") == 200


@pytest.mark.parametrize("mode,n", [("HALF_UP", "13"), ("HALF_EVEN", "12"), ("DOWN", "12")])
def test_round(eng, tax, mode, n):
    p = dict(mode=mode, scale=0, policy_ref="TEST", apply_to="EACH_TAX_AND_TOTAL")
    assert rounded(D("12.5"), Rounding(**p)) == D(n)
    tax.update(rounding=p)
    tax["tariffs"][0]["percent"] = "0.125"
    assert val(eng.evaluate(tax), "ROUND") == D(n)


def test_flags(eng, tax):
    tax["items"][0]["legal_flags"] = ["OTHER"]
    assert val(eng.evaluate(tax), "TAX-SUM") is None
    tax["mode"] = "RESEARCH"
    with pytest.raises(ValueError):
        eng.evaluate(tax)


def test_all_components(eng, tax):
    for t in tax["items"][0]["taxes"]:
        t.pop("rate_ref")
        t.pop("taxable_quantity", None)
        t["applicability"] = "NOT_APPLICABLE"
    assert val(eng.evaluate(tax), "TAX-SUM") == 0
    tax["items"][0]["taxes"][0].pop("evidence")
    assert val(eng.evaluate(tax), "TAX-SUM") is None
