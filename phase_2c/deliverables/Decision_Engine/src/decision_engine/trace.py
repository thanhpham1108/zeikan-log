"""Per-call facts, evidence, missing information, and Vietnamese explanations."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from .codec import digest
from .conditions import MISSING, normalize
from .models import Absent, Case, Issue, RuleResult, TraceFact


def plain(x):
    if x is MISSING:
        return None
    if isinstance(x, BaseModel):
        return x.model_dump(mode="json", exclude_unset=True)
    if isinstance(x, Decimal):
        return format(x, "f")
    if isinstance(x, (date, datetime)):
        return x.isoformat()
    return x


def state(v):
    if v is MISSING:
        return "MISSING"
    if v is None:
        return "NULL"
    if isinstance(v, Absent):
        return v.state
    if isinstance(v, str) and not v.strip():
        return "EMPTY"
    return "VALUE"


def yes(b):
    return "YES" if b else "NO"


def attr_id(num):
    if isinstance(num, int):
        return f"ATTR-{num:04d}"
    return num


def raw_field(obj, k):
    return getattr(obj, k) if obj is not None and k in obj.model_fields_set else MISSING


def path_item(i):
    return "items[" + i.item_id + "]"


class Run:
    def __init__(self, case: Case, snapshot, events=()):
        self.case = case
        self.s = snapshot
        self.events = events
        self.day = case.legal_effective_date
        self.facts = {}
        self.path_by_id = {}
        self.rules = []
        self.docs = []
        self.calcs = []
        self.conflicts = []
        self.review = []
        self.warnings = []
        self.exempt = []
        self.refs = set()
        self.missing = set()
        self.keys = set()
        self.blocked = False
        self.items = {r.item_id: r for r in case.items}
        self.hs = {}
        self.evaluations = 0
        self.ref_hits = 0
        self.ref_misses = 0
        self.seen_codes = set()
        self.impacted = set()
        self.touched = set()
        self.scope_info = {}
        self.row_status = {}
        self.regulatory_rows = 0
        self.found = set()
        self.issues = set()
        self.dirty = set()
        self.input_refs = set()
        self.assessment = defaultdict(set)
        self.cost_failures = set()
        self.link_errors = set()
        self.version_issues = set()
        self.knowledge_gap = bool(case.knowledge_at and case.knowledge_at < snapshot.known_at)
        self.clock_relevant = (
            case.evaluation_date > snapshot.cutoff
            or bool(self.day and self.day > snapshot.cutoff)
            or self.knowledge_gap
        )
        self.incomplete_docs = set()
        self.disputed = set()
        self.rule_effects = {}

    def fact(self, path, v=MISSING, attribute=None, *, normalized=MISSING, source=None):
        if path in self.facts:
            return self.facts[path]
        meta = self.case.provenance.get(path)
        mark = state(v)
        if normalized is MISSING:
            normalized = normalize(v)
        ident = attr_id(attribute)
        if meta and meta.attribute_id:
            if meta.attribute_id not in self.s.attrs or (ident and ident != meta.attribute_id):
                raise ValueError("Mã thuộc tính sai cho " + path)
            if not ident:
                raise ValueError("Không gắn chỉ tiêu Phase 1 tùy ý cho " + path)
        if meta and meta.status == "DISPUTED":
            mark = "DISPUTED"
            self.disputed.add(path)
            self.conflict(
                "CONFLICT-FACT", None, "Nguồn của dữ kiện đang có tranh chấp.", [path], scope=path
            )
        fid = meta.fact_id if meta and meta.fact_id else "F-" + digest(path)[:18]
        if fid in self.path_by_id and self.path_by_id[fid] != path:
            raise ValueError("Trùng mã sự kiện " + fid)
        self.path_by_id[fid] = path
        original = meta.original_value if meta and "original_value" in meta.model_fields_set else v
        fact = TraceFact(
            fact_id=fid,
            path=path,
            attribute_id=ident,
            original_value=plain(original),
            normalized_value=plain(normalized) if mark == "VALUE" else None,
            state=mark,
            source=meta.source if meta else (source or "STRUCTURED_INPUT"),
            verification_status=meta.status
            if meta
            else "SYNTHETIC"
            if self.case.mode == "SYNTHETIC"
            else "DECLARED",
            timestamp=plain(meta.timestamp) if meta else None,
        )
        self.facts[path] = fact
        return fact

    def field(self, obj, k, prefix="", attribute=None, **opts):
        return self.fact(prefix + k, raw_field(obj, k), attribute, **opts)

    def warn(self, msg):
        if msg not in self.warnings:
            self.warnings.append(msg)

    def queue(self, code, item, msg, refs=(), scope=None, severity="HIGH"):
        ix = (code, item, scope, msg)
        if ix in self.issues:
            return
        self.issues.add(ix)
        self.review.append(
            Issue(
                code=code,
                item_id=item,
                message_vi=msg,
                references=list(refs),
                scope=scope,
                severity=severity,
            )
        )

    def conflict(self, key, item, msg, refs=(), *, scope=None, block=False):
        ix = ("!", key, item, scope, msg, tuple(refs))
        if ix in self.issues:
            return
        self.issues.add(ix)
        self.conflicts.append(
            Issue(code=key, item_id=item, message_vi=msg, references=list(refs), scope=scope)
        )
        self.queue(key, item, msg, refs, scope)
        if key in self.s.registry.versions:
            self.check(
                key,
                item,
                "CONFLICTING_EVIDENCE",
                msg,
                action="BLOCK" if block else "HUMAN_REVIEW",
                scope=scope,
                details={"conflicting_inputs": list(refs)},
            )

    def add_result(self, r):
        self.rules.append(r)
        self.touched.add(r.rule_id)
        self.refs.update(r.evidence_ids)
        self.missing.update(r.missing)
        if r.action == "BLOCK":
            if r.verification_status != "VERIFIED":
                raise ValueError("Ứng viên không được chặn")
            self.blocked = True
        if r.item_id:
            self.assessment[r.item_id].add(r.action)

    def check(
        self,
        key,
        item,
        outcome,
        msg=None,
        *,
        facts=(),
        miss=(),
        action=None,
        scope=None,
        details=None,
        applicable="APPLICABLE",
        internal=False,
    ):
        r = self.s.registry.get(key)
        if action is None:
            if outcome in ("PASS", "NOT_EVALUATED"):
                action = "CONTINUE"
            elif outcome == "INSUFFICIENT_INFORMATION":
                action = self.s.decide(
                    "DT-STAGE",
                    stage=self.case.stage,
                    required=yes(r.rule_type == "MANDATORY" or key == "VAL-HS"),
                )
            else:
                action = r.action
        if action == "BLOCK" and self.case.stage != "PRE_SUBMISSION" and not internal:
            action = "WARNING"
        if r.verification_status != "VERIFIED" and outcome == "PASS":
            outcome = "NOT_EVALUATED"
            action = "HUMAN_REVIEW"
        if not msg:
            msg = (
                "Đạt kiểm tra nội bộ về " + r.name_vi.lower() + "."
                if outcome == "PASS"
                else r.error_vi
            )
        if action == "HUMAN_REVIEW":
            self.queue(key, item, msg, r.legal_reference_ids, scope)
        if action == "WARNING":
            self.warn((item + " · " if item else "") + msg)
        self.evaluations += 1
        references = [
            k for k in r.legal_reference_ids if not self.day or self.s.in_period(k, self.day)
        ]
        self.add_result(
            RuleResult(
                rule_id=key,
                rule_version=r.rule_version,
                name_vi=r.name_vi,
                scope=scope or r.business_scope,
                item_id=item,
                applicability=applicable,
                validation=outcome,
                action=action,
                severity=r.severity,
                verification_status=r.verification_status,
                conditions=details or r.validation_conditions or {"check": key},
                fact_ids=[f.fact_id for f in facts],
                missing=sorted(set(miss)),
                evidence_ids=references,
                source_urls=list(dict.fromkeys(self.s.evidence[k]["url"] for k in references)),
                explanation_vi=msg,
            )
        )

    def test(self, key, item, ok, **kwargs):
        self.check(key, item, "PASS" if ok else "FAIL", **kwargs)

    def require(self, key, item, refs, *, scope=None):
        absent = [f.path for f in refs if f.state != "VALUE"]
        if absent:
            self.check(key, item, "INSUFFICIENT_INFORMATION", facts=refs, miss=absent, scope=scope)
            return False
        return True

    def look(self, code, ver):
        key = (code, ver)
        if key in self.seen_codes:
            self.ref_hits += 1
        else:
            self.ref_misses += 1
            self.seen_codes.add(key)
        if key not in self.row_status:
            self.row_status[key] = self.s.lookup(code, ver, self.day)
        return self.row_status[key]

    def effective_date(self):
        return str(self.day) if self.day else None

    def update_issue(self, r, item, maps):
        from .updates import matching

        hit = matching(self.events, self.day, r, item, maps, self.s)
        if hit:
            self.impacted.update(e.event_id for e in hit)
            return [e.event_id for e in hit]
        return []
