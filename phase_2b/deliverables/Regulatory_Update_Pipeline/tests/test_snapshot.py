"""Snapshot regression. Official citations, synthetic product facts, no legal approvals."""

import json, pytest
from mapping.logic import YES, NO, MISSING, REVIEW, NOM
from regbase import OUT, WORK, now
from retrieval.query import Research
from validation.integrity import integrity
from change_detection.compare import diff
from impact_analysis.trace import trace
from mapping.evidence import anchors, rules

pytestmark = pytest.mark.snapshot


def direct(repo, code, d="IMPORT", **kw):
    return repo.get_regulations_by_hs_code(code, d, include_general=False, with_evidence=False, **kw)["results"]


def ids(repo, code, d="IMPORT", **kw):
    return {x["rule_code"] for x in direct(repo, code, d, **kw)}


def test_every_table_and_provenance(manifest):
    result = integrity(OUT, raw=WORK / "raw" if (WORK / "raw").exists() else None)
    assert result["ok"] and result["rows"] == sum(manifest["counts"].values())
    assert manifest["counts"]["hs_reference"] == 11414
    assert manifest["technical_checks"]["SOURCE_ADDRESS_PASS"] == len(rules())
    assert manifest["technical_checks"]["IDENTITY_PASS"] == manifest["counts"]["legal_documents"]
    assert manifest["coverage"]["verified"] == 0 and manifest["legal_approvals"] == 0
    assert (
        manifest["coverage"]["total_cells"]
        == 2 * manifest["counts"]["hs_reference"] * manifest["counts"]["regulatory_domains"]
    )
    assert manifest["extraction"]["scan_gaps"] == 0


def test_exceptions_and_citations(db):
    for rule in rules():
        rows = db.all(
            "SELECT e.evidence_role,c.document_number,c.source_location,c.sha256,c.direct_url FROM rule_sources e JOIN regulatory_rules r USING(rule_version_id) JOIN citations c USING(provision_version_id) WHERE r.rule_code=?",
            rule.code,
        )
        assert sorted((x["evidence_role"], x["source_location"]) for x in rows) == sorted(
            (a, c) for a, _, c in anchors(rule)
        )
        assert all(len(x["sha256"]) == 64 and x["direct_url"].startswith("https://") for x in rows)


@pytest.mark.parametrize(
    "code,direction", [("85071092", "EXPORT"), ("85071095", "EXPORT"), ("85079092", "IMPORT")]
)
def test_component_vs_product(db, code, direction):
    x = ids(db, code, direction)
    assert not x.intersection({"moto_parts", "moto_parts_test", "battery_epr", "battery_plan"})
    if direction == "EXPORT":
        assert "transit_ban" in x
        for fact in [dict(customs_procedure="DIRECT_EXPORT"), dict(new_or_used="NEW")]:
            r = direct(db, code, "EXPORT", facts=fact, rule_code="transit_ban")
            assert r and r[0]["evaluation"] == NO
    else:
        assert {"mfn", "atiga"} <= x
        assert "battery_epr" in ids(db, "85071092")
        assert "equipment_general" in x
        assert "mfn" not in ids(db, code, "EXPORT")
    assert not db.get_regulations_by_hs_code(code, direction)["verified_requirements"]


def test_transitional_quarantine(db):
    code = "01012100"
    assert "land_register" in ids(db, code, at="2026-12-31") and "quarantine_2027_live" not in ids(
        db, code, at="2026-12-31"
    )
    assert "land_register" not in ids(db, code, at="2027-01-01")
    rr = direct(db, code, at="2027-01-01", rule_code="quarantine_2027_live")
    assert rr and "BEYOND_RESEARCH_CUTOFF" in rr[0]["issues"]
    assert not direct(db, code, at="2022-12-29")


@pytest.mark.parametrize(
    "day,expected",
    [
        ("2026-04-30", {"import_72"}),
        ("2026-05-01", {"fuel_25", "import_72"}),
        ("2026-06-30", {"fuel_25", "import_72"}),
        ("2026-07-01", set()),
    ],
)
def test_end_exclusive_on_real_documents(db, day, expected):
    assert ids(db, "27101920", at=day) & {"fuel_25", "import_72"} == expected


