"""One invocation per cron tick. No installer, loop, remote write or approval."""

from regbase import WORK, OUT, now, policy, today, TZ, read, write, jsonstr, log
from scheduling.monitor import once
from change_detection.ledger import Ledger
from collectors.synchronize import exclusive
from datetime import date
from pathlib import Path
import argparse


def due(previous, at, days):
    return not previous or (date.fromisoformat(at) - date.fromisoformat(previous)).days >= days


def plan(cfg, history, at):
    if cfg["timezone"] != str(TZ):
        raise ValueError("Unsupported time zone")
    if cfg["notification"] not in ("off", "local_log_only"):
        raise ValueError("No external notification configured.")
    if cfg["llm_calls"] != 0 or cfg["llm_tokens"] != 0:
        raise ValueError("No LLM adapter")
    for k in (
        "stale_hours",
        "batch_size",
        "request_budget",
        "max_concurrency",
        "attempts",
        "source_check_hours",
        "refresh_hours",
        "reconcile_days",
        "coverage_days",
    ):
        if type(cfg[k]) != int or cfg[k] < 1:
            raise ValueError(k)
    checks = set(cfg["calendar_checks"])
    if not checks <= {"DAILY", "WEEKLY", "MONTHLY"}:
        raise ValueError("Unknown interval")
    full = "WEEKLY" in checks and due(history.get("reconciled"), at, cfg["reconcile_days"])
    audit = "MONTHLY" in checks and due(history.get("audited"), at, cfg["coverage_days"])
    daily = "DAILY" in checks and due(history.get("synced"), at, 1)
    return dict(
        enabled=cfg["schedule_enabled"] is True,
        due=bool(daily or full or audit),
        date=at,
        mode="refresh" if full else "incremental",
        coverage=audit,
        max_discovered=cfg["default_discovery_limit"],
    )


def step(ledger, root=OUT, *, cfg=None, execute=False, at=None, runner=once):
    cfg = cfg or policy()
    at = at or today()
    history = ledger.get("calendar", {})
    p = plan(cfg, history, at)
    if not execute or not p["enabled"] or not p["due"]:
        return dict(plan=p, executed=False)
    out = runner(
        ledger, p["mode"], root, coverage=p["coverage"], include_discovered=p["max_discovered"], settings=cfg
    )
    report = out["sync"]
    ok = not report["failures"] and not report.get("analysis", {}).get("pending")
    if ok:
        history["synced"] = at
        if p["mode"] == "refresh":
            history["reconciled"] = at
        if p["coverage"] and out["audit"]["ok"]:
            history["audited"] = at
        ledger.save("calendar", history)
    log(ledger.work / "logs/calendar.jsonl", dict(at=now(), plan=p, ok=ok, run=report["run_id"]))
    return dict(plan=p, executed=True, ok=ok, output=out)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--run", action="store_true", help="Thực hiện một lượt nếu đã bật cấu hình.")
    args = cli.parse_args()
    with exclusive(WORK), Ledger(WORK) as ledger:
        data = step(ledger, execute=args.run)
    print(jsonstr(data))
    return 0 if data.get("ok", True) else 2


if __name__ == "__main__":
    raise SystemExit(main())
