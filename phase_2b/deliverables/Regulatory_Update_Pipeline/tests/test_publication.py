"""Disposable artificial releases only. No review record is written to a user's ledger."""

import json, pytest
import pyarrow as pa
import pyarrow.parquet as pq
from datetime import date, timedelta
from change_detection.ledger import Ledger, transaction
from dataset_io import checksum_tree
from normalization.release import restore_interrupted
from regbase import now, today, write, read
from regulatory_pipeline import parser, execute


def fixture(base, version="test-v1", snapshot="a"):
    path = base / version
    data = path / "parquet"
    data.mkdir(parents=True)
    pq.write_table(
        pa.Table.from_pylist(
            [
                dict(
                    rule_code=s,
                    rule_version_id=version + s,
                    effective_from="2025-01-01",
                    requirement_type=typ,
                    temporal_status="IN_WINDOW_RECHECK",
                )
                for s, typ in [("alpha", "DOCUMENT"), ("beta", "DOCUMENT"), ("gamma", "INVESTIGATION")]
            ]
        ),
        data / "regulatory_rules.parquet",
    )
    write(path / "metadata/source_lock.json", {"ref": {"snapshot": snapshot}})
    write(
        path / "manifest.json",
        {"dataset_version": version, "counts": {"regulatory_rules": 3}, "files": checksum_tree(path)},
    )
    return path


def execute_local(l, *args):
    return execute(parser().parse_args(args), l)


def accept(l, ref, scope="alpha", when=None):
    args = [
        "review",
        ref,
        "--reviewer",
        "FIXTURE",
        "--evidence",
        "SYNTHETIC TEST ONLY",
        "--confirm",
        "--rule",
        scope,
        "--accept",
    ]
    if when:
        args += ["--available-on", when]
    return execute_local(l, *args)["state"]


def test_review_controls(ledger):
    folder = fixture(ledger.work)
    ref = ledger.stage(folder, checked=True)
    assert ledger.stage(folder, checked=True) == ref
    assert not ledger.active() and ledger.verified_lookup("01012100", "IMPORT")["status"] == "NO_ACTIVE_RELEASE"
    with pytest.raises(ValueError):
        ledger.publish(ref)
    with pytest.raises(ValueError):
        ledger.review(ref, "worker", "", [], accept=True, confirm=True)
    with pytest.raises(ValueError):
        ledger.review(ref, "fixture", "test", [], accept=True, confirm=True)
    with pytest.raises(ValueError):
        ledger.review(ref, "fixture", "test", ["alpha"], accept=True)
    with pytest.raises(ValueError):
        accept(ledger, ref, "gamma")
    with pytest.raises(ValueError):
        accept(ledger, ref, "unknown")
    assert accept(ledger, ref) == "VERIFIED"
    with pytest.raises(ValueError):
        accept(ledger, ref)
    assert not ledger.active()
    assert execute_local(ledger, "publish", ref)["state"] == "ACTIVE"
    assert json.loads(ledger.active()["approved_rules"]) == ["alpha"]
    assert len(ledger.db.execute("SELECT * FROM pointer").fetchall()) == 1


def test_rejected_and_modified(ledger):
    ref = ledger.stage(fixture(ledger.work), checked=True)
    assert ledger.review(ref, "fixture", "test", [], accept=False, confirm=True) == "REJECTED"
    with pytest.raises(ValueError):
        ledger.publish(ref)
    f = ledger.work / "state/releases" / ref / "metadata/source_lock.json"
    f.write_text("altered")
    with pytest.raises(ValueError):
        ledger.release(ref)
    assert not ledger.active()


@pytest.mark.recovery
def test_transaction_and_rollback(ledger):
    a = ledger.stage(fixture(ledger.work, "v1"), checked=True)
    b = ledger.stage(fixture(ledger.work, "v2", "b"), checked=True)
    accept(ledger, a)
    ledger.publish(a)
    ledger.register_cache("answer", "hash", [("RULE", "abc")])
    accept(ledger, b)
    result = execute_local(ledger, "compare", a, b)
    assert "metadata/source_lock.json" in result["changed_files"]
    ledger.db.execute(
        """CREATE TRIGGER simulated_crash BEFORE UPDATE ON pointer BEGIN SELECT RAISE(ABORT,'test'); END"""
    )
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        ledger.publish(b)
    assert (
        ledger.active()["digest"] == a
        and ledger.release(a)["status"] == "ACTIVE"
        and ledger.release(b)["status"] == "VERIFIED"
    )
    ledger.db.execute("DROP TRIGGER simulated_crash")
    ledger.publish(b)
    assert not ledger.cache_valid("answer") and ledger.active()["digest"] == b
    assert execute_local(ledger, "rollback", a)["state"] == "ACTIVE"
    assert ledger.release(b)["status"] == "SUPERSEDED" and ledger.active()["digest"] == a
    assert ledger.one("SELECT COUNT(*) n FROM audit WHERE action='ROLLBACK'")["n"] == 1


