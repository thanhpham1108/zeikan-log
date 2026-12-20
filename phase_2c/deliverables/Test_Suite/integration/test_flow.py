import shutil
from copy import deepcopy

import pytest
from conftest import ENGINE, ROOT
from decision_engine.api import call_tool
from decision_engine.codec import IntegrityError, read
from decision_engine.engine import Archive, Engine, Snapshot
from decision_engine.updates import Update, from_phase2b


def doc(d, k="VN-R-EX-INVOICE", i="A"):
    return next(x for x in d.required_documents if x.rule_id == k and x.item_id == i)


def find(d, k):
    return next(x for x in d.validation_results if x.rule_id == k)


def test_actual(snap):
    assert len(snap.hs) == 11414 and len(snap.attrs) == 231 and len(snap.regulations) == 231
    assert sum(map(len, snap.mapping.values())) == 62382
    assert len(snap.hs_pages) == 28 and len(snap.tables) == 12
    assert len({r.rule_id for r in snap.regulations}) == 227
    assert not any(m.status == "VERIFIED" for ms in snap.mapping.values() for m in ms)
    for code in snap.hs_pages:
        row = snap.hs_view(snap.hs[code])
        assert len(row["pages"]) >= 2 and row["source"].startswith("http")


def test_phase1(eng, demo):
    rows = []
    for k, a in eng.snapshot.attrs.items():
        if a["kind"] == "Kỹ thuật":
            continue
        v = {
            "date": "2026-12-01",
            "numeric": "12.1",
            "integer": 1,
            "text": "0007",
            "timestamp": "2026-12-01 22:30",
        }[a["type"]]
        if k == "ATTR-0002":
            v = "IMP"
        rows.append(dict(table=a["table"], row_id=k, attributes={k: v}))
    assert len(rows) == 183
    demo["attributes"] = rows
    d = eng.evaluate(demo)
    assert {f.attribute_id for f in d.fact_trace if f.path.startswith("attributes[")} == {
        r["row_id"] for r in rows
    }
    assert not [
        x
        for x in d.validation_results
        if x.rule_id in {"DATA-TIME", "DATA-DATE", "DATA-DECIMAL", "DATA-TEXT", "DATA-INTEGER"}
        and x.validation != "PASS"
    ]
    rows.append(dict(table="declarations", row_id="bad", attributes={"ATTR-0001": 1}))
    with pytest.raises(ValueError):
        eng.evaluate(demo)


@pytest.mark.parametrize(
    "hs,ver,when,state",
    [
        ("0101.21.00", "VN-TT31-2022", "2022-12-30", "MATCH"),
        ("01012100", "VN-TT31-2022", "2022-12-29", "OUT_OF_PERIOD"),
        ("01012100", "NEW", "2026-12-01", "UNSUPPORTED_VERSION"),
        ("0101", "VN-TT31-2022", "2026-12-01", "INVALID_FORMAT"),
        ("00000000", "VN-TT31-2022", "2026-12-01", "NOT_IN_SNAPSHOT"),
    ],
)
def test_hs_versions(demo, eng, hs, ver, when, state):
    demo["items"][0].update(hs_code=hs)
    demo.update(hs_version=ver, legal_effective_date=when)
    d = eng.evaluate(demo)
    assert find(d, "VAL-HS").conditions["status"] == state
    if state != "MATCH":
        assert d.audit["regulatory_evaluations"] == 0


def test_historical(eng, demo):
    demo.update(legal_effective_date="2024-04-15")
    assert "VN-R-IM-INVOICE" not in [x.rule_id for x in eng.evaluate(demo).validation_results]
    demo.update(legal_effective_date="2026-12-15", knowledge_at="2025-01-01T00:00:00Z")
    d = eng.evaluate(demo)
    assert not d.required_documents and any(i.code == "TEMPORAL_GAP" for i in d.review_queue)
    demo.update(knowledge_at=None, evaluation_date="2027-01-01")
    assert all(x.obligation != "REQUIRED" for x in eng.evaluate(demo).required_documents)