def test_exclusions_not_heading_wide(db):
    for code, rule in [
        ("87120010", "used_vehicle"),
        ("61151010", "used_consumer"),
        ("17011200", "quota_laos"),
        ("24013010", "quota_cambodia"),
        ("24011040", "quota_eaeu"),
    ]:
        assert rule not in ids(db, code)
    assert "quota_laos" in ids(db, "17011300") and "lao_rice_quota" not in ids(db, "10061010")
    assert not db.all(
        "SELECT * FROM rule_hs_mappings m JOIN hs_reference h USING(record_id) JOIN regulatory_rules r USING(rule_version_id) WHERE r.rule_code LIKE 'quota_%' AND (h.hs_code LIKE '040711%' OR h.hs_code LIKE '040719%')"
    )


def test_two_distinct_paint_requirements(db):
    assert {"paint_import", "building_medium_declaration"} <= ids(db, "32091090")
    assert "building_medium_declaration" not in ids(db, "32081090")
    assert "paint_import" not in ids(db, "32091090", "EXPORT")
    assert not direct(db, "32091090", at="2026-06-30", rule_code="paint_import")


def test_future_building_exception(db):
    assert not direct(db, "26209990", at="2028-06-30", rule_code="building_fill_transition")
    assert direct(db, "26209990", at="2028-07-01", rule_code="building_fill_transition")


def test_scope_id_and_unknowns(db):
    with pytest.raises(ValueError):
        direct(db, "39076100", facts={"matches_legal_description": True})
    with pytest.raises(ValueError):
        direct(db, "39076100", facts={"trade_direction": "EXPORT"})
    assert not direct(db, "99999999")
    assert db.get_required_documents("99999999", "IMPORT")["status"] == MISSING
    assert not db.get_regulations_by_hs_code("39076100", "IMPORT", rule_code="DOES_NOT_EXIST")["results"]
    assert db.get_missing_applicability_conditions("85079092", "IMPORT", rule_code="equipment_general")[
        "missing_fields"
    ]


def test_investigation_is_not_duty(db):
    rr = direct(db, "39076100", rule_code="ad26_inquiry")
    s = rr[0]["scope_id"]
    assert (
        rr[0]["citation"]["document_number"] == "3334/QĐ-BCT"
        and rr[0]["scope_citation"]["source_location"] == "1.p4.ocr21"
    )
    assert "viscosity_ml_per_g" in rr[0]["missing_fields"]
    assert not direct(db, "39076100", at="2026-12-10", rule_code="ad26_inquiry")
    for country, viscosity, density, expect in [
        ("CN", 78, "1.3", YES),
        ("CN", 78, "1.4", YES),
        ("CN", "77.999", "1.35", NO),
        ("CN", 79, "1.41", NO),
        ("US", 80, 1.3, NO),
        ("CN", None, 1.3, MISSING),
    ]:
        r = direct(
            db,
            "39076100",
            facts={
                "origin_country": country,
                "exporting_country": "CN",
                "pet_form_in_notice": True,
                "viscosity_ml_per_g": viscosity,
                "density_g_per_cm3": density,
            },
            scope_matches={s: True},
            rule_code="ad26_inquiry",
        )[0]
        assert r["evaluation"] == expect and r["status"] != YES and "INVESTIGATION_ONLY" in r["issues"]
        assert not r["documents"]


def test_origin_not_shipping_and_branches(db):
    code = "17011300"
    a = "lao_sugar_41"
    b = "lao_sugar_42"
    facts = dict(
        origin_country="LA",
        exporting_country="LA",
        preference_scheme="VN_LA",
        co_form_s_valid=True,
        direct_transport_satisfied=True,
        meets_lao_origin_rules=True,
    )
    matches = {r["scope_id"]: True for r in direct(db, code) if r["rule_code"] in [a, b]}
    for amount in ["IN", "OVER"]:
        values = {
            x["rule_code"]: x["evaluation"]
            for x in direct(db, code, scope_matches=matches, facts=dict(facts, quota_position=amount))
            if x["rule_code"] in [a, b]
        }
        assert values == ({a: YES, b: NO} if amount == "IN" else {a: NO, b: YES})
    v = direct(
        db,
        code,
        scope_matches=matches,
        facts=dict(facts, quota_position="IN", origin_country="CN"),
        rule_code=a,
    )[0]
    assert v["evaluation"] == NO
    assert not direct(db, code, rule_code=a, at="2030-02-25")