def test_future_publication(ledger, monkeypatch):
    import change_detection.ledger as mod

    due = (date.fromisoformat(today()) + timedelta(days=2)).isoformat()
    ref = ledger.stage(fixture(ledger.work), checked=True)
    accept(ledger, ref, when=due)
    assert ledger.publish(ref) == "SCHEDULED" and not ledger.active()
    assert execute_local(ledger, "activate-due")["activated"] == 0
    monkeypatch.setattr(mod, "today", lambda: due)
    assert execute_local(ledger, "activate-due")["activated"] == 1 and ledger.active()["digest"] == ref
    assert ledger.activate_due() == 0


def test_resolve_only_reviewed(ledger):
    ref = ledger.stage(fixture(ledger.work, "v1"), checked=True)
    e = dict(
        change_event_id="x",
        document_id="unit",
        detected_at=now(),
        review_priority="HIGH",
        change_flags=["AMENDMENT"],
        new_content_reference="a",
    )
    ledger.observe(e)
    with pytest.raises(ValueError):
        ledger.resolve("x", "fixture", "test", ref, confirm=True)
    ledger.assessed(e, [dict(entity_type="RULE_VERSION", entity_id="v1beta")])
    accept(ledger, ref)
    ledger.publish(ref)
    with pytest.raises(ValueError):
        ledger.resolve("x", "fixture", "test", ref, confirm=True)
    later = ledger.stage(fixture(ledger.work, "v2"), checked=True)
    accept(ledger, later, scope="beta")
    ledger.publish(later)
    execute_local(
        ledger, "resolve", later, "--event", "x", "--confirm", "--reviewer", "FIXTURE", "--evidence", "TEST"
    )
    assert ledger.one("SELECT status FROM updates WHERE id='x'")["status"] == "VERIFIED"
    assert not ledger.one("SELECT * FROM holds WHERE cleared_at IS NULL")
    ledger.rollback(ref)
    assert ledger.one("SELECT * FROM holds WHERE cleared_at IS NULL")


def test_recovery_rename(tmp_path):
    from regbase import digest

    target = tmp_path / "destination"
    old = fixture(tmp_path / "archives", "prior")
    journal = tmp_path / "checkpoints" / ("refresh-" + digest(str(target))[:20] + ".json")
    write(journal, dict(old=str(old), target=str(target), new="not-used"))
    restore_interrupted(tmp_path, target)
    assert read(target / "manifest.json")["dataset_version"] == "prior" and not journal.exists()


def test_verified_lookup_does_not_hide_a_conflict_when_filtered(ledger, monkeypatch):
    """A signed-off synthetic alpha never outranks a conflicting second branch."""
    import retrieval.query as query

    calls = []

    class FakeResearch:
        def __init__(self, *args):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get_regulations_by_hs_code(self, code, direction, **kw):
            calls.append(kw)
            result = dict(
                rule_code="alpha",
                domain_id="X",
                scope_id="S",
                evaluation="APPLICABLE",
                issues=[],
                review_fields=[],
                documents=[],
            )
            clash = dict(kind="OVERLAPPING_CONTROLS", notice_vi="thử nghiệm")
            return dict(results=[result], conflicts=[clash] if kw.get("facts", {}).get("clash") else [])

    ref = ledger.stage(fixture(ledger.work), checked=True)
    accept(ledger, ref)
    ledger.publish(ref)
    monkeypatch.setattr(query, "Research", FakeResearch)
    filtered = dict(rule_code="alpha", domain="X", include_general=False)
    result = ledger.verified_lookup("01012100", "IMPORT", facts=dict(clash=True), **filtered)
    assert not result["verified_requirements"] and result["status"] == "REQUIRES_EXPERT_REVIEW"
    assert result["conflicts"] and not set(filtered).intersection(calls[0])
    assert ledger.verified_lookup("01012100", "IMPORT", **filtered)["verified_requirements"]
    assert not ledger.verified_lookup("01012100", "IMPORT", rule_code="other")["verified_requirements"]
    assert not ledger.verified_lookup("01012100", "IMPORT", domain="OTHER")["verified_requirements"]
