"""Build a frozen research cut. An unprofiled revision is included only as evidence."""

from normalization.registry import *
from normalization.graph import *
from dataset_io import *
from mapping.evidence import *
from mapping.logic import *
from mapping.extract import *
from connectors.public import same_number
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from parsers.scan import resolved
from connectors.public import ADAPTERS
from urllib.parse import urlsplit


def legal_character(k, d):
    if kind(d["number"]) == "CONSOLIDATION":
        return "CONSOLIDATED_REFERENCE"
    if k in ("QDBCT2948", "QDBCT3334"):
        return "CASE_INVESTIGATION"
    if k == "QDBCT1959":
        return "CASE_MEASURE"
    if k in ("QDBYT988", "QDBCT3352"):
        return "CORRECTION"
    return "NORMATIVE_CANDIDATE"


def status_for(begin, end, at):
    if not begin:
        return "DATE_UNCONFIRMED"
    return "FUTURE" if begin > at else "WINDOW_PASSED" if end and at >= end else "IN_WINDOW_RECHECK"


def document_position(d, at, locked):
    if locked:
        return temporal(d, at)
    start = d.get("effective")
    return start, None, "UNPROFILED_REVIEW"


def allowed_until(*values):
    return min((x for x in values if x), default=None)


def allowed_from(*values):
    return max((x for x in values if x), default=None)


def fields_for(tree):
    return sorted({x["field"] for x in leaves(tree)})


def decision(s):
    return s in ("CANDIDATE", "LAYOUT_REVIEW", "CROSSWALK_REQUIRED", "DESCRIPTION_REVIEW")


def class_rule(r):
    return "MAPPED_OR_LIST" if r.groups else "GENERAL_APPLICABILITY"


def rule_key(r):
    return "VN-R-" + r.code.upper().replace("_", "-")


def compact_id(*parts):
    return digest("|".join(parts))[:20]


