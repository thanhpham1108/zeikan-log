"""Independent boolean oracle over the subset actually emitted by the 2B compiler."""

from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from itertools import product

import pytest
from conftest import ENGINE
from decision_engine.codec import read
from decision_engine.conditions import evaluate
from decision_engine.registry import Registry

RULES = [*read(ENGINE / "rules/phase2b.json"), *read(ENGINE / "rules/amendments.json")]


def compare_value(v):
    if isinstance(v, str) and "-" in v and len(v) == 10:
        return date.fromisoformat(v)
    return Decimal(str(v))


def oracle(n, values):
    op = n["operator"]
    if op in ("NOT", "OR", "AND"):
        vals = [oracle(i, values) for i in n["conditions"]]
        if op == "NOT":
            return None if vals[0] is None else not vals[0]
        if op == "OR":
            return True if True in vals else None if None in vals else False
        return False if False in vals else None if None in vals else True
    a = values.get(n["field"])
    b = n.get("value")
    if a is None:
        return None
    if op == "EQUALS":
        return a == b
    if op == "EXISTS":
        return True
    if op == "PREFIX_MATCH":
        return a.startswith(b)
    if op == "IN":
        return a in b
    if op == "BETWEEN":
        return compare_value(b[0]) <= compare_value(a) <= compare_value(b[1])
    x, y = compare_value(a), compare_value(b)
    return {
        "GREATER_THAN": x > y,
        "LESS_THAN": x < y,
        "GREATER_OR_EQUAL": x >= y,
        "LESS_OR_EQUAL": x <= y,
    }[op]


def leaves(n):
    if "field" in n:
        yield n
    for c in n.get("conditions", []):
        yield from leaves(c)


def opts(n, truth):
    op = n["operator"]
    b = n.get("value")
    if op == "EQUALS":
        return b if truth else not b if type(b) is bool else "ZZ" if isinstance(b, str) else b + 1
    if op == "EXISTS":
        return "x" if truth else None
    if op == "IN":
        return b[0] if truth else "ZZ"
    if op == "PREFIX_MATCH":
        return b + "11" if truth else "ZZ"
    if op == "BETWEEN":
        return (
            b[0]
            if truth
            else str(
                compare_value(b[1])
                + (timedelta(days=1) if isinstance(compare_value(b[1]), date) else 1)
            )
        )
    x = compare_value(b)
    step = timedelta(days=1) if isinstance(x, date) else 1
    if op == "LESS_THAN":
        return str(x - step if truth else x)
    if op == "GREATER_THAN":
        return str(x + step if truth else x)
    return str(x if truth else x - step)


@pytest.mark.parametrize("r", RULES, ids=lambda r: r["rule_id"] + "@" + r["rule_version"])
def test_safety_each_version(r, snap):
    rule = snap.registry.rules[r["rule_id"] + "@" + r["rule_version"]]
    assert rule.action != "BLOCK" and rule.verification_status != "VERIFIED"
    assert rule.effective(rule.effective_from) and not rule.effective(
        rule.effective_from - timedelta(days=1)
    )
    if rule.effective_to:
        assert not rule.effective(rule.effective_to)
    assert all(snap.citation(k)["url"] for k in rule.legal_reference_ids)
    for t in [
        r["applicability_conditions"],
        *[x["condition"] for x in r["exceptions"] + r["requirements"] if x["condition"]],
    ]:
        assert evaluate(t, {}).value is None
        nodes = list(leaves(t))
        for target in [True, False]:
            vals = {n["field"]: opts(n, target) for n in nodes}
            assert evaluate(t, vals).value is oracle(t, vals)
            for n in nodes:
                f = {n["field"]: opts(n, target)}
                assert evaluate(n, f).value is oracle(n, f)
                if n["operator"] != "EXISTS":
                    assert oracle(n, f) is target


@pytest.mark.parametrize("id", [t["id"] for t in read(ENGINE / "rules/decisions.json")])
def test_unique_hit(id, snap):
    t = next(t for t in snap.tables if t["id"] == id)
    for keys in product(*t["dimensions"].values()):
        m = dict(zip(t["dimensions"], keys))
        hits = [r["outcome"] for r in t["rows"] if m == r["when"]]
        assert len(hits) == 1 and hits == [snap.decide(id, **m)]


@pytest.mark.parametrize(
    "scenario",
    [
        "empty_id",
        "bad_reference",
        "bad_operator",
        "cycle",
        "overlap",
        "legal_block",
        "unknown_fact",
    ],
)
def test_registry_reject(snap, scenario):
    q = deepcopy(next(r for r in RULES if r["rule_id"] == "VN-R-IM-ENTRY"))
    q["dependencies"] = []
    rows = [q]
    if scenario == "empty_id":
        q["rule_id"] = "!"
    elif scenario == "bad_reference":
        q["legal_reference_ids"] = ["BADDOC"]
    elif scenario == "bad_operator":
        q["applicability_conditions"]["operator"] = "DYNAMIC"
    elif scenario == "cycle":
        q["dependencies"] = [q["rule_id"]]
    elif scenario == "overlap":
        rows.append({**q, "rule_version": "FUTURE"})
    elif scenario == "legal_block":
        q["action"] = "BLOCK"
    else:
        q["required_facts"] += ["NO_SUCH"]
    with pytest.raises(ValueError):
        Registry(
            rows,
            attributes=snap.attrs,
            facts=snap.registry.facts,
            evidence=snap.evidence,
            domains=snap.domains,
            handlers={"regulatory"},
            document_types=snap.doc_types,
        )