def test_multiple_document_roles(db):
    v = db.get_required_documents("17011300", "IMPORT", rule_code="sugar_bid")
    assert len(v["results"]) == 3 and all(
        r["requirement_role"] == "SPECIALIZED_PROCEDURE" for r in v["results"]
    )
    assert not db.get_required_documents(
        "17011300", "IMPORT", rule_code="sugar_bid", role="CUSTOMS_SUBMISSION"
    )["results"]
    w = db.get_required_documents("17011300", "IMPORT", rule_code="lao_proof")
    assert w["results"][0]["type_code"] == "co_form_s"
    assert w["results"][0]["citation"]["document_number"] == "206/2025/NĐ-CP"


def test_general_rule_conditions(db):
    facts = {
        "standard_customs_dossier": True,
        "buyer_must_pay": True,
        "inward_processing_foreign_principal": False,
    }
    yes = db.get_required_documents("01012100", "IMPORT", facts=facts, rule_code="im_invoice")["results"][0]
    assert (
        yes["evaluation"] == YES
        and yes["status"] == REVIEW
        and yes["citation"]["document_number"] == "121/2025/TT-BTC"
    )
    facts["inward_processing_foreign_principal"] = True
    assert not db.get_required_documents("01012100", "IMPORT", facts=facts, rule_code="im_invoice")["results"]


def test_chemical_missing_and_equal_threshold(db):
    facts = dict(special_control_chemical=True, chemical_group="2", is_mixture=True, article21_6_product=False)
    for measure, expect in [(None, MISSING), ("NaN", REVIEW), (5, YES), (4.9999, NO)]:
        x = db.get_regulations_by_hs_code(
            "28011000", "IMPORT", rule_code="chemical_permit", facts=dict(facts, mass_percent=measure)
        )["results"][0]
        assert x["evaluation"] == expect
    assert not db.search(cas="10037-74-3")["results"]
    assert db.search(cas="67-64-1")["results"]


def test_search_graph_validity(db):
    rows = db.search(number="41/2026/TT-BXD", article="8", clause="2")["results"]
    assert rows and all(z["article_number"] == "8" and z["clause_number"] == "2" for z in rows)
    assert db.search(appendix="III", number="41/2026/TT-BXD", q="sơn tường")["results"]
    assert db.search(q="han ngach", domain="TARIFF_POLICY", document_type="DECREE")["results"]
    assert db.check_regulation_validity("10/2024/TT-BXD")["versions"][0]["temporal_result"] == "OUTSIDE_WINDOW"
    assert (
        db.check_regulation_validity("89/2026/TT-BXD")["versions"][0]["temporal_result"] == "NOT_YET_EFFECTIVE"
    )
    assert (
        db.check_regulation_validity("145/2026/VBHN-TT-BCT")["versions"][0]["temporal_result"]
        == "CONSOLIDATION_ONLY"
    )
    assert "REPEALS" in [v["relationship_type"] for v in db.get_regulation_history("41/2026/TT-BXD")["links"]]
    assert db.get_recent_regulatory_changes(limit=4)["events"]
    assert db.find_commodities("vach ngan ac quy")[0]["hs_code"] == "85079092"
    assert db.find_commodities("vách ngăn ắc quy")[0]["classification_status"] == "DESCRIPTION_ONLY"


def test_past_system_time(manifest):
    with Research(OUT, WORK, as_known_at="2001-01-01") as repo:
        assert not repo.search(number="41/2026/TT-BXD")["results"]
        assert not direct(repo, "85071092")
        assert not repo.get_regulation_history("41/2026/TT-BXD")["versions"]


def test_selective_appendix_impact(db, inv):
    row = db.all(
        """SELECT p.*,d.document_id,d.document_number,c.source_url,m.mapping_id,m.record_id FROM rule_hs_mappings m JOIN scope_expressions s USING(scope_id) JOIN regulatory_rules r USING(rule_version_id) JOIN legal_provisions p USING(provision_version_id) JOIN citations c USING(provision_version_id) JOIN legal_documents d ON c.document_id=d.document_id JOIN hs_reference h USING(record_id) WHERE r.rule_code='mfn' AND h.hs_code='85071092'"""
    )[0]
    d = dict(
        document_id=row["document_id"],
        number=row["document_number"],
        snapshot="test-1",
        semantic_hash="same",
        url=row["source_url"],
    )
    e = diff(
        d,
        dict(d, snapshot="test-2"),
        [row],
        [dict(row, provision_version_id="test", normalized_text_vi=row["normalized_text_vi"] + " X")],
    )
    impacts = trace(e, db.db, inventory=inv)
    assert {a["entity_id"] for a in impacts if a["entity_type"] == "MAPPING"} == {row["mapping_id"]}
    assert {a["entity_id"] for a in impacts if a["entity_type"] == "HS_RECORD"} == {row["record_id"]}
    assert {"RETRIEVAL_CHUNK", "SEARCH_INDEX", "EMBEDDING_KEY", "SCOPE"} <= {a["entity_type"] for a in impacts}