class Build:
    def __init__(self, root, at=CUTOFF, work=WORK, docs=None, inv=None):
        self.work = Path(work)
        self.root = Path(root)
        self.at = at
        self.inv = inv or Inventory()
        self.ds = docs if docs is not None else catalog(work)
        self.docs = {slug(d["number"]): d for d in self.ds}
        if len(self.docs) != len(self.ds):
            raise ValueError("Resolve duplicate legal identities before export")
        self.lock = read(CFG / "evidence_lock.json")
        self.ok = {k for k, d in self.docs.items() if self.lock.get(k, {}).get("snapshot") == d["snapshot"]}
        self.reg = registry(work)
        self.sink = Sink(root)
        self.start_time = now()
        self.counts = Counter()
        self.rs = []
        self.gaps = []
        self.versions = {}
        self.provs = {}
        self.needed = defaultdict(set)
        self.domains = defaultdict(set)
        self.events = []
        self.typed = list(resolve_pairs(self.docs, self.ok))
        self.curated_edges = {(where, target) for _, where, target, *kw in self.typed}
        self.impacts = {}
        self.general = defaultdict(set)
        self.rollup = defaultdict(set)
        self.rules = {}
        self.rule_objects = {}
        self.formats = Counter()
        self.rule_docs = defaultdict(set)
        self.by_family = defaultdict(set)
        self.by_group = defaultdict(list)
        self.scope_ids = defaultdict(set)
        self.rule_record = defaultdict(set)
        self.rule_scope = defaultdict(set)
        self.unresolved = defaultdict(set)
        self.time = defaultdict(dict)
        self.crosswalk = Counter()
        self.map_status = Counter()
        self.numbers = {key(d["number"]): k for k, d in self.docs.items()}
        self.types = {}
        self.field_map = defaultdict(set)
        self.conditions = {}
        self.high = set()
        self.all_groups = defaultdict(set)
        self.technical = Counter()
        self.annex_gaps = Counter()
        self.map_counts = Counter()
        self.normalized = {}
        self.raw_hashes = set()
        self.changed_refs = defaultdict(set)
        self.init()

    def add(self, n, **row):
        self.sink.add(n, row)

    def init(self):
        for a, s in AUTH.items():
            self.add("regulatory_authorities", authority_id=a, authority_name_vi=s)
        for s in self.reg:
            self.add("regulatory_sources", **s)
        for s in source_history(self.work, self.reg, self.ds):
            self.add("source_sync_history", **s)
        for code, (label, auth, subject, _) in DOM.items():
            self.add("regulatory_domains", domain_id=code, domain_name_vi=label, scope_vi=subject)
            for a in auth.split():
                self.add("domain_authorities", link_id=uid("DA", code, a), domain_id=code, authority_id=a)
        for x in self.inv.data.values():
            self.add("hs_reference", **{f: x[f] for f in TABLES["hs_reference"].cols})
        for p in attributes():
            self.field_map[p["column_name"]].add(p["attribute_id"])
            self.add("phase1_attributes", **p)
        for r in rules():
            keys = {family for role, family, loc in anchors(r)}
            if not keys <= self.ok:
                self.gaps.append(dict(rule=r.code, unprofiled=sorted(keys - self.ok)))
                continue
            self.rs.append(r)
            for role, family, loc in anchors(r):
                self.needed[family].add(loc)
        for source, where, target, op, desc, dest, _ in self.typed:
            self.needed[source].add(where[1])
            if dest:
                self.needed[target].add(dest[1])

    def verify(self, kind_, identity, typ, result, method, ref, reviewer="LOCAL_DETERMINISTIC"):
        self.add(
            "verification_records",
            verification_id=uid("CHECK", kind_, identity, typ, self.at),
            entity_type=kind_,
            entity_id=identity,
            check_type=typ,
            check_result=result,
            method_vi=method,
            evidence_reference=ref,
            reviewed_at=self.start_time,
            reviewer=reviewer,
            verification_scope="TECHNICAL_ONLY",
        )
        self.technical[typ + "_" + result] += 1

    def law(self, k, d):
        if not same_number(d["title"], d["number"]):
            raise ValueError("Identity conflict " + d["number"])
        vid = ver(d)
        did = d["document_id"]
        first = docid(d["number"])
        if did != first:
            raise ValueError(did)
        self.add(
            "legal_documents",
            document_id=did,
            document_number=d["number"],
            issuing_authority_id=authority(d["number"]),
            document_type=kind(d["number"]),
            legal_character=legal_character(k, d),
        )
        start, end, st = document_position(d, self.at, k in self.ok)
        known = snapshot_time(d)
        self.versions[k] = (start, end, known, st)
        base_domains = domains(d["number"])
        for dom in base_domains:
            self.domains[k].add(dom)
        prim = {i for i, _ in primary(d)}
        scan_gaps = 0
        for i, a in enumerate(d["assets"], 1):
            raw = self.work / "raw" / a["file"]
            if not raw.is_file() or filehash(raw) != a["sha256"] or a["bytes"] != raw.stat().st_size:
                raise ValueError("Corrupt source " + k)
            self.raw_hashes.add(a["sha256"])
            if i in prim:
                rec, cached = resolved(a, self.work)
                scans = sum(1 for b in rec["blocks"] if b["kind"] == "SCAN")
                scan_gaps += scans
                self.counts["pdf_pages"] += rec["pages"] or 0
                self.counts["ocr_pages"] += rec.get("ocr_pages", 0)
                self.formats[a["kind"]] += 1
                self.counts["input_blocks"] += len(rec["blocks"])
                self.counts["derived_grid_rows"] += sum(
                    1 for b in rec["blocks"] if b.get("grid") or b.get("computed_row")
                )
                self.counts["derived_captions"] += sum(1 for b in rec["blocks"] if b.get("computed"))
            else:
                rec = {}
                scans = 0
            self.add(
                "source_assets",
                asset_id=asset_id(d, a, i),
                document_version_id=vid,
                ordinal=i,
                file_name=a["name"],
                direct_url=a["url"],
                resolved_url=a["final_url"],
                file_type=a["kind"],
                file_bytes=a["bytes"],
                sha256=a["sha256"],
                http_status=a["check_status"],
                http_etag=a.get("etag"),
                last_modified=a.get("last_modified"),
                retrieved_at=a["retrieved_at"],
                checked_at=a["checked_at"],
                is_primary=i in prim,
                source_pages=rec.get("pages") or None,
                ocr_pages=rec.get("ocr_pages", 0),
                scan_gaps=scans,
            )
        self.counts["scan_gaps"] += scan_gaps
        text_hash = hashlib.sha256()
        prefix = []
        ref_ids = set()
        n = 0
        for p in stream(d, self.work):
            n += 1
            pid = p["provision_version_id"]
            loc = p["source_location"]
            if n < 20:
                prefix.append(p["normalized_text_vi"])
            text_hash.update(p["content_hash"].encode())
            if loc in self.needed[k]:
                if (k, loc) in self.provs:
                    raise ValueError("Duplicate address " + loc)
                self.provs[k, loc] = pid
            self.add("legal_provisions", **p)
            if p["verification_status"] != "PARSED":
                self.counts[p["verification_status"]] += 1
            if p["provision_type"] == "ARTICLE":
                self.counts["article_nodes"] += 1
            if p["provision_type"] == "TABLE_ROW":
                self.counts["table_nodes"] += 1
            if p["provision_type"] == "APPENDIX":
                self.counts["appendix_nodes"] += 1
            if k == "ND24.26" and k in self.ok:
                for row in cas_rows(p):
                    if not row["checksum_valid"]:
                        self.counts["cas_errors"] += 1
                    self.add("chemical_identifiers", **row)
            for marker in ("TRANSITION", "EFFECT"):
                if marker in (p["signals"] or ""):
                    self.add(
                        "legal_time_markers",
                        marker_id=uid("DATE", pid, marker),
                        provision_version_id=pid,
                        marker_type=marker,
                        effective_from=None,
                        effective_to=None,
                        scope_vi="Rà soát toàn đoạn và nội dung viện dẫn. Không gán ngày chung cho ngoại lệ.",
                        verification_status="TEXT_SIGNAL",
                    )
            if "/" in p["normalized_text_vi"]:
                for m in IDENTIFIER.finditer(p["normalized_text_vi"]):
                    target = self.numbers.get(key(m[0]))
                    if (
                        target
                        and target != k
                        and (pid, target) not in ref_ids
                        and ((k, loc), target) not in self.curated_edges
                    ):
                        ref_ids.add((pid, target))
                        self.edge(
                            k,
                            pid,
                            target,
                            "REFERENCES",
                            "Số hiệu được nêu trong đoạn. Kiểm tra ngữ cảnh trước khi dùng.",
                            None,
                            None,
                            False,
                        )
        if not n:
            raise ValueError("No evidence nodes " + k)
        missing = self.needed[k] - {a for f, a in self.provs if f == k}
        if missing:
            raise ValueError((k, missing))
        self.normalized[k] = text_hash.hexdigest()
        identity = key(d["number"]) in key(" ".join(prefix))
        manual = not identity and k in VISUAL and k in self.ok
        outcome = "PASS" if identity or manual else "REVIEW"
        self.verify(
            "DOCUMENT_VERSION",
            vid,
            "IDENTITY",
            outcome,
            "Đối chiếu số hiệu trang nguồn với ảnh trang 1 của đúng bản gốc đã khóa."
            if manual
            else "So số hiệu cấu hình với trang nguồn và 19 đoạn đầu tệp.",
            d["url"],
            "LOCAL_PAGE_INSPECTION" if manual else "LOCAL_DETERMINISTIC",
        )
        self.verify(
            "DOCUMENT_VERSION",
            vid,
            "FILE_INTEGRITY",
            "PASS",
            "Đọc lại tệp, tính SHA-256 và kích thước, đối chiếu biên nhận.",
            d["snapshot"],
        )
        self.verify(
            "DOCUMENT_VERSION",
            vid,
            "TEMPORAL_METADATA",
            "REVIEW" if not start else "RECORDED",
            note(k, d),
            d["url"],
        )
        self.add(
            "legal_document_versions",
            document_version_id=vid,
            document_id=did,
            source_id=d["source_id"],
            title_vi=d["title"],
            source_url=d["url"],
            signed_on=d.get("signed"),
            published_on=d.get("published"),
            reported_start=d.get("effective"),
            effective_from=start,
            effective_to=end,
            temporal_status=st,
            temporal_note_vi=note(k, d)
            if k in self.ok
            else "Cần đối chiếu phiên bản mới trước khi kế thừa diễn giải.",
            publication_details_json=jsonstr(d.get("volumes", [])),
            metadata_hash=d["semantic_hash"],
            raw_page_hash=d["page"]["sha256"],
            snapshot_hash=d["snapshot"],
            normalized_hash=self.normalized[k],
            known_from=known,
            known_to=None,
            checked_at=d["page"]["checked_at"],
            parser_version=parser_version(d["assets"]) + " / " + STRUCTURE,
            acquisition_status="PARTIAL" if scan_gaps else "ACQUIRED",
            rights_class="INTERNAL_ONLY",
            verification_status="IDENTITY_CHECKED" if outcome == "PASS" else "IDENTITY_REVIEW",
        )
        self.event(k, "BASELINE_OBSERVED", None, None, start)

    def edge(self, k, pid, other, typ, note_, target_pid, end, curated):
        src = self.docs[k]
        dst = self.docs[other]
        eid = uid("EDGE", pid, dst["document_id"], typ)
        start = self.versions[k][0] if curated else None
        self.add(
            "legal_relationships",
            relationship_id=eid,
            source_version_id=ver(src),
            evidence_id=pid,
            target_document_id=dst["document_id"],
            target_provision_version_id=target_pid,
            relationship_type=typ,
            relationship_level="PROVISION" if target_pid else "DOCUMENT",
            scope_vi=note_,
            effective_from=start,
            effective_to=end,
            verification_status="EVIDENCE_LINKED" if curated else "CITATION_CANDIDATE",
        )
        if curated and typ != "REFERENCES":
            self.event(k, typ, other, [pid] + ([target_pid] if target_pid else []), start)
            self.add(
                "legal_time_markers",
                marker_id=uid("DATE", pid, typ),
                provision_version_id=pid,
                marker_type=typ,
                effective_from=start,
                effective_to=end,
                scope_vi=note_,
                verification_status="EVIDENCE_LINKED",
            )

    def event(self, k, op, target, where, start):
        d = self.docs[k]
        vid = ver(d)
        event = uid("EV", vid, op, target, where)
        self.add(
            "regulatory_change_events",
            change_event_id=event,
            document_id=d["document_id"],
            previous_version_id=None,
            new_version_id=vid,
            target_document_id=self.docs[target]["document_id"] if target else None,
            change_type=op,
            old_reference=None,
            new_reference=where[0] if where else d["snapshot"],
            affected_provisions_json=jsonstr(where or []),
            effective_from=start,
            detected_at=snapshot_time(d),
            interpretation_status="PENDING_VERIFICATION" if target else "OBSERVATION_ONLY",
            review_priority="HIGH" if target else "NORMAL",
            evidence_url=d["url"],
        )
        if target:
            self.events.append((event, k, target, where, op, start))

    def scopes(self):
        self.cache_stats = Counter()
        self.scoperows = []
        signature = digest(
            jsonstr(
                [
                    filehash(PHASE2A),
                    filehash(BASE / "mapping/extract.py"),
                    filehash(BASE / "mapping/hs.py"),
                    STRUCTURE,
                ]
            )
        )
        for k, d in self.docs.items():
            if k not in self.ok:
                continue
            file = (
                self.work
                / "interim/scopes"
                / (uid("RUN", signature, struct_path(d, self.work).name) + ".jsonl.gz")
            )
            if not file.exists():
                self.cache_stats["parsed"] += 1
                file.parent.mkdir(exist_ok=True, parents=True)
                tmp = file.with_suffix(".part" + str(os.getpid()))
                with gzip.open(tmp, "wt", encoding="utf8", compresslevel=2) as f:
                    for scope, codes in extract(d, self.inv, self.work, self.lock):
                        f.write(jsonstr([scope, codes]) + "\n")
                tmp.replace(file)
            else:
                self.cache_stats["reused"] += 1
            with gzip.open(file, "rt", encoding="utf8") as f:
                for line in f:
                    s, codes = json.loads(line)
                    self.add("scope_expressions", **s)
                    sid = s["scope_id"]
                    g = s["group_code"]
                    spec = json.loads(s["expression_json"])
                    self.all_groups[g].add(k)
                    if self.inv.expand(spec) != codes:
                        raise ValueError("Changed hierarchy " + sid)
                    self.scoperows.append(
                        (
                            k,
                            sid,
                            g,
                            s["expression_type"],
                            s["verification_status"],
                            spec["codes"],
                            codes,
                            spec.get("required_fact") or spec.get("excluded_by_fact"),
                        )
                    )
                    self.scope_ids[g].add(sid)
                    if s["verification_status"] not in ("CANDIDATE", "GROUP_ONLY"):
                        self.annex_gaps[g] += 1
                    bad = spec["original_codes"] if s["expansion_basis"] == "LEGACY" else spec["unmatched"]
                    for original in sorted(set(bad)):
                        self.crosswalk[k] += 1
                        self.add(
                            "hs_code_crosswalks",
                            crosswalk_id=uid("XW", sid, original),
                            scope_id=sid,
                            source_version=s["referenced_nomenclature"],
                            source_code=original,
                            target_version=NOM,
                            record_id=None,
                            correspondence_type="UNRESOLVED",
                            evidence_url=d["url"],
                            verification_status="REQUIRES_EXPERT_REVIEW",
                            notes_vi="Chưa có tương quan cấp quốc gia đủ tin cậy. "
                            + (
                                "Có tiền tố tương ứng, chưa chứng minh đồng nhất."
                                if original in self.inv.prefix
                                else "Kiểm tra mã, phiên bản, bản in và đính chính."
                            ),
                        )

    def condition(self, rid, role, tree):
        check(tree)
        cid = uid("COND", rid, role, tree)
        if cid not in self.conditions:
            self.conditions[cid] = tree
            self.add(
                "rule_conditions",
                condition_id=cid,
                rule_version_id=rid,
                condition_role=role,
                schema_version="1.0.0",
                condition_json=jsonstr(tree),
                fields_json=jsonstr(fields_for(tree)),
            )
        return cid

    def rule(self, r):
        locs = anchors(r)
        srcs = {k for _, k, _ in locs}
        for g in r.groups:
            if not self.all_groups.get(g):
                self.gaps.append(dict(rule=r.code, missing_scope=g))
                return
            srcs.update(self.all_groups[g])
        primary_doc = self.docs[r.family]
        start, end, known, st = self.versions[r.family]
        begin = allowed_from(start, r.start)
        finish = allowed_until(end, r.end)
        if finish and begin and begin >= finish:
            raise ValueError("Empty legal interval " + r.code)
        # Date of knowledge includes all source assets, even for retrospective law.
        learned = max(self.versions[k][2] for k in srcs)
        key_ = rule_key(r)
        fingerprint = digest(
            jsonstr([asdict(r), STRUCTURE, sorted(ver(self.docs[k]) for k in srcs), begin, finish])
        )
        rid = uid("RV", key_, fingerprint)
        self.rule_objects[rid] = r
        self.rules[rid] = dict(
            rule_version_id=rid,
            rule_id=key_,
            rule_code=r.code,
            rule_name_vi=r.name,
            domain_id=r.domain,
            authority_id=r.authority or authority(primary_doc["number"]),
            trade_direction=r.direction,
            commodity_scope=class_rule(r),
            requirement_type=r.typ,
            action_vi=r.action,
            business_stage=r.stage,
            effective_from=begin,
            effective_to=finish,
            temporal_status=st
            if st in ("TRANSITION_RECHECK", "SUSPENDED_RECHECK")
            else status_for(begin, finish, self.at),
            known_from=learned,
            known_to=None,
            rule_hash=fingerprint,
            verification_status="PENDING_VERIFICATION",
        )
        self.add("regulatory_rules", **self.rules[rid])
        self.condition(rid, "TRIGGER", r.when)
        all_fields = {f for _, tree in expressions(r) for f in fields_for(tree)}
        for col in sorted(affected_fields(r, all_fields)):
            for aid in sorted(self.field_map[col]):
                self.add(
                    "rule_attribute_links",
                    link_id=uid("ATTR", rid, aid),
                    rule_version_id=rid,
                    attribute_id=aid,
                    reason_vi="Dữ kiện có thể cần tra lại khi điều kiện hoặc bằng chứng thay đổi. Không tự sửa dữ liệu khai báo.",
                )
        for k in srcs:
            self.by_family[k].add(rid)
        self.domains[r.family].add(r.domain)
        for role, k, loc in locs:
            pid = self.provs[k, loc]
            self.add(
                "rule_sources",
                link_id=uid("REF", rid, pid, role),
                rule_version_id=rid,
                provision_version_id=pid,
                evidence_role=role,
            )
            self.changed_refs[pid].add(rid)
        for label, tree, anchor in r.exceptions:
            cid = self.condition(rid, "EXCEPTION", tree)
            pid = self.provs[address(r.family, anchor)]
            self.add(
                "rule_exceptions",
                exception_id=uid("EXC", rid, cid, pid),
                rule_version_id=rid,
                condition_id=cid,
                provision_version_id=pid,
                description_vi=label,
                verification_status="PENDING_VERIFICATION",
            )
        for x in r.documents:
            data = x.copy()
            code = data["type_code"]
            label = data.pop("name_vi")
            if self.types.setdefault(code, label) != label:
                raise ValueError("Document label conflict " + code)
            base = self.provs[address(r.family, data.pop("anchor"))]
            condition = data.pop("condition")
            cid = self.condition(rid, "DOCUMENT", condition) if condition else None
            req = uid("REQ", rid, code, base)
            self.rule_docs[rid].add(req)
            self.add(
                "document_requirements",
                requirement_id=req,
                rule_version_id=rid,
                provision_version_id=base,
                condition_id=cid,
                verification_status="PENDING_VERIFICATION",
                **data,
            )
        self.unresolved[rid] = all_fields - {
            "trade_direction",
            "hs_code",
            "hs_nomenclature_version",
            "declaration_date",
        }
        for g in r.groups:
            self.by_group[g].append(rid)
        if not r.groups and valid_on(self.at, begin, finish):
            for direction in directions(r.direction):
                self.general[r.domain, direction].add(rid)
        self.verify(
            "RULE_VERSION",
            rid,
            "SOURCE_ADDRESS",
            "PASS",
            "Phân giải địa chỉ nguồn chính, căn cứ bổ sung, từng tài liệu, ngoại lệ và cây điều kiện đã kiểm tra lược đồ.",
            self.provs[address(r.family, r.anchor)],
        )

    def mappings(self):
        for k, sid, g, typ, state, original, codes, extra in self.scoperows:
            for rid in self.by_group[g]:
                r = self.rules[rid]
                begin, end, *_ = self.versions[k]
                self.add("rule_scopes", link_id=uid("RS", rid, sid), rule_version_id=rid, scope_id=sid)
                if extra:
                    self.unresolved[rid].add(extra)
                self.rule_scope[rid].add(sid)
                for c in codes:
                    x = self.inv.data[c]
                    # A transition can explicitly retain an annex from an earlier instrument.
                    start = allowed_from(r["effective_from"], begin, iso(x["effective_from"]))
                    finish = allowed_until(
                        r["effective_to"],
                        end if r["requirement_type"] != "TRANSITION" else None,
                        iso(x["effective_to"]),
                    )
                    if not start or finish and start >= finish:
                        raise ValueError("Invalid scope interval " + g)
                    mt = (
                        "DESCRIPTION_MATCH"
                        if typ == "DESCRIPTION_MATCH"
                        else "HIERARCHY_EXPANSION"
                        if c not in original
                        else typ
                    )
                    status = "REQUIRES_EXPERT_REVIEW" if state != "CANDIDATE" else "CANDIDATE"
                    self.add(
                        "rule_hs_mappings",
                        mapping_id=uid("M", rid, sid, x["record_id"]),
                        rule_version_id=rid,
                        scope_id=sid,
                        record_id=x["record_id"],
                        mapping_type=mt,
                        effective_from=start,
                        effective_to=finish,
                        last_verified=None,
                        verification_status=status,
                    )
                    self.map_status[mt] += 1
                    self.rule_record[rid].add(c)
                    if valid_on(self.at, start, finish):
                        self.map_counts[g] += 1
                        if state != "CANDIDATE":
                            self.high.add(rid)
                        for dr in directions(r["trade_direction"]):
                            self.rollup[c, r["domain_id"], dr].add(rid)

        self.scoperows.clear()

    def history_impacts(self):
        for ev, source, target, where, op, start in self.events:
            affected = (
                self.changed_refs[where[1]] if len(where) > 1 else self.by_family[target]
            ) | self.changed_refs[where[0]]
            affected = set(affected)
            if len(where) > 1 and not self.changed_refs[where[1]]:
                affected.update(self.by_family[target])
            links = {("DOCUMENT", self.docs[target]["document_id"])}
            links.update(("PROVISION", p) for p in where)
            if len(where) > 1:
                links.update(("PROVISION", p) for p in where[1:])
            for rid in affected:
                links.add(("RULE_VERSION", rid))
                links.update(("DOCUMENT_REQUIREMENT", v) for v in self.rule_docs[rid])
                links.update(("HS_HEADING", c[:4]) for c in self.rule_record[rid])
            for kind_, ident in sorted(links):
                self.add(
                    "regulatory_update_impacts",
                    impact_id=uid("IM", ev, kind_, ident),
                    change_event_id=ev,
                    entity_type=kind_,
                    entity_id=ident,
                    previous_state="BASELINE_REVIEW",
                    proposed_state="REASSESS",
                    severity="HIGH" if kind_ != "HS_HEADING" else "MEDIUM",
                    action_vi="Kiểm tra phạm vi "
                    + op
                    + " cùng điều khoản chuyển tiếp. Nhóm HS là chỉ mục để truy ngược mã qua quy tắc.",
                    effective_from=start,
                    verification_status="PENDING_VERIFICATION",
                )

    def core(self):
        for k, d in self.docs.items():
            self.law(k, d)
        for k, w, t, o, desc, dest, end in self.typed:
            self.edge(k, self.provs[w], t, o, desc, self.provs[dest] if dest else None, end, True)
        self.scopes()
        for rule in self.rs:
            self.rule(rule)
        for k, doms in self.domains.items():
            for dom in sorted(doms):
                self.add(
                    "document_domains",
                    link_id=uid("DD", ver(self.docs[k]), dom),
                    document_version_id=ver(self.docs[k]),
                    domain_id=dom,
                )
        for code, label in sorted(self.types.items()):
            self.add("document_types", type_code=code, name_vi=label)
        self.mappings()
        self.history_impacts()
        self.counts["unassigned_groups"] = len(set(self.all_groups) - set(self.by_group))
        return self


def directions(key):
    return ("IMPORT", "EXPORT") if key == "BOTH" else (key,)
