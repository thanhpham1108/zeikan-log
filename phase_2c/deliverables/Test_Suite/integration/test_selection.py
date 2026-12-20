"""Exercise candidate selection on actual exports for each reachable version."""

from datetime import date


def test_real_selection_matrix(eng, snap, demo):
    source = {}
    for code, maps in snap.mapping.items():
        for m in maps:
            source.setdefault(m.source_version, []).append((code, m.start, m.end))
    seen = set()
    without = set()
    for r in snap.regulations:
        start = max(r.effective_from, date(2022, 12, 30))
        if r.business_scope == "GENERAL_APPLICABILITY":
            code, day = "01012100", start
        else:
            if r.source_version_id not in source:
                without.add(r.rule_id)
                continue
            choices = [
                (k, max(start, a))
                for k, a, b in source[r.source_version_id]
                if r.effective(max(start, a))
                and (not b or b > max(start, a) or r.temporal_status == "EXTENSION_CANDIDATE")
            ]
            assert choices, r.rule_id
            code, day = min(choices)
        payload = {
            **demo,
            "items": [{"item_id": "I", "hs_code": code}],
            "direction": r.applicable_trade_directions[0],
            "legal_effective_date": str(day),
            "domains": [r.domain],
        }
        d = eng.evaluate(payload)
        rows = [x for x in d.validation_results if x.rule_id == r.rule_id]
        assert len(rows) == 1 and rows[0].rule_version == r.rule_version
        result = rows[0]
        assert result.action != "BLOCK" and result.validation != "PASS"
        if day > snap.cutoff:
            assert result.applicability == "UNKNOWN" and d.human_review_required
        assert set(r.primary_ids) <= set(result.evidence_ids)
        if r.business_scope != "GENERAL_APPLICABILITY":
            assert result.scope_ids
        seen.add(r.key)
    assert len(seen) == 222 and len(without) == 9
    for direction in ["EXPORT", "IMPORT"]:
        d = eng.evaluate({**demo, "direction": direction, "domains": None})
        assert set(d.evaluated_items[0]["unmapped_rules"]) <= without
        assert not without.intersection(x.rule_id for x in d.validation_results)
        assert any(q.code == "UNMAPPED_LIST" for q in d.review_queue)