@pytest.mark.parametrize(
    "on,era,primary", [("2027-02-28", "2014", "54/2014/QH13"), ("2027-03-01", "2027", "11/2026/QH16")]
)
def test_legal_transition_dates(db, on, era, primary):
    def windows(direction, **facts):
        return {
            r["rule_code"]: r
            for r in db.get_regulations_by_hs_code(
                "04090000",
                direction,
                at=on,
                domain="GENERAL_CUSTOMS",
                facts=dict(facts, standard_customs_dossier=True, declaration_registered=True),
            )["results"]
        }

    v = windows("IMPORT")
    assert sorted(v) == ["filing_import_" + era, "filing_validity_" + era]
    assert all(r["citation"]["document_number"] == primary for r in v.values())
    assert all(r["evaluation"] == YES and r["status"] == REVIEW for r in v.values())
    f = windows("EXPORT", express_delivery_service=False)
    assert f["filing_express_" + era]["evaluation"] == NO and f["filing_export_" + era]["evaluation"] == YES
    f = windows("EXPORT")
    assert f["filing_express_" + era]["evaluation"] == MISSING


@pytest.mark.parametrize(
    "date_,threshold,n,expect",
    [
        ("2027-06-30", 600, "600", NO),
        ("2027-06-30", 600, "600.001", YES),
        ("2027-07-01", 90, "90", NO),
        ("2027-07-01", 90, "90.001", YES),
    ],
)
def test_lead_limit_not_shipment_conclusion(db, date_, threshold, n, expect):
    rule = "paint_lead_review_" + str(threshold)
    data = direct(db, "32091090", at=date_, rule_code=rule)
    assert data and not direct(
        db, "32091090", at=date_, rule_code="paint_lead_review_" + ("90" if threshold == 600 else "600")
    )
    each = {a["scope_id"]: True for a in data}
    facts = dict(paint_for_vietnamese_market=True, paint_qcvn_08_scope=True, lead_content_ppm=n)
    if expect == YES:
        assert (
            direct(db, "32091090", at=date_, rule_code=rule, facts=facts, scope_matches=each)[0]["evaluation"]
            == MISSING
        )
    r = direct(
        db,
        "32091090",
        at=date_,
        rule_code=rule,
        facts=dict(facts, market_window_confirmed=True),
        scope_matches=each,
    )[0]
    assert r["evaluation"] == expect and r["status"] != YES


def test_honey_is_not_automatically_medicine(db):
    a = direct(db, "04090000", rule_code="health_list_11")
    assert a and all(v["missing_fields"] and v["scope_id"] for v in a)
    assert any("167." in v["scope_citation"]["source_location"] for v in a)
    assert (
        direct(db, "04090000", rule_code="health_list_11", facts={"human_medicinal_use": False})[0][
            "evaluation"
        ]
        == NO
    )
    assert not direct(db, "85079092", rule_code="health_list_7")
    assert not direct(db, "85079092", rule_code="health_list_8")
    assert (
        db.get_regulations_by_hs_code("85079092", "IMPORT", rule_code="health_unlisted")["results"][0][
            "evaluation"
        ]
        == MISSING
    )


def test_no_unapproved_digit_repair(db):
    observed = db.all(
        "SELECT s.original_code,s.candidate_count,s.verification_status FROM scope_expressions s WHERE s.group_code LIKE 'health_list_%' AND s.verification_status IN ('CROSSWALK_REQUIRED','UNRESOLVED')"
    )
    assert {"2933.39", "3004.9", "3510.10.90", "3004.20.39300 4.20.32"} <= {
        t["original_code"] for t in observed
    }
    assert all(t["candidate_count"] == 0 for t in observed)
    assert db.all(
        "SELECT 1 FROM scope_expressions WHERE group_code='health_list_5' AND original_code='30042099' AND candidate_count=1"
    )
    assert db.all(
        "SELECT 1 FROM scope_expressions WHERE original_code='3004.90.55/59' AND candidate_count=2 AND verification_status='LAYOUT_REVIEW'"
    )


