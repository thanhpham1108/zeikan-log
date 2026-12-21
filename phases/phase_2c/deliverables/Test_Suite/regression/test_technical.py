import json
from copy import deepcopy

import pytest
from conftest import ROOT
from decision_engine.codec import read
from decision_engine.engine import Engine, Snapshot


def results(d, k):
    return {x.validation for x in d.validation_results if x.rule_id == k}


@pytest.mark.parametrize(
    "typ,rule,ok,bad",
    [
        ("timestamp", "DATA-TIME", "2026-11-01T00:00:00", "2026-11-31T00:00:00"),
        ("text", "DATA-TEXT", "000012", 12),
        ("integer", "DATA-INTEGER", 0, True),
        ("numeric", "DATA-DECIMAL", "121.045", "1,11"),
        ("date", "DATA-DATE", "2024-02-29", "2026-02-29"),
    ],
)
def test_technical_limits(typ, rule, ok, bad, demo, eng):
    a = next(
        r
        for r in eng.snapshot.attrs.values()
        if r["type"] == typ and r["kind"] == "Gốc" and r["id"] not in ("ATTR-0002", "ATTR-0003")
    )
    for value, expected in [(ok, "PASS"), (bad, "FAIL"), (None, "INSUFFICIENT_INFORMATION")]:
        demo["attributes"] = [{"table": a["table"], "row_id": "R", "attributes": {a["id"]: value}}]
        assert expected in results(eng.evaluate(demo), rule)


@pytest.mark.parametrize(
    "key,value,expected",
    [
        ("direction", None, "VAL-DIRECTION"),
        ("legal_effective_date", None, "VAL-DATE"),
        ("hs_version", None, "VAL-HS-VERSION"),
        ("items", [], "VAL-ITEMS"),
    ],
)
def test_gates(key, value, expected, demo, eng):
    demo.update(stage="PRE_SUBMISSION")
    assert "PASS" in results(eng.evaluate(demo), expected)
    demo[key] = value
    d = eng.evaluate(demo)
    assert d.audit["blocked"] and results(d, expected) & {"FAIL", "INSUFFICIENT_INFORMATION"}
    demo["stage"] = "DRAFT"
    assert not eng.evaluate(demo).audit["blocked"]


def test_role(eng, demo):
    demo.update(
        procedure_code="A11",
        customs_office="02CI",
        registered_at="2026-12-14T00:00:00+07:00",
        amended_at="2026-12-13T23:59:59+07:00",
        declared_item_count=2,
        parties=[dict(party_id="1", role="IMPORTER")],
        shipment={
            "package_count": -1,
            "package_unit": "BOX",
            "gross_weight": {"value": 2, "unit": "KGM"},
            "net_weight": {"value": 3, "unit": "KGM"},
        },
        declaration_number="001\n22",
    )
    d = eng.evaluate(demo)
    for k in ("CROSS-DATE", "CROSS-COUNT", "CROSS-WEIGHT", "VAL-IDENTIFIER", "DATA-COUNT"):
        assert "FAIL" in results(d, k)
    assert "INSUFFICIENT_INFORMATION" in results(d, "VAL-PARTY")
    assert all(
        any(x.rule_id == k and x.action == "HUMAN_REVIEW" for x in d.validation_results)
        for k in ("VAL-OFFICE", "VAL-PROCEDURE")
    )
    demo.update(
        amended_at=demo["registered_at"],
        declared_item_count=1,
        shipment={
            "gross_weight": {"value": 3, "unit": "KGM"},
            "net_weight": {"value": 3, "unit": "KGM"},
        },
    )
    d = eng.evaluate(demo)
    for k in ("CROSS-DATE", "CROSS-COUNT", "CROSS-WEIGHT"):
        assert "PASS" in results(d, k)


def test_stages(demo, eng):
    demo.update(stage="PRE_SUBMISSION", customs_office="!", procedure_code="a.")
    i = demo["items"][0]
    i.update(
        line_number="",
        description=" ",
        origin_country="XX",
        quantity_1={"value": 0},
        quantity_2={"value": 1, "unit": "BAD"},
        unit_price={"amount": 0, "currency": "ZZZ"},
    )
    d = eng.evaluate(demo)
    assert d.audit["blocked"]
    for k in ["VAL-LINE", "VAL-DESCRIPTION", "VAL-PAIR"]:
        assert "INSUFFICIENT_INFORMATION" in results(d, k)
    for k in ["VAL-COUNTRY", "VAL-UNIT", "VAL-CURRENCY", "VAL-PROCEDURE", "VAL-OFFICE"]:
        assert "FAIL" in results(d, k)
    i.update(line_number="01", description="Thử")
    demo["items"].append({**i, "item_id": "B"})
    assert "CONFLICTING_EVIDENCE" in results(eng.evaluate(demo), "CONFLICT-DUPLICATE")


def test_direct_conflict(tmp_path):
    data = read(ROOT / "fixtures/repository.json")
    item = data["rules"][0]
    item["requirement_type"] = "PROHIBITION"
    other = deepcopy(item)
    other.update(
        requirement_type="LICENSE",
        rule_id="SIM-PERMIT",
        rule_version="SIM-V2",
        source_version_id="SIM-V2",
        requirements=[],
    )
    data["rules"].append(other)
    data["tables"]["regulatory_rules"].append(
        ["SIM-V2", "SIM-PERMIT", "sim", item["effective_from"], None, "UNVERIFIED"]
    )
    p = tmp_path / "repo.json"
    p.write_text(json.dumps(data))
    e = Engine(Snapshot(fixture=p))
    x = read(ROOT / "fixtures/case.json")
    assert "CONFLICTING_EVIDENCE" in results(e.evaluate(x), "CONFLICT-CONTROL")
    x["facts"]["standard_customs_dossier"] = False
    assert not e.evaluate(x).conflicts
    x.pop("facts")
    assert not e.evaluate(x).conflicts and e.evaluate(x).missing_attributes


def test_currency_origin(eng, demo):
    demo["facts"] = {"claims_special_tariff": True}
    demo["shipment"] = {"exporting_country": "CN"}
    demo["items"][0].pop("origin_country")
    assert "items[A].origin_country" in eng.evaluate(demo).missing_attributes
