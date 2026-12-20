"""Local JSON commands. All diagnostics go to stderr, never echo the input on schema errors."""

import argparse
import os
import sys
from pathlib import Path

from pydantic import ValidationError

from .api import TOOLS
from .archive import Archive
from .codec import canonical, read
from .engine import Engine
from .repository import Snapshot
from .updates import Update


def main(argv=None):
    commands = {
        "validate": "validate_declaration",
        "checklist": "get_required_documents",
        "evaluate": "evaluate_shipment",
        "calculate": "estimate_taxes",
    }
    parser = argparse.ArgumentParser(prog="decision_engine")
    parser.add_argument("command", choices=[*commands, "explain", "reevaluate", "replay"])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--events", type=Path)
    parser.add_argument("--decision-id")
    parser.add_argument(
        "--archive", default=os.getenv("ZEIKAN_ARCHIVE", "~/.zeikan/phase2c/decisions.sqlite3")
    )
    parser.add_argument("--summary", action="store_true")
    a = parser.parse_args(argv)
    try:
        store = Archive(a.archive)
        if a.command == "explain":
            result = store.read(a.decision_id)[1]
            print("Bản lưu lịch sử. Dùng reevaluate để xét lại trên bản hiện tại.", file=sys.stderr)
        else:
            eng = Engine(Snapshot(fixture=a.fixture), archive=store, cache_size=0)
            if a.events:
                eng.update(*(Update.model_validate(x) for x in read(a.events)))
            if a.command in commands:
                if not a.input:
                    parser.error("Cần --input")
                result = TOOLS[commands[a.command]](read(a.input), engine=eng)
            else:
                if not a.decision_id:
                    parser.error("Cần --decision-id")
                result = getattr(eng, a.command)(a.decision_id)
        data = result.model_dump(mode="json")
        if a.summary:
            data = {
                k: data[k]
                for k in (
                    "decision_id",
                    "mode",
                    "overall_status",
                    "coverage_status",
                    "explanation_vi",
                    "human_review_required",
                    "authorization",
                )
            }
            data["results"] = [
                {
                    "formula": x.formula_id,
                    "item": x.item_id,
                    "status": x.status,
                    "amount": x.amount,
                    "currency": x.currency,
                }
                for x in result.calculation_results
            ]
        print(canonical(data))
        return 0
    except ValidationError as ex:
        print(
            canonical(
                {
                    "error": "INVALID_INPUT",
                    "fields": [{k: str(e[k]) for k in ("loc", "type")} for e in ex.errors()],
                }
            ),
            file=sys.stderr,
        )
    except (ValueError, KeyError, OSError, TypeError, ArithmeticError) as ex:
        print(canonical({"error": type(ex).__name__, "message": str(ex)}), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
