"""Bounded three-valued expressions. No expression text or callable comes from a rule."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, DecimalException, localcontext
from typing import Any

from .models import Absent, as_number

BINARY = {
    "EQUALS",
    "NOT_EQUALS",
    "IN",
    "NOT_IN",
    "GREATER_THAN",
    "LESS_THAN",
    "GREATER_OR_EQUAL",
    "LESS_OR_EQUAL",
    "BETWEEN",
    "PREFIX_MATCH",
}
BOOL = {"AND", "OR", "NOT"}
AGGREGATES = {"SUM", "COUNT", "ANY", "ALL"}
OPS = BOOL | BINARY | AGGREGATES | {"EXISTS"}
MAX_DEPTH = 12
MAX_NODES = 2048
MAX_COLLECT = 10000


class InvalidRule(ValueError):
    pass


MISSING = object()


def missing(x):
    return (
        x is MISSING
        or x is None
        or isinstance(x, Absent)
        or (isinstance(x, dict) and x.get("state") in ("UNKNOWN", "NOT_APPLICABLE"))
        or (isinstance(x, str) and not x.strip())
    )


def normalize(value):
    return unicodedata.normalize("NFC", value).strip() if isinstance(value, str) else value


def ordered(x):
    if isinstance(x, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", x):
        return date.fromisoformat(x)
    if isinstance(x, Decimal):
        if not x.is_finite():
            raise ValueError("Không hữu hạn")
        return x
    return as_number(x)


def equal(a, b):
    if type(a) is bool or type(b) is bool:
        if type(a) is not type(b):
            raise ValueError("Không so sánh cờ với số")
        return a == b
    if isinstance(b, (int, Decimal)) or isinstance(a, (int, Decimal)):
        return ordered(a) == ordered(b)
    if isinstance(a, str) and isinstance(b, str):
        return normalize(a) == normalize(b)
    if type(a) is not type(b):
        raise ValueError("Khác kiểu")
    return a == b


def compare(op, a, b):
    if op == "EXISTS":
        return True
    if op in {"EQUALS", "NOT_EQUALS"}:
        return equal(a, b) == (op == "EQUALS")
    if op in {"IN", "NOT_IN"}:
        if not isinstance(b, list) or not b:
            raise ValueError("Thiếu tập so sánh")
        return any(equal(a, z) for z in b) == (op == "IN")
    if op == "PREFIX_MATCH":
        if not isinstance(a, str) or not isinstance(b, str):
            raise TypeError("Tiền tố phải là chuỗi")
        return a.startswith(b)
    x = ordered(a)
    if op == "BETWEEN":
        return ordered(b[0]) <= x <= ordered(b[1])
    y = ordered(b)
    return {
        "GREATER_THAN": x > y,
        "LESS_THAN": x < y,
        "GREATER_OR_EQUAL": x >= y,
        "LESS_OR_EQUAL": x <= y,
    }[op]


def inspect_expr(tree, allowed=None, *, boolean=True):
    """Reject unknown operands and bound the cost of each tree before dispatch."""
    found = set()
    size = 0

    def field_name(f, nested):
        if (
            not isinstance(f, str)
            or (f == "$" and not nested)
            or (f != "$" and not re.fullmatch(r"[a-z][a-z0-9_.]{0,119}", f))
        ):
            raise InvalidRule("Mã dữ kiện sai")
        if f != "$" and allowed is not None and f not in allowed:
            raise InvalidRule("Dữ kiện không tồn tại " + f)
        if f != "$":
            found.add(f)

    def visit(n, d, inside=False, needs_bool=True):
        nonlocal size
        size += 1
        if size > MAX_NODES or d > MAX_DEPTH or not isinstance(n, dict):
            raise InvalidRule("Cây điều kiện vượt giới hạn hoặc sai cấu trúc")
        op = n.get("operator")
        if not isinstance(op, str) or op not in OPS:
            raise InvalidRule("Toán tử không hỗ trợ")
        keys = set(n)
        if op in BOOL:
            parts = n.get("conditions")
            if (
                keys != {"operator", "conditions"}
                or not isinstance(parts, list)
                or not 1 <= len(parts) <= 128
                or (op == "NOT" and len(parts) != 1)
            ):
                raise InvalidRule("Sai số nhánh")
            for part in parts:
                visit(part, d + 1, inside)
        elif op in AGGREGATES:
            if inside:
                raise InvalidRule("Không lồng các vòng lặp tập hợp")
            predicate = op in ("ANY", "ALL")
            if needs_bool and not predicate:
                raise InvalidRule("Biểu thức số cần phép so sánh")
            if keys != ({"operator", "field", "condition"} if predicate else {"operator", "field"}):
                raise InvalidRule("Sai phép gộp")
            field_name(n["field"], False)
            if predicate:
                visit(n["condition"], d + 1, True)
        else:
            if ("field" in n) == ("left" in n):
                raise InvalidRule("Cần đúng một vế trái")
            if "left" in n:
                visit(n["left"], d + 1, inside, False)
            else:
                field_name(n["field"], inside)
            ops = {"operator", "field" if "field" in n else "left"}
            if op == "EXISTS":
                if ops != keys:
                    raise InvalidRule("EXISTS nhận một đối số")
            else:
                if keys == ops | {"other_field"}:
                    if op in ("IN", "NOT_IN", "BETWEEN"):
                        raise InvalidRule("Cần danh sách tường minh")
                    field_name(n["other_field"], inside)
                elif keys == ops | {"value"}:
                    b = n["value"]
                    seq = op in ("IN", "NOT_IN", "BETWEEN")
                    if seq != isinstance(b, list) or (seq and not 1 <= len(b) <= 512):
                        raise InvalidRule("Sai kiểu vế phải")
                    values = b if seq else [b]
                    if any(
                        type(v) not in (str, int, bool) or missing(v) or len(str(v)) > 512
                        for v in values
                    ):
                        raise InvalidRule("Giá trị so sánh sai")
                    if op == "PREFIX_MATCH" and not isinstance(b, str):
                        raise InvalidRule("Tiền tố không phải chuỗi")
                    try:
                        if op == "BETWEEN" and (len(b) != 2 or ordered(b[0]) > ordered(b[1])):
                            raise InvalidRule("Khoảng so sánh sai")
                        if op.startswith(("GREATER", "LESS")):
                            ordered(b)
                    except (TypeError, ValueError, DecimalException) as exc:
                        raise InvalidRule("Cận so sánh sai") from exc
                else:
                    raise InvalidRule("Thừa hoặc thiếu toán hạng")

    visit(tree, 0, False, boolean)
    return found


@dataclass(slots=True)
class Probe:
    value: Any
    missing: set[str] = field(default_factory=set)
    invalid: set[str] = field(default_factory=set)
    used: set[str] = field(default_factory=set)
    count: int = 1

    @property
    def truth(self):
        return "UNKNOWN" if self.value is None else "TRUE" if self.value else "FALSE"


def combine(op, parts):
    known = False if op in ("AND", "ALL") else True
    decisive = any(p.value is known for p in parts)
    val = known if decisive else None if any(p.value is None for p in parts) else not known
    return Probe(
        val,
        set() if decisive else set().union(*(p.missing for p in parts)),
        set() if decisive else set().union(*(p.invalid for p in parts)),
        set().union(*(p.used for p in parts)),
        1 + sum(p.count for p in parts),
    )


def evaluate(tree: dict, facts: dict, *, checked=False) -> Probe:
    if not checked:
        inspect_expr(tree, boolean=False)

    def visit(n, current=MISSING):
        op = n["operator"]
        if op == "NOT":
            p = visit(n["conditions"][0], current)
            return Probe(
                None if p.value is None else not p.value, p.missing, p.invalid, p.used, p.count + 1
            )
        if op in ("AND", "OR"):
            return combine(op, [visit(k, current) for k in n["conditions"]])
        f = n.get("field")
        if "left" in n:
            p = visit(n["left"], current)
            if p.value is None:
                return p
            a = p.value
            used = p.used.copy()
            count = p.count + 1
        else:
            a = current if f == "$" else facts.get(f, MISSING)
            used = {f}
            count = 1
        if missing(a):
            absent = {f}
            if "other_field" in n and missing(facts.get(n["other_field"])):
                absent.add(n["other_field"])
            return Probe(None, absent, used=used | absent, count=count)
        try:
            if op in AGGREGATES:
                if not isinstance(a, (tuple, list)) or len(a) > MAX_COLLECT:
                    raise ValueError("Cần tập hợp hữu hạn")
                if op == "COUNT":
                    return Probe(len(a), used=used)
                if op == "SUM":
                    if any(missing(x) for x in a):
                        return Probe(None, {f}, used=used)
                    with localcontext() as context:
                        context.prec = 64
                        return Probe(sum((as_number(v) for v in a), Decimal(0)), used=used)
                p = combine(op, [visit(n["condition"], v) for v in a])
                for s in (p.missing, p.invalid, p.used):
                    if "$" in s:
                        s.remove("$")
                        s.add(f)
                p.used.add(f)
                return p
            b = n.get("value")
            if "other_field" in n:
                k = n["other_field"]
                used.add(k)
                b = current if k == "$" else facts.get(k, MISSING)
                if missing(b):
                    return Probe(None, {k}, used=used, count=count)
            return Probe(compare(op, a, b), used=used, count=count)
        except (ValueError, IndexError, TypeError, DecimalException, OverflowError):
            return Probe(None, invalid=used.copy(), used=used, count=count)

    return visit(tree)


def topological(dependencies):
    """Stable Kahn ordering. Reject absent targets, self-dependencies and cycles."""
    import heapq
    from collections import defaultdict

    nodes = set(dependencies)
    out = defaultdict(set)
    incoming = {}
    for node, edges in dependencies.items():
        if len(edges) != len(set(edges)) or not set(edges) <= nodes:
            raise InvalidRule("Phụ thuộc không tồn tại hoặc lặp")
        incoming[node] = len(edges)
        for target in edges:
            out[target].add(node)
    queue = [k for k, v in incoming.items() if not v]
    heapq.heapify(queue)
    order = []
    while queue:
        v = heapq.heappop(queue)
        order.append(v)
        for nxt in out[v]:
            incoming[nxt] -= 1
            if not incoming[nxt]:
                heapq.heappush(queue, nxt)
    if len(order) != len(nodes):
        raise InvalidRule("Phụ thuộc vòng")
    return order
