import unicodedata
from decimal import Decimal
from itertools import product

import pytest
from decision_engine.calculations import prorate
from decision_engine.codec import strict_loads
from decision_engine.conditions import InvalidRule, evaluate, inspect_expr, topological
from decision_engine.models import Absent, Case, Money
from decision_engine.trace import MISSING, state


def pred(k="x", v=True):
    return dict(operator="EQUALS", field=k, value=v)


@pytest.mark.parametrize("x,y", list(product([True, False, None], repeat=2)))
def test_kleene(x, y):
    vals = {"x": x, "y": y}
    for op, expected in [
        ("AND", False if x is False or y is False else True if x is y is True else None),
        ("OR", True if x is True or y is True else False if x is y is False else None),
    ]:
        assert evaluate({"operator": op, "conditions": [pred(), pred("y")]}, vals).value is expected
    assert evaluate(dict(operator="NOT", conditions=[pred()]), vals).value is (
        None if x is None else not x
    )


@pytest.mark.parametrize(
    "op,val,ok,bad",
    [
        ("IN", ["VN", "JP"], "JP", "TH"),
        ("NOT_IN", ["A", "B"], "C", "B"),
        ("EQUALS", "Đường", unicodedata.normalize("NFD", "Đường"), "Đá"),
        ("NOT_EQUALS", False, True, False),
        ("GREATER_THAN", 3, 4, 3),
        ("GREATER_OR_EQUAL", 3, 3, 2),
        ("LESS_THAN", "25.50", "25.499", "25.500"),
        ("LESS_OR_EQUAL", "20", "20", "21"),
        ("BETWEEN", [2, 4], 4, 5),
        ("PREFIX_MATCH", "0101", "01012100", "1012100"),
    ],
)
def test_operator(op, val, ok, bad):
    expression = dict(operator=op, field="a", value=val)
    assert evaluate(expression, {"a": ok}).value is True
    assert evaluate(expression, {"a": bad}).value is False
    assert evaluate(expression, {}).missing == {"a"}


@pytest.mark.parametrize(
    "op,expect", [("SUM", Decimal("0.3")), ("COUNT", 2), ("ANY", True), ("ALL", False)]
)
def test_collection(op, expect):
    tree = dict(operator=op, field="a")
    if op in ("ANY", "ALL"):
        tree["condition"] = dict(operator="GREATER_THAN", field="$", value="0.1")
    assert evaluate(tree, {"a": ["0.1", "0.2"]}).value == expect
    assert evaluate(tree, {}).value is None
    if op == "SUM":
        assert evaluate(tree, {"a": ["1", None]}).value is None


def test_exists_and_states():
    assert [
        state(x)
        for x in [
            MISSING,
            None,
            " ",
            False,
            0,
            Absent(state="UNKNOWN"),
            Absent(state="NOT_APPLICABLE"),
        ]
    ] == ["MISSING", "NULL", "EMPTY", "VALUE", "VALUE", "UNKNOWN", "NOT_APPLICABLE"]
    for x in (False, 0):
        assert evaluate(dict(operator="EXISTS", field="x"), dict(x=x)).value
    assert evaluate(pred(), dict(x=1)).invalid == {"x"}


@pytest.mark.parametrize(
    "value",
    [True, "NaN", "Infinity", "-1", "1E2", 0.2, "01.9", "1.0000000000001", "1" * 27, "", " 1 "],
)
def test_bad_amount(value):
    with pytest.raises(ValueError):
        Money(amount=value)


@pytest.mark.parametrize("s", ['{"a":1,"a":2}', "{", '{"n":1.2}', '{"n":NaN}', "[+2]"])
def test_json(s):
    with pytest.raises(ValueError):
        strict_loads(s)


@pytest.mark.parametrize(
    "change",
    [
        {"direction": "BUY"},
        {"evaluation_date": "2026-02-29"},
        {"registered_at": "2025-01-01T00:00:00"},
        {"unknown": False},
        {"items": [{"item_id": "A", "hs_code": 1012100}]},
        {"items": [{"item_id": "A"}] * 2},
    ],
)
def test_input(demo, change):
    with pytest.raises(ValueError):
        Case.model_validate({**demo, **change})


@pytest.mark.parametrize(
    "node",
    [
        dict(operator="EVAL", field="x"),
        dict(operator="OR", conditions=[]),
        dict(operator="IN", field="x", value=[]),
        dict(operator="BETWEEN", field="x", value=[3, 1]),
        dict(operator="EXISTS", field="bad field"),
    ],
)
def test_invalid_tree(node):
    with pytest.raises(ValueError):
        inspect_expr(node)


def test_limits():
    t = pred()
    for _ in range(13):
        t = dict(operator="NOT", conditions=[t])
    with pytest.raises(InvalidRule):
        inspect_expr(t)
    with pytest.raises(InvalidRule):
        inspect_expr(pred(), {"other"})
    with pytest.raises(InvalidRule):
        topological({"A": ["B"], "B": ["A"]})
    with pytest.raises(InvalidRule):
        topological({"A": ["X"]})
    assert topological({"C": ["B"], "A": [], "B": ["A"]}) == ["A", "B", "C"]


def test_residual():
    from decimal import localcontext

    with localcontext() as ctx:
        ctx.prec = 165
        weights = {j: Decimal("1") for j in (4, 2, 3)}
        a = prorate(Decimal("1"), weights)
        assert (
            a == prorate(Decimal("1"), dict(reversed(list(weights.items()))))
            and sum(a.values()) == 1
        )
        assert a[4] > a[3]
        with pytest.raises(ValueError):
            prorate(Decimal(7), {"A": 0})
