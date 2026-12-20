"""Typed reusable operations. Each returns the complete, consistently scoped evidence envelope."""

from __future__ import annotations

from functools import lru_cache

from .engine import Engine, raw
from .models import Case, Decision


@lru_cache(maxsize=1)
def default_engine() -> Engine:
    return Engine(cache_size=0)


def evaluate_shipment(case: Case | dict, *, engine: Engine | None = None) -> Decision:
    return (engine or default_engine()).evaluate(case)


def validate_item(case: Case | dict, item_id: str, *, engine: Engine | None = None) -> Decision:
    data = case if isinstance(case, Case) else Case.model_validate(case)
    if item_id not in {it.item_id for it in data.items}:
        raise ValueError("Dòng hàng không tồn tại")
    return evaluate_shipment(data, engine=engine)


def estimate_taxes(case: Case | dict, *, engine: Engine | None = None) -> Decision:
    return evaluate_shipment(
        {**(raw(case) if isinstance(case, Case) else case), "calculate": True}, engine=engine
    )


def explain_decision(decision_id: str, *, engine: Engine) -> Decision:
    """Read the historical result verbatim. Use reevaluate for the current result."""
    return engine.historical(decision_id)


def supplement_case(
    decision_id: str,
    *,
    engine: Engine,
    facts: dict | None = None,
    item_facts: dict | None = None,
    scope_matches: dict | None = None,
) -> Decision:
    return engine.supplement(
        decision_id, facts=facts, item_facts=item_facts, scope_matches=scope_matches
    )


# Preserve all item dependencies, missing facts and review gates in each operation.
validate_declaration = evaluate_rules = get_applicable_regulations = get_required_documents = (
    get_missing_information
) = evaluate_exemptions = detect_conflicts = evaluate_shipment
calculate_customs_value = estimate_taxes
TOOLS = {
    k: globals()[k]
    for k in (
        "validate_declaration",
        "validate_item",
        "evaluate_rules",
        "get_applicable_regulations",
        "get_required_documents",
        "get_missing_information",
        "evaluate_exemptions",
        "calculate_customs_value",
        "estimate_taxes",
        "detect_conflicts",
        "explain_decision",
        "evaluate_shipment",
        "supplement_case",
    )
}


def call_tool(name: str, arguments: dict, *, engine: Engine) -> Decision:
    if name not in TOOLS or "engine" in arguments:
        raise ValueError("Tên công cụ hoặc tham số không hợp lệ")
    return TOOLS[name](**arguments, engine=engine)