def test_traces(eng, demo):
    demo["domains"] = None
    demo.update(
        direction="IMP",
        representative_code="9999",
        provenance={
            "items[A].hs_code": dict(
                source="Test",
                original_value="0101.21.00",
                attribute_id="ATTR-0164",
                fact_id="ORIGINAL",
                timestamp="2026-12-01T06:00:00+07:00",
            )
        },
    )
    d = eng.evaluate(demo)
    f = next(f for f in d.fact_trace if f.fact_id == "ORIGINAL")
    assert f.original_value == "0101.21.00" and f.normalized_value == "01012100"
    assert d.evaluated_items[0]["hs_code"] == "01012100"
    assert any(x.scope_ids for x in d.validation_results)
    refs = {r.reference_id for r in d.legal_references}
    assert all(set(r.evidence_ids) <= refs for r in d.validation_results + d.required_documents)
    assert all(set(r.fact_ids) <= {x.fact_id for x in d.fact_trace} for r in d.validation_results)
    assert all(
        r.action != "BLOCK" and r.validation != "PASS"
        for r in d.validation_results
        if r.verification_status != "VERIFIED"
    )
    sid = next(x.scope_ids[0] for x in d.validation_results if x.scope_ids)
    demo["items"][0].update(scope_matches={sid: False})
    d = eng.evaluate(demo)
    assert all(
        r.conditions["scope"][sid] != "MATCHED" for r in d.validation_results if sid in r.scope_ids
    )


def test_documents(eng, ship):
    d = eng.evaluate(ship)
    req = doc(d).requirement_id
    assert doc(d).status == "SATISFIED" and doc(d, i="B").status == "SATISFIED"
    assert any(x["covered_by"] == {"D1": ["A", "B"]} for x in d.shipment_checklist)
    ship["documents"][0]["links"][0]["item_ids"] = ["B"]
    d = eng.evaluate(ship)
    assert (
        doc(d).status == "MISSING"
        and req + "@A" in d.missing_documents
        and doc(d, i="B").status == "SATISFIED"
    )
    ship["documents"][0]["links"][0]["item_ids"] = ["A", "B"]
    ship["documents"][0]["expires_on"] = "2026-12-14"
    assert doc(eng.evaluate(ship)).status == "SATISFIED"
    ship["documents"][0]["expires_on"] = "2026-12-13"
    assert doc(eng.evaluate(ship)).status == "EXPIRED"
    ship["documents"][0].pop("expires_on")
    assert doc(eng.evaluate(ship)).status == "PROVIDED_UNVERIFIED"
    ship["documents"] = [{"document_id": "file", "title": "commercial_invoice.pdf"}]
    assert doc(eng.evaluate(ship)).status == "MISSING"
    ship.pop("confirmations")
    assert doc(eng.evaluate(ship)).status == "CONDITIONALLY_REQUIRED"


def test_alt_doc(eng, ship):
    d = ship["documents"][0]
    d["type_code"] = "other"
    assert doc(eng.evaluate(ship)).status == "REQUIRES_REVIEW"
    ship["confirmations"].append(
        {
            **ship["confirmations"][0],
            "kind": "ALTERNATIVE_DOCUMENT",
            "document_id": "D1",
            "confirmation_id": "ALT",
        }
    )
    assert doc(eng.evaluate(ship)).status == "SATISFIED"


def test_replacements(eng, ship):
    d = ship["documents"][0]
    child = {**deepcopy(d), "document_id": "D2", "replacement_of": "D1"}
    ship["documents"].append(child)
    assert doc(eng.evaluate(ship)).document_ids == ["D2"]
    child["verification"] = "UNVERIFIED"
    assert doc(eng.evaluate(ship)).status == "PROVIDED_UNVERIFIED"
    d.update(replacement_of="D2")
    assert any(c.code == "CONFLICT-DOCUMENT" for c in eng.evaluate(ship).conflicts)


def test_exception(eng, demo):
    demo.update(
        facts=dict(standard_customs_dossier=True, buyer_must_pay=True, invoice_absent=False)
    )
    code = "VN-R-IM-INVOICE"
    assert doc(eng.evaluate(demo), code).status == "INSUFFICIENT_INFORMATION"
    demo["facts"]["inward_processing_foreign_principal"] = False
    assert doc(eng.evaluate(demo), code).status == "CONDITIONALLY_REQUIRED"
    demo["facts"]["inward_processing_foreign_principal"] = True
    d = eng.evaluate(demo)
    assert doc(d, code).status == "NOT_APPLICABLE" and any(
        x["rule_id"] == code and x["status"] == "CANDIDATE_ONLY" for x in d.applicable_exemptions
    )


