"""Evidence-first lookup. Hypothetical matches stay separate from verified requirements."""

from retrieval.store import *
from mapping.logic import *
from normalization.build import status_for
from dataclasses import dataclass


def iso_day(at):
    return date.fromisoformat(str(at)).isoformat()


def knowledge_stamp(at):
    if not at:
        return now()
    if len(str(at)) == 10:
        return (
            datetime.combine(date.fromisoformat(str(at)), datetime.max.time(), tzinfo=TZ)
            .astimezone(timezone.utc)
            .isoformat(timespec="microseconds")
        )
    return moment(at).astimezone(timezone.utc).isoformat(timespec="microseconds")


def doc_on(x, at):
    n = x.get("document_number")
    s = x.get("effective_from")
    e = x.get("effective_to")
    if x.get("legal_character") == "CONSOLIDATED_REFERENCE":
        return "CONSOLIDATION_ONLY"
    if not s:
        return "DATE_UNCONFIRMED"
    if at < s:
        return "NOT_YET_EFFECTIVE"
    if e and at >= e:
        return "OUTSIDE_WINDOW"
    if n == "46/2026/NĐ-CP" and at >= "2026-04-06":
        return "SUSPENDED_RECHECK"
    if n == "15/2018/NĐ-CP" and at >= "2026-01-26":
        return "TRANSITION_RECHECK"
    return (
        x["temporal_status"]
        if x.get("temporal_status")
        in ("AMENDED_CHECK_SCOPE", "UNPROFILED_REVIEW", "RETROACTIVE_REVIEW", "INVESTIGATION")
        else "IN_WINDOW_RECHECK"
    )


def ensure_input(hs_code, direction, version=NOM):
    if not isinstance(hs_code, str) or not re.fullmatch("[0-9]{8}", hs_code):
        raise ValueError("Chỉ nhận mã HS chuỗi 8 chữ số còn số 0 ở đầu.")
    if version != NOM:
        raise ValueError("Cần tương quan danh mục.")
    if direction not in ("IMPORT", "EXPORT"):
        raise ValueError("Cần chiều IMPORT hoặc EXPORT.")


def _brief(c):
    if c.get("excerpt_vi") and len(c["excerpt_vi"]) > 630:
        c["excerpt_vi"] = c["excerpt_vi"][:630] + "…"
        c["abridged"] = True
    return c


def _window(table, at):
    return (
        table + ".effective_from<=? AND (" + table + ".effective_to IS NULL OR " + table + ".effective_to>?)",
        [at, at],
    )


def control_side(row):
    """Flag overlapping positive conditions, never infer precedence from a document role."""
    if row["evaluation"] != YES:
        return None
    if row["requirement_type"] == "PROHIBITION":
        return "prohibition"
    if row["requirement_type"] == "LICENSE" or row["rule_code"] == "special_ban_application":
        return "permit"
    return None


def control_overlaps(results):
    sides = {"prohibition": [], "permit": []}
    for row in results:
        side = control_side(row)
        if side:
            sides[side].append(
                {
                    field: row[field]
                    for field in (
                        "rule_version_id",
                        "rule_code",
                        "scope_id",
                        "mapping_id",
                        "citation",
                        "scope_citation",
                    )
                }
            )
    if not all(sides.values()):
        return []
    return [
        dict(
            status=REVIEW,
            kind="OVERLAPPING_CONTROLS",
            notice_vi="Cùng khớp nhánh cấm và nhánh giấy phép hoặc xin phép đặc biệt. Kiểm tra điều kiện loại trừ, thẩm quyền và quyết định cho phép riêng. Chưa xác định quy định ưu tiên.",
            **sides,
        )
    ]


