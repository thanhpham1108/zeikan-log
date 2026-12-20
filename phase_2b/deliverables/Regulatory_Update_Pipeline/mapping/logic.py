"""Non-executable, typed four-state applicability trees."""

from regbase import *
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import fastjsonschema

YES = "APPLICABLE"
NO = "NOT_APPLICABLE"
MISSING = "INSUFFICIENT_INFORMATION"
REVIEW = "REQUIRES_EXPERT_REVIEW"
BOOL = ["AND", "OR", "NOT"]
COMPARE = [
    "EQUALS",
    "NOT_EQUALS",
    "IN",
    "NOT_IN",
    "GREATER_THAN",
    "LESS_THAN",
    "BETWEEN",
    "EXISTS",
    "PREFIX_MATCH",
    "AT_LEAST",
    "AT_MOST",
]
SCHEMA_VERSION = "1.0.0"
BASE_FIELDS = (
    "hs_code hs_nomenclature_version product_description commodity_category material_composition chemical_composition technical_specifications technical_thresholds intended_use product_condition new_or_used origin_country destination_country exporting_country trade_direction declaration_type customs_procedure importer_type exporter_type quantity quantity_unit value currency declaration_date applicable_exemptions producer exporter manufacturer model cas_number registration_date shipment_date business_stage"
).split()


def expression_schema(extra=()):
    fields = sorted(set(BASE_FIELDS) | set(extra))
    scalar = {"type": ["string", "boolean", "number"]}
    ref = {"$ref": "#/definitions/node"}

    def leaf(ops, vs=None):
        props = {"field": {"type": "string", "enum": fields}, "operator": {"enum": ops}}
        if vs:
            props["value"] = vs
        return {"type": "object", "required": list(props), "properties": props, "additionalProperties": False}

    variants = [
        leaf(["EXISTS"]),
        leaf(["EQUALS", "NOT_EQUALS"], scalar),
        leaf(["PREFIX_MATCH"], {"type": "string", "minLength": 1}),
        leaf(["GREATER_THAN", "LESS_THAN", "AT_LEAST", "AT_MOST"], {"type": ["string", "number"]}),
        leaf(["IN", "NOT_IN"], {"type": "array", "minItems": 1, "items": scalar}),
        leaf(
            ["BETWEEN"],
            {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": ["string", "number"]}},
        ),
    ]
    for ops, minlen, maxlen in [(["AND", "OR"], 1, 128), (["NOT"], 1, 1)]:
        variants.append(
            {
                "type": "object",
                "required": ["operator", "conditions"],
                "properties": {
                    "operator": {"enum": ops},
                    "conditions": {"type": "array", "minItems": minlen, "maxItems": maxlen, "items": ref},
                },
                "additionalProperties": False,
            }
        )
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": "urn:zeikan:regulatory:condition:1.0.0",
        "title": "Điều kiện áp dụng theo dữ kiện",
        "definitions": {"node": {"oneOf": variants}},
        **ref,
    }


@lru_cache(maxsize=1)
def compiled():
    return fastjsonschema.compile(read(CFG / "condition.schema.json") or expression_schema(), use_default=False)


def leaves(tree, depth=0):
    if depth > 12 or not isinstance(tree, dict):
        raise ValueError("Invalid condition depth or node")
    if "conditions" in tree:
        if not isinstance(tree["conditions"], list) or len(tree["conditions"]) > 128:
            raise ValueError("Invalid child count")
        for c in tree["conditions"]:
            yield from leaves(c, depth + 1)
    else:
        yield tree


def check(tree):
    nodes = list(leaves(tree))
    if len(nodes) > 2048:
        raise ValueError("Expression too large")
    compiled()(tree)
    for node in nodes:
        if node["operator"] == "BETWEEN" and ordered(node["value"][0]) > ordered(node["value"][1]):
            raise ValueError("Reversed interval")
    return tree


