"""Selective dependency walk over the last known research release."""

from retrieval.store import *
from collections import defaultdict, deque
from normalization.structure import *
from mapping.hs import Inventory


def proposed(event, typ, ident, action="Rà soát phiên bản và phạm vi trước khi tái sử dụng."):
    return dict(
        change_event_id=event["change_event_id"],
        entity_type=typ,
        entity_id=ident,
        previous_state="RESEARCH_BASELINE",
        proposed_state="REASSESS",
        severity=event["review_priority"],
        required_action=action,
        effective_from=event.get("effective_from"),
        verification_status="PENDING_VERIFICATION",
    )


def trace(event, db, *, inventory=None, dependencies=None):
    impact = {}

    def hit(kind_, ident, msg=None):
        if ident is None:
            return
        if (kind_, ident) not in impact:
            impact[kind_, ident] = proposed(event, kind_, ident, *([msg] if msg else []))

    def q(sql, *args):
        return sql_rows(db, sql, args)

    def scalars(sql, *args):
        return {r[0] for r in db.execute(sql, args)}

    document = event["document_id"]
    changes = event.get("affected_provisions", [])
    hit("SOURCE_VERSION", event.get("new_version_id") or document)
    if "FORMATTING_ONLY" in event["change_flags"]:
        hit(
            "SOURCE_FILE",
            event["new_content_reference"],
            "Đối chiếu bố cục trước khi xác nhận chỉ thay đổi định dạng.",
        )
        return list(impact.values())
    flags = set(event["change_flags"])
    broad = (
        bool(
            flags
            & {
                "EFFECTIVE_DATE",
                "REPLACEMENT",
                "SUSPENSION",
                "PARSER_FAILURE",
                "METADATA_CHANGE",
                "ORDER_CHANGED",
            }
        )
        or not changes
    )
    pids = set()
    to_expand = set()
    headings = set()
    extra_codes = set(event.get("added_hs", [])) | set(event.get("removed_hs", []))
    for c in changes:
        for which in ("before", "after"):
            p = c.get(which)
            if not p:
                continue
            pid = p.get("provision_version_id")
            hit("PROVISION", pid)
            hit("RETRIEVAL_CHUNK", pid)
            hit("EMBEDDING_KEY", pid, "Làm mới nếu đã tạo véc-tơ cho đoạn này.")
            if which == "before":
                pids.add(pid)
                if p.get("provision_type") in ("ARTICLE", "CLAUSE", "CHAPTER", "APPENDIX", "SECTION"):
                    to_expand.add(pid)
                if p.get("provision_id"):
                    pids.update(
                        scalars(
                            "SELECT provision_version_id FROM legal_provisions WHERE provision_id=?",
                            p["provision_id"],
                        )
                    )
        extra_codes.update(c.get("previous_codes", []))
        extra_codes.update(c.get("current_codes", []))
    for pid in to_expand:
        pids.update(
            scalars(
                "WITH RECURSIVE body(id) AS (SELECT ? UNION SELECT p.provision_version_id FROM legal_provisions p JOIN body ON p.parent_version_id=body.id) SELECT id FROM body",
                pid,
            )
        )
    # Traversal is confined to typed legal edges and cited amendment targets.
    full = set()
    rules = set()
    scoped = defaultdict(set)
    record_ids = set()
    new_records = set()
    if broad:
        full.add(document)
    numbers = event.get("cited_numbers", [])
    if flags & {"REPEAL", "PARTIAL_REPEAL", "AMENDMENT", "REPLACEMENT", "SUSPENSION", "RELATIONSHIP_CHANGED"}:
        for number in numbers:
            for target in scalars("SELECT document_id FROM legal_documents WHERE document_number=?", number):
                # A single explicit target article with no other article reference can be narrowed.
                articles = set()
                for c in changes:
                    if number in c.get("cited_numbers", []):
                        for ref in c.get("references_in_text", []):
                            articles.update(re.findall(r"(?i)Điều\s+(\d+[a-z]?)", ref))
                matched = set()
                if len(articles) == 1 and not flags & {"REPLACEMENT", "SUSPENSION"}:
                    matched = scalars(
                        "SELECT p.provision_version_id FROM legal_provisions p JOIN legal_document_versions v USING(document_version_id) WHERE v.document_id=? AND p.article_number=?",
                        target,
                        next(iter(articles)),
                    )
                if matched:
                    pids.update(matched)
                else:
                    full.add(target)
    for c in extra_codes:
        if c.isdigit() and len(c) in (2, 4, 6, 8):
            ids = scalars("SELECT record_id FROM hs_reference WHERE hs_code LIKE ?", c + "%")
            if not ids:
                hit("UNMATCHED_CODE", c)
            new_records.update(ids)
    if pids:
        for off in range(0, len(pids), 400):
            batch = list(sorted(pids))[off : off + 400]
            params = placeholders(batch)
            rules.update(
                scalars(
                    "SELECT rule_version_id FROM rule_sources WHERE provision_version_id IN (" + params + ")",
                    *batch,
                )
            )
            for x in q(
                "SELECT scope_id,rule_version_id FROM scope_expressions JOIN rule_scopes USING(scope_id) WHERE provision_version_id IN ("
                + params
                + ")",
                *batch,
            ):
                scoped[x["rule_version_id"]].add(x["scope_id"])
            for x in q(
                "SELECT target_provision_version_id,target_document_id FROM legal_relationships WHERE relationship_type!=? AND evidence_id IN ("
                + params
                + ")",
                "REFERENCES",
                *batch,
            ):
                if x["target_provision_version_id"]:
                    rules.update(
                        scalars(
                            "SELECT rule_version_id FROM rule_sources WHERE provision_version_id=?",
                            x["target_provision_version_id"],
                        )
                    )
                else:
                    full.add(x["target_document_id"])
    if not rules and not scoped and not full:
        if any(x.get("before") is None for x in changes) and new_records:
            # New rows are matched only against the same published table, if available.
            for c in changes:
                if c.get("before") or not c.get("after"):
                    continue
                m = re.match(r"^(\d+\.T\d+\.)R\d+", c["after"].get("source_location") or "")
                if not m:
                    continue
                for rv in scalars(
                    """SELECT DISTINCT r.rule_version_id FROM rule_scopes r JOIN scope_expressions s USING(scope_id)
     JOIN legal_provisions p USING(provision_version_id) JOIN legal_document_versions d USING(document_version_id)
     WHERE d.document_id=? AND p.source_location LIKE ?""",
                    document,
                    m[1] + "%",
                ):
                    scoped[rv] = set()
        if not scoped:
            full.add(document)
    todo = deque(sorted(full))
    visited = set()
    while todo:
        d = todo.popleft()
        if d in visited:
            continue
        visited.add(d)
        hit("DOCUMENT", d)
        rules.update(
            scalars(
                """SELECT DISTINCT x.rule_version_id FROM rule_sources x JOIN legal_provisions p USING(provision_version_id)
   JOIN legal_document_versions v USING(document_version_id) WHERE v.document_id=?""",
                d,
            )
        )
        rules.update(
            scalars(
                """SELECT DISTINCT l.rule_version_id FROM rule_scopes l JOIN scope_expressions s USING(scope_id)
   JOIN legal_provisions p USING(provision_version_id) JOIN legal_document_versions v USING(document_version_id) WHERE v.document_id=?""",
                d,
            )
        )
        for x in q(
            """SELECT DISTINCT e.target_document_id,e.target_provision_version_id FROM legal_relationships e
   JOIN legal_document_versions v ON v.document_version_id=e.source_version_id WHERE v.document_id=? AND e.relationship_type!='REFERENCES'""",
            d,
        ):
            if x["target_provision_version_id"]:
                rules.update(
                    scalars(
                        "SELECT rule_version_id FROM rule_sources WHERE provision_version_id=?",
                        x["target_provision_version_id"],
                    )
                )
            elif x["target_document_id"] not in visited:
                todo.append(x["target_document_id"])
        for pid in scalars(
            "SELECT evidence_id FROM legal_relationships WHERE target_document_id=? AND relationship_type!=?",
            d,
            "REFERENCES",
        ):
            rules.update(scalars("SELECT rule_version_id FROM rule_sources WHERE provision_version_id=?", pid))
    for rv in sorted(rules | set(scoped)):
        wide = rv in rules
        hit("RULE_VERSION" if wide else "RULE_SCOPE_REVIEW", rv)
        hit("SEARCH_INDEX", rv)
        for table, pk, t in [
            ("document_requirements", "requirement_id", "DOCUMENT_REQUIREMENT"),
            ("rule_exceptions", "exception_id", "EXCEPTION"),
            ("rule_conditions", "condition_id", "CONDITION"),
            ("rule_attribute_links", "attribute_id", "PHASE1_ATTRIBUTE"),
        ]:
            for ident in scalars("SELECT " + pk + " FROM " + table + " WHERE rule_version_id=?", rv):
                hit(t, ident)
        if wide:
            hit("CACHE_RULE_KEY", rv)
            record_ids.update(scalars("SELECT record_id FROM rule_hs_mappings WHERE rule_version_id=?", rv))
            if scalars(
                "SELECT rule_id FROM regulatory_rules WHERE rule_version_id=? AND commodity_scope='GENERAL_APPLICABILITY'",
                rv,
            ):
                hit(
                    "GENERAL_REQUIREMENT",
                    rv,
                    "Kiểm tra các hồ sơ chịu điều kiện chung, kể cả khi không có mã liên kết.",
                )
        else:
            for sid in scoped[rv]:
                hit("SCOPE", sid)
                for row in q(
                    "SELECT mapping_id,record_id FROM rule_hs_mappings WHERE rule_version_id=? AND scope_id=?",
                    rv,
                    sid,
                ):
                    hit("MAPPING", row["mapping_id"])
                    record_ids.add(row["record_id"])
            for rec in new_records:
                hit("RULE_HS", rv + "|" + rec)
    for rec in sorted(record_ids | new_records):
        hit("HS_RECORD", rec)
        hit("HS_HEADING", rec.split(":")[-1][:4])
        hit("SEARCH_HS_KEY", rec)
    if dependencies:
        for k, v in list(impact):
            for cache in dependencies(k, v):
                hit("CACHED_ANSWER", cache, "Không sử dụng lại câu trả lời khi chưa kiểm tra.")
    if flags & {"NEW_DOCUMENT", "PARSER_FAILURE"} and not rules and not scoped:
        hit(
            "UNBOUNDED_CHANGE",
            document,
            "Chưa giới hạn được tác động. Cảnh báo khi tra cứu và chuyển xác minh.",
        )
    return [impact[k] for k in sorted(impact)]