class Research:
    def __init__(self, root=OUT, work=WORK, *, as_known_at=None):
        self.root = Path(root)
        self.work = Path(work)
        self.release = read(self.root / "manifest.json")
        self.db = open_index(root, work)
        self.knowledge = knowledge_stamp(as_known_at)
        self.digest = signature(self.root)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def all(self, sql, *args):
        return sql_rows(self.db, sql, args)

    def base(self, at=None):
        cutoff = self.release["research_cutoff"]
        asof = iso_day(at or cutoff)
        return dict(
            reference_date=asof,
            research_cutoff=cutoff,
            known_at=self.knowledge,
            dataset_version=self.release["dataset_version"],
            basis="RESEARCH_CANDIDATES",
            conflicts=[],
            verified_requirements=[],
            freshness="AFTER_CUTOFF_RECHECK" if asof > cutoff else "SNAPSHOT_ONLY",
            warning_vi="Kết quả tra cứu có điều kiện. Không kết luận được phép, bị cấm hoặc miễn nếu thiếu chứng cứ.",
        )

    def changes(self):
        state = self.work / "state/ledger.sqlite"
        if not state.exists():
            return {}
        with closing(sqlite3.connect(state.as_uri() + "?mode=ro", uri=True)) as db:
            blocked = {
                (v[0], v[1]): v[2]
                for v in db.execute(
                    "SELECT entity_type,entity_id,change_id FROM holds WHERE cleared_at IS NULL"
                )
            }
            if (
                db.execute("SELECT 1 FROM checkpoints WHERE key LIKE 'processing:%' LIMIT 1").fetchone()
                or db.execute("SELECT 1 FROM updates WHERE status='CHANGE_DETECTED' LIMIT 1").fetchone()
            ):
                blocked["ALL", "*"] = "ANALYSIS_PENDING"
            return blocked

    def search(
        self,
        q="",
        *,
        number=None,
        article=None,
        clause=None,
        appendix=None,
        domain=None,
        document_type=None,
        at=None,
        cas=None,
        limit=15,
        include_historical=False,
    ):
        if not any([q, number, article, clause, appendix, domain, document_type, cas]):
            raise ValueError("Cần tiêu chí tra cứu.")
        env = self.base(at)
        at = env["reference_date"]
        conds = ["c.document_known<=?"]
        args = [self.knowledge]
        joins = ""
        order = "p.ordinal"
        if q:
            query = clean_fts(q)
            if not query:
                raise ValueError("Từ khóa không hợp lệ")
            joins += " JOIN legal_search ON p.rowid=legal_search.rowid"
            conds.append("legal_search MATCH ?")
            args.append(query)
            order = "legal_search.rank,p.ordinal"
        if cas:
            joins += " JOIN chemical_identifiers ci USING(provision_version_id)"
            conds.extend(["ci.checksum_valid=1", "ci.cas_number=?"])
            args.append(cas)
        if document_type:
            joins += " JOIN legal_documents docs ON docs.document_id=c.document_id"
            conds.append("docs.document_type=?")
            args.append(document_type)
        for field, v in [
            ("c.document_number", number),
            ("c.article_number", article),
            ("c.clause_number", clause),
            ("c.appendix_number", appendix),
            ("p.domain_id", domain),
        ]:
            if v is not None:
                conds.append(field + "=?")
                args.append(str(v))
        if not include_historical:
            conds += [
                "(c.document_start IS NULL OR c.document_start<=?)",
                "(c.document_end IS NULL OR c.document_end>?)",
            ]
            args += [at, at]
        matches = self.all(
            "SELECT c.*,p.context_json,p.provision_type FROM citations c JOIN legal_provisions p USING(provision_version_id) "
            + joins
            + " WHERE "
            + " AND ".join(conds)
            + " ORDER BY "
            + order
            + " LIMIT ?",
            *args,
            max(1, min(int(limit), 100)),
        )
        for m in matches:
            m["path"] = article_context(self.db, m["provision_version_id"])[:-1]
            m["context"] = json.loads(m.pop("context_json") or "{}")
            m["temporal_result"] = doc_on(
                dict(m, effective_from=m["document_start"], effective_to=m["document_end"]), at
            )
        return dict(env, results=matches, status=REVIEW if matches else MISSING)

    def find_commodities(self, q, limit=12):
        if not clean_fts(q):
            raise ValueError("Nhập mô tả hàng hóa.")
        q = re.sub(r"\bac quy\b", "ac qui", fold(q))
        data = self.all(
            "SELECT code FROM goods_search WHERE goods_search MATCH ? ORDER BY rank LIMIT ?",
            clean_fts(q),
            max(50, min(int(limit) * 12, 600)),
        )
        inv = Inventory()
        terms = set(re.findall("[a-z0-9]+", q))
        data.sort(
            key=lambda x: (
                -len(terms.intersection(re.findall("[a-z0-9]+", fold(inv.data[x["code"]]["description_vi"]))))
            )
        )
        leaf_overlap = lambda c: len(
            terms.intersection(re.findall("[a-z0-9]+", fold(inv.data[c["code"]]["description_vi"])))
        )
        if data and leaf_overlap(data[0]) >= 2:
            data = [c for c in data if leaf_overlap(c)]
        data = data[: max(1, min(int(limit), 50))]
        return [
            dict(
                hs_code=c["code"],
                description_vi=inv.data[c["code"]]["full_description_vi"],
                record_id=inv.data[c["code"]]["record_id"],
                classification_status="DESCRIPTION_ONLY",
            )
            for c in data
        ]

    def get_regulation_history(self, number, *, depth=1, limit=100):
        versions = self.all(
            "SELECT * FROM legal_documents JOIN legal_document_versions USING(document_id) WHERE document_number=? AND known_from<=? ORDER BY known_from",
            number,
            self.knowledge,
        )
        links = []
        seen = set()
        frontier = {d["document_id"] for d in versions}
        for _ in range(max(0, min(3, depth))):
            if not frontier:
                break
            ks = sorted(frontier)
            params = placeholders(ks)
            sql = f"""SELECT e.*,a.document_number source_number,b.document_number target_number,a.document_id source_doc
    FROM legal_relationships e JOIN legal_document_versions x ON e.source_version_id=x.document_version_id
    JOIN legal_documents a USING(document_id) JOIN legal_documents b ON e.target_document_id=b.document_id
    WHERE (a.document_id IN ({params}) OR b.document_id IN ({params})) AND x.known_from<=?
    ORDER BY (relationship_type='REFERENCES'),relationship_id LIMIT ?"""
            found = self.all(sql, *ks, *ks, self.knowledge, min(limit, 500))
            frontier = set()
            for e in found:
                if e["relationship_id"] in seen:
                    continue
                seen.add(e["relationship_id"])
                links.append(e)
                frontier.update([e["source_doc"], e["target_document_id"]])
            if len(links) >= limit:
                break
        return dict(
            self.base(),
            versions=versions,
            status=REVIEW if versions else MISSING,
            links=links[:limit],
            limit_reached=len(links) >= limit,
        )

    def check_regulation_validity(self, number, *, at=None):
        env = self.base(at)
        hist = self.get_regulation_history(number)
        at = env["reference_date"]
        return dict(
            env,
            status=REVIEW if hist["versions"] else MISSING,
            versions=[dict(x, temporal_result=doc_on(x, at)) for x in hist["versions"]],
            changes=[x for x in hist["links"] if x["relationship_type"] != "REFERENCES"],
        )

    def get_recent_regulatory_changes(self, *, since=None, limit=30, include_baseline=False):
        filters = ["detected_at<=?"]
        args = [self.knowledge]
        if since:
            filters.append("detected_at>=?")
            args.append(iso_day(since))
        if not include_baseline:
            filters.append("change_type!='BASELINE_OBSERVED'")
        s = self.all(
            "SELECT * FROM regulatory_change_events e JOIN legal_documents d USING(document_id) WHERE "
            + " AND ".join(filters)
            + " ORDER BY detected_at DESC,change_event_id LIMIT ?",
            *args,
            max(1, min(limit, 500)),
        )
        return dict(self.base(), events=s, status=REVIEW if s else MISSING)

    def get_regulations_by_hs_code(
        self,
        hs_code,
        direction,
        *,
        at=None,
        domain=None,
        rule_code=None,
        include_general=True,
        include_unmapped=False,
        version=NOM,
        facts=None,
        scope_matches=None,
        rule_facts=None,
        with_evidence=True,
    ):
        ensure_input(hs_code, direction, version)
        facts = dict(facts or {})
        scope_matches = scope_matches or {}
        rule_facts = rule_facts or {}
        env = self.base(at)
        at = env["reference_date"]
        hs = self.all("SELECT * FROM hs_reference WHERE hs_code=? AND nomenclature_version=?", hs_code, version)
        if not hs or not valid_on(at, hs[0]["effective_from"], hs[0]["effective_to"]):
            return dict(
                env,
                results=[],
                status=MISSING,
                missing_fields=["hs_nomenclature_version"],
                gap="Không xác nhận được mã tại phiên bản hoặc ngày yêu cầu.",
            )
        fixed = {
            "hs_code": hs_code,
            "trade_direction": direction,
            "hs_nomenclature_version": version,
            "declaration_date": at,
        }
        if not isinstance(rule_facts, dict) or not isinstance(scope_matches, dict):
            raise ValueError("Dữ kiện riêng phải là đối tượng JSON.")
        for supplied in [facts, *rule_facts.values()]:
            if not isinstance(supplied, dict):
                raise ValueError("Cần tập dữ kiện theo từng quy tắc.")
            for hard_key, val in fixed.items():
                if hard_key in supplied and supplied[hard_key] != val:
                    raise ValueError("Mâu thuẫn dữ kiện " + hard_key)
            if "matches_legal_description" in supplied:
                raise ValueError("Cần xác nhận theo từng scope_id trong scope_matches.")
        conditions = [
            "r.trade_direction IN (?, 'BOTH')",
            "r.known_from<=?",
            "(r.known_to IS NULL OR r.known_to>?)",
        ]
        args = [direction, self.knowledge, self.knowledge]
        if rule_code:
            conditions += ["r.rule_code=?"]
            args += [rule_code]
        if domain:
            conditions += ["r.domain_id=?"]
            args += [domain]
        dates, dd = _window("r", at)
        conditions.append(dates)
        args += dd
        scoped = self.all(
            """SELECT m.*,s.provision_version_id,s.original_expression_vi,s.expression_type,s.verification_status AS scope_status,s.review_note_vi,s.expression_json
    FROM rule_hs_mappings m JOIN scope_expressions s USING(scope_id)
    WHERE record_id=? AND m.effective_from<=? AND (m.effective_to IS NULL OR m.effective_to>?)""",
            hs[0]["record_id"],
            at,
            at,
        )
        grouped = defaultdict(list)
        for m in scoped:
            grouped[m["rule_version_id"]].append(m)
        clauses = []
        if grouped:
            clauses.append("r.rule_version_id IN (" + placeholders(grouped) + ")")
            args += list(grouped)
        if include_general:
            clauses.append("r.commodity_scope='GENERAL_APPLICABILITY'")
        if include_unmapped or scope_matches:
            clauses.append(
                """EXISTS(SELECT 1 FROM rule_scopes l JOIN scope_expressions s ON l.scope_id=s.scope_id WHERE l.rule_version_id=r.rule_version_id AND s.expression_type IN ('DESCRIPTION_ONLY','UNRESOLVED'))"""
            )
        if not clauses:
            clauses.append("0")
        conditions += ["(" + " OR ".join(clauses) + ")"]
        rules = self.all(
            "SELECT r.* FROM regulatory_rules r WHERE "
            + " AND ".join(conditions)
            + " ORDER BY r.domain_id,r.rule_code",
            *args,
        )
        holds = self.changes()
        results = []
        ttl = policy()["stale_hours"] * 3600
        env["unmapped_notice_vi"] = (
            "Có phạm vi theo mô tả hoặc mã chưa có tương quan, rà riêng trước khi kết luận."
        )
        env["unmapped_groups"] = self.all(
            """SELECT DISTINCT r.rule_code,r.domain_id,r.rule_name_vi,r.effective_from,r.effective_to FROM regulatory_rules r JOIN rule_scopes l USING(rule_version_id) JOIN scope_expressions s USING(scope_id)
   WHERE s.expression_type IN ('DESCRIPTION_ONLY','UNRESOLVED') AND r.trade_direction IN (?,'BOTH') AND r.effective_from<=? AND (r.effective_to IS NULL OR r.effective_to>?) AND r.known_from<=? AND (r.known_to IS NULL OR r.known_to>?) AND (? IS NULL OR r.domain_id=?) AND (? IS NULL OR r.rule_code=?) ORDER BY r.rule_code""",
            direction,
            at,
            at,
            self.knowledge,
            self.knowledge,
            domain,
            domain,
            rule_code,
            rule_code,
        )

        for r in rules:
            rv = r["rule_version_id"]
            code = r["rule_code"]
            facts_r = {**facts, **rule_facts.get(code, {}), **fixed}
            scope_set = list(grouped.get(rv, []))
            if r["commodity_scope"] != "GENERAL_APPLICABILITY":
                # A filter by rule never asserts that an unlinked description matches the HS.
                if include_unmapped or scope_matches:
                    extras = self.all(
                        """SELECT s.* FROM scope_expressions s JOIN rule_scopes l USING(scope_id)
                        WHERE l.rule_version_id=? AND s.expression_type IN ('DESCRIPTION_ONLY','UNRESOLVED') ORDER BY s.scope_id""",
                        rv,
                    )
                    scope_set.extend(a for a in extras if include_unmapped or a["scope_id"] in scope_matches)
                if not scope_set:
                    continue
            conditions_by_id = self.all("SELECT * FROM rule_conditions WHERE rule_version_id=?", rv)
            tree = next(
                json.loads(t["condition_json"]) for t in conditions_by_id if t["condition_role"] == "TRIGGER"
            )
            ex = self.all(
                "SELECT e.*,q.condition_json FROM rule_exceptions e JOIN rule_conditions q USING(condition_id) WHERE e.rule_version_id=? ORDER BY exception_id",
                rv,
            )
            exceptions = [json.loads(t["condition_json"]) for t in ex]
            linked = self.all(
                """SELECT m.*,d.name_vi,q.condition_json FROM document_requirements m JOIN document_types d USING(type_code)
   LEFT JOIN rule_conditions q USING(condition_id) WHERE m.rule_version_id=? ORDER BY requirement_id""",
                rv,
            )
            refs = self.all(
                """SELECT x.evidence_role,c.* FROM rule_sources x JOIN citations c USING(provision_version_id)
    WHERE x.rule_version_id=? ORDER BY (x.evidence_role!='PRIMARY'),x.evidence_role,c.source_location""",
                rv,
            )
            if not refs:
                raise ValueError("Rule missing source")
            primary = refs[0]
            blocked = any(
                (kind_, i) in holds
                for kind_, i in [("RULE_VERSION", rv), ("RULE", r["rule_id"]), ("ALL", "*")]
                + [("DOCUMENT", a["document_id"]) for a in refs]
                + [("PROVISION", a["provision_version_id"]) for a in refs]
            )
            for s in scope_set or [None]:
                x = facts_r.copy()
                scope_text = None
                sid = None
                issues = []
                if s:
                    sid = s["scope_id"]
                    expr = json.loads(s["expression_json"])
                    match = scope_matches.get(sid)
                    if match is not None and type(match) != bool:
                        raise ValueError("Giá trị xác nhận phải là boolean.")
                    if s["expression_type"] == "UNRESOLVED":
                        issues.append("UNRESOLVED_SCOPE")
                    if expr.get("required_fact") and x.get(expr["required_fact"]) is False:
                        match = False
                    if expr.get("excluded_by_fact") and x.get(expr["excluded_by_fact"]) is True:
                        match = False
                    x["matches_legal_description"] = match
                    scope_text = self.all(
                        "SELECT * FROM citations WHERE provision_version_id=?", s["provision_version_id"]
                    )[0]
                    if ("PROVISION", s["provision_version_id"]) in holds or (
                        "DOCUMENT",
                        scope_text["document_id"],
                    ) in holds:
                        issues.append("STALE_DEPENDENCY")
                if (
                    blocked
                    or any(typ == "UNBOUNDED_CHANGE" for typ, _ in holds)
                    or ("SCOPE", sid) in holds
                    or ("RULE_HS", rv + "|" + hs[0]["record_id"]) in holds
                    or s
                    and ("MAPPING", s.get("mapping_id")) in holds
                ):
                    issues.append("STALE_DEPENDENCY")
                if any(
                    (moment(self.knowledge) - moment(a["checked_at"])).total_seconds() > ttl
                    for a in refs + ([scope_text] if scope_text else [])
                ):
                    issues.append("STALE_SOURCE")
                if at > env["research_cutoff"]:
                    issues.append("BEYOND_RESEARCH_CUTOFF")
                if primary["document_number"] == "15/2018/NĐ-CP" and at >= "2026-01-26":
                    issues.append("FOOD_TRANSITION")
                if code in ("agro_pre", "agro_post"):
                    issues.append("PARTIAL_REPEAL_REVIEW")
                if r["requirement_type"] == "INVESTIGATION":
                    issues.append("INVESTIGATION_ONLY")
                if s and s.get("scope_status", s["verification_status"]) in (
                    "LAYOUT_REVIEW",
                    "CROSSWALK_REQUIRED",
                    "DESCRIPTION_REVIEW",
                ):
                    issues.append("CHECK_ORIGINAL_SCOPE")
                outcome = trigger_and_exceptions(tree, exceptions, x, checked=True)
                absent = outcome["missing_fields"]
                if "matches_legal_description" in absent:
                    absent[absent.index("matches_legal_description")] = "scope_matches." + str(sid)
                # A logical match of a research candidate never grants approval.
                safety = (
                    REVIEW
                    if issues
                    and (
                        "STALE_DEPENDENCY" in issues or "UNRESOLVED_SCOPE" in issues or "STALE_SOURCE" in issues
                    )
                    else outcome["status"]
                )
                if safety == YES:
                    safety = REVIEW
                result = dict(
                    rule_version_id=rv,
                    rule_id=r["rule_id"],
                    rule_code=code,
                    rule_name_vi=r["rule_name_vi"],
                    domain_id=r["domain_id"],
                    trade_direction=direction,
                    requirement_type=r["requirement_type"],
                    stage=r["business_stage"],
                    action_vi=r["action_vi"],
                    effective_from=s["effective_from"] if s and "effective_from" in s else r["effective_from"],
                    effective_to=s["effective_to"] if s and "effective_to" in s else r["effective_to"],
                    known_from=r["known_from"],
                    scope_id=sid,
                    mapping_id=s.get("mapping_id") if s else None,
                    verification_status=r["verification_status"],
                    evaluation=outcome["status"],
                    status=safety,
                    issues=issues,
                    missing_fields=absent,
                    review_fields=outcome["review_fields"],
                    exception_matches=[ex[i]["description_vi"] for i in outcome["exception_matches"]],
                    citation=_brief(primary.copy()),
                    documents=[],
                    scope_citation=_brief(scope_text) if scope_text else None,
                )
                if with_evidence:
                    result.update(
                        trigger=tree, exceptions=ex, additional_citations=[_brief(v) for v in refs[1:]]
                    )
                for doc in linked:
                    item = doc.copy()
                    tree_d = json.loads(item["condition_json"]) if item.get("condition_json") else None
                    extra = (
                        evaluate(tree_d, x, checked=True)
                        if tree_d
                        else dict(status=YES, missing_fields=[], review_fields=[])
                    )
                    logical = (
                        NO
                        if NO in [outcome["status"], extra["status"]]
                        else REVIEW
                        if REVIEW in [outcome["status"], extra["status"]]
                        else MISSING
                        if MISSING in [outcome["status"], extra["status"]]
                        else YES
                    )
                    item.update(
                        evaluation=logical,
                        status=REVIEW
                        if logical == YES or "STALE_DEPENDENCY" in issues or "UNRESOLVED_SCOPE" in issues
                        else logical,
                        missing_fields=sorted(set(absent + extra["missing_fields"]))
                        if logical == MISSING
                        else [],
                        review_fields=sorted(set(outcome["review_fields"] + extra["review_fields"])),
                        citation=_brief(
                            next(
                                v.copy()
                                for v in refs
                                if v["provision_version_id"] == item["provision_version_id"]
                            )
                        ),
                    )
                    result["documents"].append(item)
                results.append(result)
        # A narrow display filter cannot remove a conflicting rule from the safety check.
        conflicts = control_overlaps(results)
        if (
            not conflicts
            and (rule_code or domain or not include_general)
            and any(control_side(r) for r in results)
        ):
            broader = self.get_regulations_by_hs_code(
                hs_code,
                direction,
                at=at,
                version=version,
                facts=facts,
                rule_facts=rule_facts,
                scope_matches=scope_matches,
                include_general=True,
                with_evidence=False,
            )
            conflicts = broader["conflicts"]
        if conflicts:
            env["conflicts"] = conflicts
            for r in results:
                if control_side(r):
                    r["issues"].append("OVERLAPPING_CONTROLS")
                    r["status"] = REVIEW
                    for document in r["documents"]:
                        if document["evaluation"] != NO:
                            document["status"] = REVIEW
        return dict(
            env,
            hs_code=hs_code,
            trade_direction=direction,
            results=results,
            status=(
                REVIEW
                if any(x["status"] == REVIEW for x in results)
                else MISSING
                if not results or any(x["status"] == MISSING for x in results)
                else NO
            ),
            missing_fields=[] if results else ["regulatory_evidence"],
        )

    def get_applicable_rules(self, hs_code, direction, **kwargs):
        data = self.get_regulations_by_hs_code(hs_code, direction, **kwargs)
        data["results"] = [r for r in data["results"] if r["status"] != NO]
        if not data["results"]:
            data.update(
                status=MISSING, missing_fields=data["missing_fields"] or ["additional_regulatory_evidence"]
            )
        return data

    def get_required_documents(self, hs_code, direction, *, role=None, **kwargs):
        data = self.get_applicable_rules(hs_code, direction, **kwargs)
        data["results"] = [
            dict(
                d,
                source_rule=x["rule_code"],
                mapping_id=x["mapping_id"],
                scope_id=x["scope_id"],
                scope_citation=x["scope_citation"],
                effective_from=x["effective_from"],
                effective_to=x["effective_to"],
                issues=x["issues"],
            )
            for x in data["results"]
            for d in x["documents"]
            if d["status"] != NO and (not role or d["requirement_role"] == role)
        ]
        if not data["results"]:
            data.update(
                status=REVIEW if data["conflicts"] else MISSING,
                missing_fields=data["missing_fields"] or ["document_evidence"],
            )
        return data

    def get_missing_applicability_conditions(self, hs_code, direction, **kwargs):
        data = self.get_applicable_rules(hs_code, direction, **kwargs)
        missing = set(data["missing_fields"])
        for r in data["results"]:
            missing.update(r["missing_fields"])
            for d in r["documents"]:
                missing.update(d["missing_fields"])
        data["missing_fields"] = sorted(missing)
        data["by_rule"] = [
            dict(
                rule_code=x["rule_code"],
                scope_id=x["scope_id"],
                missing_fields=x["missing_fields"],
                document_fields={
                    v["type_code"]: v["missing_fields"] for v in x["documents"] if v["missing_fields"]
                },
                citation=x["citation"],
            )
            for x in data.pop("results")
        ]
        return data
