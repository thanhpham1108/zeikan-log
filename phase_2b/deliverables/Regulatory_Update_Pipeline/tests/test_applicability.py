"""Synthetic, anonymous conditions and tests of enumeration, dates and negative evidence."""

import pytest
from mapping.logic import *
from mapping.hs import compiled_scope, canonical, read_codes
from mapping.policies import rules
from mapping.evidence import expressions
from normalization.structure import temporal
from retrieval.query import ensure_input, doc_on


@pytest.mark.parametrize(
    "s,c",
    [
        ("Chương 1", "01"),
        ("85.07", "8507"),
        ("0101.21.00", "01012100"),
        ("8507 90 92", "85079092"),
        ("0000.00.01", "00000001"),
        ("080.2", None),
        ("abc", None),
        ("1", None),
    ],
)
def test_hs_parser(s, c):
    assert canonical(s) == c


@pytest.mark.parametrize("prefix", ["01", "0101", "010121", "85079092"])
def test_known_hierarchy_only(inv, prefix):
    scope = compiled_scope("EXPLICIT_PREFIX", [prefix], True)
    assert inv.expand(scope) == [c for c in inv.data if c.startswith(prefix)]
    assert len(inv.expand(scope)) > 0


def test_expansion_opt_in(inv):
    assert not inv.expand(compiled_scope("EXPLICIT_PREFIX", ["01"]))
    assert not inv.expand(compiled_scope("UNRESOLVED", ["8507"], True))
    assert not inv.expand(compiled_scope("DESCRIPTION_ONLY", ["8507"], True))
    assert not inv.expand(compiled_scope("STRUCTURAL", ["8507"], True))
    assert not inv.expand(compiled_scope("GENERAL_APPLICABILITY", []))
    with pytest.raises(ValueError):
        inv.expand(dict(kind="EXPLICIT_EXACT", codes=["01012100"], target_version="HS-2017"))


def test_hierarchy_range_order_and_section(inv):
    codes = inv.order[:12]
    expr = compiled_scope("EXPLICIT_RANGE", [codes[0], codes[-1]])
    assert inv.expand(expr) == codes
    with pytest.raises(ValueError):
        inv.expand({**expr, "codes": list(reversed(expr["codes"]))})
    section = inv.data[codes[0]]["section_id"]
    assert codes[0] in inv.expand(compiled_scope("SECTION", [], True, section_id=section))


def test_explicit_exclusions(inv):
    m = compiled_scope("MIXED_CONDITIONS", ["8507", "85071092"], True, exclude=["850790"])
    assert "85071092" in inv.expand(m) and "85079092" not in inv.expand(m)
    assert len(set(inv.expand(m))) == len(inv.expand(m))
    with pytest.raises(ValueError):
        inv.expand({**m, "exclude": ["99999999"]})
    with pytest.raises(ValueError):
        inv.expand(compiled_scope("DESCRIPTION_MATCH", ["85071092"]))


@pytest.mark.parametrize(
    "code,direction,version",
    [
        (1012100, "IMPORT", NOM),
        ("0101210", "IMPORT", NOM),
        ("01012100", "IN", NOM),
        ("01012100", "EXPORT", "2017"),
        ("０１０１２１００", "IMPORT", NOM),
    ],
)
def test_invalid_hs_input(code, direction, version):
    with pytest.raises(ValueError):
        ensure_input(code, direction, version)


@pytest.mark.parametrize(
    "op,y,x,expect",
    [
        ("EQUALS", "01", "01", YES),
        ("EQUALS", "01", 1, REVIEW),
        ("NOT_EQUALS", "ZZ", "VN", YES),
        ("GREATER_THAN", 2, "2.00", NO),
        ("AT_LEAST", 2, "2.00", YES),
        ("AT_MOST", 2, "2.00", YES),
        ("BETWEEN", ["2025-01-01", "2025-01-21"], "2025-01-21", YES),
        ("BETWEEN", [0, 10], "10.000000001", NO),
        ("LESS_THAN", 10, "9.999999", YES),
        ("LESS_THAN", 10, "0", YES),
        ("LESS_THAN", 10, None, MISSING),
        ("EXISTS", None, "  ", MISSING),
        ("EXISTS", None, False, YES),
        ("IN", ["US", "LA"], "LA", YES),
        ("NOT_IN", ["US", "LA"], "LA", NO),
        ("PREFIX_MATCH", "01", "01012100", YES),
        ("PREFIX_MATCH", "01", 1012100, REVIEW),
    ],
)
def test_operators(op, y, x, expect):
    assert evaluate(cond("value", y, op), dict(value=x))["status"] == expect