def ordered(x):
    if isinstance(x, bool):
        raise ValueError("Boolean is not a measurement")
    if isinstance(x, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", x):
        return date.fromisoformat(x)
    r = Decimal(str(x))
    if not r.is_finite():
        raise ValueError("Non-finite")
    return r


def equal(x, y):
    if isinstance(y, bool) or isinstance(x, bool):
        return x is y if type(x) == type(y) else None
    if isinstance(y, (float, int, Decimal)):
        return ordered(x) == ordered(y)
    if not isinstance(x, str):
        return None
    return norm(x) == norm(y)


def compare(x, op, y):
    if op == "EXISTS":
        return True
    if op in ("EQUALS", "NOT_EQUALS"):
        b = equal(x, y)
        return None if b is None else b if op == "EQUALS" else not b
    if op in ("IN", "NOT_IN"):
        cmp = [equal(x, item) for item in y]
        if not any(cmp) and None in cmp:
            return None
        return any(cmp) if op == "IN" else not any(cmp)
    if op == "PREFIX_MATCH":
        return x.startswith(y) if isinstance(x, str) else None
    a = ordered(x)
    if op == "BETWEEN":
        return ordered(y[0]) <= a <= ordered(y[1])
    b = ordered(y)
    return {"GREATER_THAN": a > b, "LESS_THAN": a < b, "AT_LEAST": a >= b, "AT_MOST": a <= b}[op]


def evaluate(tree, facts, *, checked=False):
    if not checked:
        check(tree)

    def run(n):
        op = n["operator"]
        if op in BOOL:
            parts = [run(c) for c in n["conditions"]]
            if op == "NOT":
                a, b, c = parts[0]
                return {YES: NO, NO: YES}.get(a, a), b, c
            absorber = NO if op == "AND" else YES
            if any(p[0] == absorber for p in parts):
                return absorber, set(), set()
            miss = set.union(*(p[1] for p in parts))
            bad = set.union(*(p[2] for p in parts))
            return (REVIEW if bad else MISSING if miss else YES if op == "AND" else NO), miss, bad
        f = n["field"]
        x = facts.get(f)
        if x is None or (isinstance(x, str) and not x.strip()) or x == []:
            return MISSING, {f}, set()
        if f == "hs_code" and (not isinstance(x, str) or not re.fullmatch("[0-9]{8}", x)):
            return REVIEW, set(), {f}
        if f in ("origin_country", "destination_country", "exporting_country") and not re.fullmatch(
            "[A-Z]{2}", str(x)
        ):
            return REVIEW, set(), {f}
        if f == "trade_direction" and x not in ("IMPORT", "EXPORT"):
            return REVIEW, set(), {f}
        try:
            if f in (
                "chemical_mass_kg",
                "parts_count_pieces",
                "mass_percent",
                "quantity",
                "viscosity_ml_per_g",
                "density_g_per_cm3",
                "lead_content_ppm",
                "wifi_24_eirp_mw",
                "wifi_5_eirp_mw",
            ):
                v = ordered(x)
                if (
                    not isinstance(v, Decimal)
                    or v < 0
                    or (f == "mass_percent" and v > 100)
                    or (f == "parts_count_pieces" and v != v.to_integral_value())
                ):
                    raise ValueError("Measurement outside valid range")
            r = compare(x, op, n.get("value"))
        except (ValueError, InvalidOperation, TypeError, KeyError):
            r = None
        if r is None:
            return REVIEW, set(), {f}
        return (YES if r else NO), set(), set()

    s, m, r = run(tree)
    return dict(status=s, missing_fields=sorted(m), review_fields=sorted(r))


def cond(f, v=True, op="EQUALS"):
    return {"field": f, "operator": op, **({} if op == "EXISTS" else {"value": v})}


def group(op, *args):
    return {"operator": op, "conditions": list(args)}


def AND(*args):
    return group("AND", *args)


def OR(*args):
    return group("OR", *args)


def NOT(a):
    return group("NOT", a)


def IN(f, *values):
    return cond(f, list(values), "IN")


def trigger_and_exceptions(tree, exceptions, facts, *, checked=False):
    result = evaluate(AND(tree, *[NOT(t) for t in exceptions]), facts, checked=checked)
    result["exception_matches"] = [
        i for i, v in enumerate(exceptions) if evaluate(v, facts, checked=checked)["status"] == YES
    ]
    return result