@pytest.mark.parametrize(
    "key,level,expected",
    [
        ("24", 59.99, NO),
        ("24", 60, YES),
        ("24", 200, YES),
        ("24", 200.01, NO),
        ("5", 59.99, NO),
        ("5", 60, YES),
        ("5", 201, YES),
        ("5", -1, REVIEW),
    ],
)
def test_wifi_fields_and_distinct_power_bands(db, key, level, expected):
    rule = "wifi_" + key + "_power"
    facts = {
        "wifi_transceiver": True,
        "explosion_protected_communications": False,
        "wifi_" + key + "_eirp_mw": level,
        "wifi_" + key + "_band_confirmed": True,
    }
    item = direct(db, "85176251", rule_code=rule)
    assert len(item) == 1 and item[0]["scope_id"]
    args = dict(rule_code=rule, scope_matches={item[0]["scope_id"]: True})
    res = direct(db, "85176251", facts=facts, **args)[0]
    assert res["evaluation"] == expected and res["status"] != YES
    assert {f["requirement_role"] for f in res["documents"]} == {"SPECIALIZED_PROCEDURE"}
    assert (
        direct(db, "85176251", facts=dict(facts, explosion_protected_communications=True), **args)[0][
            "evaluation"
        ]
        == NO
    )
    assert direct(db, "85176251", facts=dict(facts, wifi_transceiver=False), **args)[0]["evaluation"] == NO


def test_power_bank_is_not_mobile_battery(db):
    x = direct(db, "85076031", rule_code="ict_lithium_phone")
    assert x
    y = direct(
        db,
        "85076031",
        facts={"external_power_bank": True},
        scope_matches={x[0]["scope_id"]: True},
        rule_code="ict_lithium_phone",
    )
    assert y and all(r["evaluation"] == NO for r in y) and y[0]["exception_matches"]
    assert not direct(db, "85079092", rule_code="ict_lithium_phone")
    assert db.all("SELECT 1 FROM hs_code_crosswalks WHERE source_code='85076010' AND record_id IS NULL")
    assert db.get_regulations_by_hs_code("85076010", "IMPORT")["status"] == MISSING


def test_energy_eligibility_has_no_implicit_hs(db):
    first = direct(db, "87032145", rule_code="vehicle_energy_index")
    assert first and "CHECK_ORIGINAL_SCOPE" in first[0]["issues"]
    assert not direct(db, "87038012", rule_code="vehicle_energy_index")
    a = db.get_regulations_by_hs_code(
        "87032145", "IMPORT", rule_code="vehicle_energy", facts={"new_or_used": "USED"}
    )["results"][0]
    assert a["evaluation"] == NO and a["exception_matches"]
    for day, expected in [("2027-12-31", True), ("2028-01-01", False)]:
        assert (
            bool(
                db.get_regulations_by_hs_code("87032145", "IMPORT", rule_code="vehicle_old_label", at=day)[
                    "results"
                ]
            )
            == expected
        )


def test_investigation_name_and_law_change(db):
    q = direct(db, "72193200", rule_code="ad_inquiry")
    assert q and "AD25" in q[0]["rule_name_vi"] and "INVESTIGATION_ONLY" in q[0]["issues"]
    r = db.get_regulation_history("11/2026/QH16")
    changed = [
        v for v in r["links"] if v["relationship_type"] == "AMENDS" and v["target_number"] == "54/2014/QH13"
    ]
    assert len(changed) >= 2 and all(a["target_provision_version_id"] for a in changed)


def test_unmapped_scope_requires_explicit_lookup(db):
    code = "87038012"
    filters = dict(rule_code="vehicle_energy_index")
    assert not direct(db, code, **filters)
    groups = direct(db, code, include_unmapped=True, **filters)
    assert groups
    assert all(not r["mapping_id"] and r["evaluation"] != YES for r in groups)


@pytest.mark.parametrize(
    "method",
    [
        "get_regulations_by_hs_code",
        "get_applicable_rules",
        "get_required_documents",
        "get_missing_applicability_conditions",
    ],
)
def test_missing_edition_preserved_by_all_retrieval_layers(db, method):
    x = getattr(db, method)("85076010", "IMPORT")
    assert x["missing_fields"] == ["hs_nomenclature_version"] and x["status"] == MISSING
    key = "by_rule" if method == "get_missing_applicability_conditions" else "results"
    assert not x[key] and not x["verified_requirements"]