@pytest.mark.parametrize(
    "field,value",
    [
        ("chemical_mass_kg", -1),
        ("mass_percent", 101),
        ("mass_percent", "NaN"),
        ("mass_percent", "inf"),
        ("parts_count_pieces", "2.5"),
        ("quantity", False),
        ("origin_country", "CN1"),
        ("origin_country", "cn"),
        ("hs_code", 1012100),
        ("trade_direction", "X"),
    ],
)
def test_invalid_fact(field, value):
    v = evaluate(cond(field, None, "EXISTS"), {field: value})
    assert v == dict(status=REVIEW, missing_fields=[], review_fields=[field])


def test_four_states_and_short_circuit():
    a, b = cond("is_mixture"), cond("mass_percent", 5, "LESS_THAN")
    assert evaluate(AND(a, b), {"is_mixture": False})["status"] == NO
    assert evaluate(OR(a, b), {"is_mixture": True})["status"] == YES
    assert evaluate(NOT(a), {})["status"] == MISSING
    assert evaluate(NOT(b), {"mass_percent": "unknown"})["status"] == REVIEW
    assert evaluate(AND(a, b), {"is_mixture": True})["missing_fields"] == ["mass_percent"]
    assert evaluate(AND(a, b), {"is_mixture": True, "mass_percent": 0})["status"] == YES


def test_conditional_exemption():
    trigger = cond("trade_direction", "IMPORT")
    e = AND(cond("chemical_mass_kg", 1, "LESS_THAN"), cond("new_chemical_test"))

    def result(**kw):
        return trigger_and_exceptions(trigger, [e], dict(trade_direction="IMPORT", **kw))

    assert result(chemical_mass_kg=0)["missing_fields"] == ["new_chemical_test"]
    assert result(chemical_mass_kg="0.99", new_chemical_test=True)["exception_matches"] == [0]
    assert result(chemical_mass_kg="1", new_chemical_test=True)["status"] == YES
    assert result(chemical_mass_kg="0.99", new_chemical_test=False)["status"] == YES
    assert result(chemical_mass_kg=-1, new_chemical_test=True)["status"] == REVIEW


def test_conditions_dictionary_and_ids():
    items = rules()
    assert len({x.code for x in items}) == len(items)
    fields = set()
    for rule in items:
        for _, tree in expressions(rule):
            check(tree)
            fields.update(v["field"] for v in leaves(tree))
    assert expression_schema(fields) == read(CFG / "condition.schema.json")


@pytest.mark.parametrize(
    "malformed",
    [
        {"operator": "DROP"},
        cond("not_a_registered_field"),
        AND(),
        cond("quantity", [2, 1], "BETWEEN"),
        {"operator": "NOT", "conditions": []},
        dict(cond("value"), extra="no"),
        {"operator": "AND", "conditions": [cond("value")] * 129},
    ],
)
def test_reject_unknown_nodes(malformed):
    with pytest.raises((ValueError, fastjsonschema.JsonSchemaException)):
        evaluate(malformed, {})


def test_expression_depth():
    e = cond("value")
    for _ in range(14):
        e = NOT(e)
    with pytest.raises(ValueError):
        evaluate(e, {})


@pytest.mark.parametrize(
    "n,at,state",
    [
        ("69/2018/NĐ-CP", "2026-09-05", "REPLACED"),
        ("04/2023/TT-BXD", "2026-12-20", "AMENDED_CHECK_SCOPE"),
        ("04/2023/TT-BXD", "2027-07-01", "REPLACED"),
        ("10/2024/TT-BXD", "2026-07-01", "REPLACED"),
        ("22/2023/TT-BNNPTNT", "2024-01-30", "FUTURE"),
        ("46/2026/NĐ-CP", "2026-04-06", "SUSPENDED_RECHECK"),
        ("25/2026/NQ-CP", "2026-07-01", "WINDOW_PASSED"),
    ],
)
def test_verified_time_overrides(n, at, state):
    assert temporal(dict(number=n, effective="2022-12-30"), at)[2] == state


def test_date_end_exclusive():
    assert valid_on("2026-06-30", "2026-01-01", "2026-07-01")
    assert not valid_on("2026-07-01", "2026-01-01", "2026-07-01")
    assert not valid_on("2026-01-01", None)
    assert doc_on(dict(effective_from=None), "2026-01-01") == "DATE_UNCONFIRMED"
