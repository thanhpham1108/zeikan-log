import pytest
from regbase import policy
from scheduling.calendar_job import plan, step
from regulatory_pipeline import parser, execute


def test_disabled_calendar_never_runs(ledger):
    p = step(ledger, execute=True, runner=None)
    assert p["executed"] is False and not p["plan"]["enabled"]
    assert p["plan"]["mode"] == "refresh" and p["plan"]["coverage"]


def test_calendar_recovers_and_respects_intervals(ledger):
    cfg = dict(policy(), schedule_enabled=True)
    replies = iter([1, 0, 0, 0, 0])

    def fake(l, mode, root, **k):
        return dict(sync=dict(run_id="fixture", failures=next(replies)), audit=dict(ok=True))

    def run(at):
        return step(ledger, cfg=cfg, runner=fake, execute=True, at=at)

    assert not run("2026-01-01")["ok"] and not ledger.get("calendar")
    assert run("2026-01-01")["ok"]
    assert not run("2026-01-01")["executed"]
    assert run("2026-01-02")["plan"]["mode"] == "incremental"
    assert run("2026-01-08")["plan"]["mode"] == "refresh"
    assert run("2026-01-31")["plan"]["coverage"]
    assert ledger.active() is None


@pytest.mark.parametrize(
    "bad", [{"llm_tokens": 1}, {"notification": "email"}, {"batch_size": 0}, {"timezone": "UTC"}]
)
def test_unsupported_calendar_config(bad):
    with pytest.raises(ValueError):
        plan({**policy(), **bad}, {}, "2026-01-01")


def test_cli_arguments(ledger):
    p = parser()
    with pytest.raises(ValueError):
        execute(p.parse_args(["sync", "--incremental", "--all"]), ledger)
    with pytest.raises(ValueError):
        execute(p.parse_args(["once", "--include-discovered", "-1"]), ledger)
    for name in ["sync", "once", "check-updates"]:
        assert p.parse_args([name, "--ocr-public", "--offline"]).ocr_public
    assert p.parse_args(["sync", "--all"]).all
    assert p.parse_args(["sync", "--refresh"]).mode == "refresh"
    assert p.parse_args(["sync", "--fill"]).mode == "fill"