@pytest.mark.parametrize(
    "wrong",
    [
        {"hs_code": "01012100"},
        {"trade_direction": "EXPORT"},
        {"declaration_date": "2025-01-01"},
        {"hs_nomenclature_version": "other"},
        {"matches_legal_description": True},
        "invalid",
    ],
)
def test_no_specific_fact_can_override_fixed_context(db, wrong):
    with pytest.raises(ValueError):
        direct(db, "85079092", rule_facts={"mfn": wrong})


def test_cached_index_still_checks_phase_reference_and_manifest(tmp_path, monkeypatch, manifest):
    import retrieval.store as store
    from regbase import write, filehash

    root = tmp_path / "data"
    hs = tmp_path / "phase2a"
    hs.write_bytes(b"first")
    monkeypatch.setattr(store, "PHASE2A", hs)
    root.mkdir()
    row = root / "observed"
    row.write_text("unmodified")
    write(
        root / "manifest.json",
        {"reference_hashes": {"phase_2a": filehash(hs)}, "files": store.checksum_tree(root)},
    )
    current = store.index_path(root, tmp_path)
    current.parent.mkdir(parents=True)
    current.touch()
    assert store.init_index(root, tmp_path) == (current, True)
    hs.write_bytes(b"updated")
    with pytest.raises(ValueError, match="HS edition"):
        store.init_index(root, tmp_path)
    hs.write_bytes(b"first")
    row.write_text("changed")
    with pytest.raises(ValueError, match="manifest"):
        store.init_index(root, tmp_path)


def test_empty_history_does_not_imply_validity(db):
    assert db.get_regulation_history("nonexistent")["status"] == MISSING
    assert db.get_recent_regulatory_changes(since="2099-01-01")["status"] == MISSING


@pytest.mark.parametrize("filter_by", [{}, {"rule_code": "chemical_permit"}, {"domain": "PROHIBITED_GOODS"}])
def test_conflicting_controls_never_disappear_under_a_display_filter(db, filter_by):
    # Deliberately incompatible claims from a hypothetical user. No actual classification asserted.
    facts = dict(
        new_or_used="USED",
        part_of_banned_used_product=True,
        special_control_chemical=True,
        chemical_group="2",
        is_mixture=True,
        mass_percent=6,
        article21_6_product=False,
    )
    x = db.get_regulations_by_hs_code("28011000", "IMPORT", facts=facts, **filter_by)
    assert x["status"] == REVIEW and not x["verified_requirements"]
    assert len(x["conflicts"]) == 1
    clash = x["conflicts"][0]
    assert any(
        v["rule_code"] == "used_parts" and v["citation"]["provision_version_id"] for v in clash["prohibition"]
    )
    assert any(
        v["rule_code"] == "chemical_permit" and v["citation"]["provision_version_id"] for v in clash["permit"]
    )
    participants = [r for r in x["results"] if r["rule_code"] in {"chemical_permit", "used_parts"}]
    assert participants and all(
        r["status"] == REVIEW and "OVERLAPPING_CONTROLS" in r["issues"] for r in participants
    )
    if "rule_code" in filter_by:
        assert {r["rule_code"] for r in x["results"]} == {"chemical_permit"}
    assert not db.get_regulations_by_hs_code(
        "28011000", "IMPORT", facts=dict(facts, new_or_used="NEW"), **filter_by
    )["conflicts"]
    assert not db.get_regulations_by_hs_code("28011000", "EXPORT", facts=facts, **filter_by)["conflicts"]


def test_special_ban_application_is_not_permission(db):
    facts = {"new_or_used": "USED", "part_of_banned_used_product": True, "special_ban_application": True}
    x = db.get_required_documents("85079092", "IMPORT", facts=facts, rule_code="special_ban_application")
    assert x["conflicts"] and x["status"] == REVIEW
    assert x["results"] and all(
        "OVERLAPPING_CONTROLS" in d["issues"] and d["status"] == REVIEW for d in x["results"]
    )
    assert not db.get_required_documents(
        "85079092", "IMPORT", facts={"special_ban_application": True}, rule_code="special_ban_application"
    )["conflicts"]