def test_incremental_history(tmp_path, snap, demo, ship):
    store = Archive(tmp_path / "case.db")
    e = Engine(snap, archive=store)
    a = e.evaluate(demo)
    b = e.evaluate(ship)
    assert e.evaluate(demo) == a and e.hits == 1
    c = call_tool(
        "supplement_case",
        dict(decision_id=a.decision_id, facts=dict(standard_customs_dossier=True)),
        engine=e,
    )
    assert (
        c.decision_id != a.decision_id
        and doc(c, "VN-R-IM-ENTRY").status == "CONDITIONALLY_REQUIRED"
    )
    assert e.historical(a.decision_id) == a
    event = Update(
        event_id="TEST", state="DEACTIVATED", rule_ids=["VN-R-EX-INVOICE"], reason_vi="Thử hủy"
    )
    assert e.update(event) == [b.decision_id]
    assert e.evaluate(demo) == a and e.hits == 2
    fresh = e.reevaluate(b.decision_id)
    assert (
        fresh.decision_id != b.decision_id
        and find(fresh, "VN-R-EX-INVOICE").verification_status == "SUPERSEDED"
    )
    assert e.replay(b.decision_id) == b and e.replay(fresh.decision_id) == fresh
    e.rollback()
    assert e.evaluate(ship) == b
    store.record_review(a.decision_id, 0, "TEST", "Biên bản mẫu")
    assert len(store.reviews(a.decision_id)) == 1 and e.historical(a.decision_id) == a


def test_partial(eng, ship, snap):
    x = {"change_event_id": "X", "change_flags": ["PARTIAL_REPEAL", "REPEAL"]}
    version = snap.registry.get("VN-R-EX-INVOICE").source_version_id
    signals = from_phase2b(
        x, [{"change_event_id": "X", "entity_type": "RULE_VERSION", "entity_id": version}], snap
    )
    assert signals[0].state == "PARTIAL_REPEAL"
    e = Engine(snap)
    e.update(*signals)
    d = e.evaluate(ship)
    assert doc(d).status == "REQUIRES_REVIEW" and d.audit["events"]
    assert from_phase2b(x, [], snap)[0].full_release
    assert not from_phase2b({"change_event_id": "X", "change_type": "FORMATTING_ONLY"}, [], snap)


def test_fixture(demo):
    e = Engine(Snapshot(fixture=ROOT / "fixtures/repository.json"))
    d = e.evaluate(read(ROOT / "fixtures/case.json"))
    assert d.mode == "FIXTURE" and doc(d, "SIM-ENTRY").obligation == "CONDITIONALLY_REQUIRED"
    with pytest.raises(ValueError):
        e.evaluate({**demo, "mode": "RESEARCH"})


def test_integrity(tmp_path, snap):
    for directory in ["rules", "config", "schemas"]:
        shutil.copytree(ENGINE / directory, tmp_path / directory)
    (tmp_path / "config/codes.json").write_text("{}")
    with pytest.raises(IntegrityError):
        Snapshot(bundle_dir=tmp_path)


def test_absence(eng, demo):
    demo.update(domains=["OTHER"], items=[])
    assert "items" in eng.evaluate(demo).missing_attributes
    demo["items"] = [dict(item_id="A")]
    assert find(eng.evaluate(demo), "VAL-HS").action == "REQUEST_INFORMATION"
    demo.update(stage="PRE_SUBMISSION")
    d = eng.evaluate(demo)
    assert (
        find(d, "VAL-HS").action == "BLOCK"
        and d.audit["blocked"]
        and any(i.code == "UNSUPPORTED_DOMAIN" for i in d.review_queue)
    )


def test_conflicting(eng, demo):
    demo.update(
        attributes=[
            dict(
                row_id="1",
                table="declaration_items",
                attributes={"ATTR-0164": "04090000"},
                item_id="A",
            )
        ]
    )
    assert eng.evaluate(demo).overall_status == "CONFLICTING_EVIDENCE"
    demo["items"][0].update(origin_country="TH")
    demo["shipment"] = dict(exporting_country="US")
    demo["attributes"] = []
    assert not eng.evaluate(demo).conflicts


def test_fuel(snap, eng, demo):
    r = snap.registry.get("VN-R-FUEL-25")
    code = next(
        k
        for k, ms in snap.mapping.items()
        if any(m.source_version == r.source_version_id for m in ms)
    )
    demo.update(domains=[r.domain])
    demo["items"][0].update(hs_code=code)
    ids = []
    for day in ["2026-06-30", "2026-07-01", "2026-10-01"]:
        demo["legal_effective_date"] = day
        ids.append(find(eng.evaluate(demo), r.rule_id).rule_version)
    assert len(set(ids)) == 3
