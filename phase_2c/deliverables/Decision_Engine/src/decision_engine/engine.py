"""Evaluate a case on one snapshot. Only the orchestrator changes versions."""

from __future__ import annotations

from collections import OrderedDict, defaultdict
from pathlib import Path
from threading import RLock

from . import __version__
from .applicability import regulations
from .archive import Archive
from .calculations import Calculator
from .codec import IntegrityError, digest, sha_file
from .documents import index_documents, shipment_checklist
from .models import Case, Decision
from .repository import Snapshot, hs_key
from .trace import Run, yes
from .updates import Update, affects, touches_input
from .validation import validate


def raw(obj):
    return obj.model_dump(mode="json", exclude_unset=True)


def release_hash():
    return digest({p.name: sha_file(p) for p in Path(__file__).parent.glob("*.py")})


def evaluate(case, s, events, build):
    if s.fixture and case.mode != "SYNTHETIC":
        raise ValueError("Kho giả lập chỉ nhận hồ sơ SYNTHETIC")
    r = Run(case, s, events)
    validate(r)
    index_documents(r)
    if r.clock_relevant:
        r.version_issues.add("TEMPORAL_GAP")
        r.queue(
            "TEMPORAL_GAP",
            None,
            "Mốc tri thức có trước bản lưu hoặc ngày yêu cầu vượt ngày chốt. Tra lại nguồn trước khi sử dụng.",
        )
        r.warn("Mốc nghiên cứu " + str(s.cutoff) + ". Cần xác minh lại hiệu lực.")
    if case.domains:
        r.warn("Tra cứu giới hạn theo lĩnh vực. Giữ thêm cảnh báo cấm và giấy phép liên quan.")
    if case.mode == "SYNTHETIC":
        r.warn("Dữ liệu giả lập chỉ để kiểm thử.")
    regulations(r)
    for event in events:
        if (
            event.full_release
            or event.hs_prefixes
            or set(event.provision_ids)
            & (r.refs | {v for f in s.formulas.values() for v in f["references"]})
            or set(event.rule_ids) & (r.touched | set(s.formulas))
        ):
            r.impacted.add(event.event_id)
    active = [x for x in events if x.event_id in r.impacted]
    if active:
        r.queue(
            "VERSION_CHECK",
            None,
            "Có thay đổi liên quan. Xác minh lại căn cứ và kỳ áp dụng.",
            sorted(r.impacted),
        )
        r.warn("Bản tham chiếu đang được xem xét. Không tái sử dụng quyết định trước cập nhật.")
    Calculator(r).execute()
    stage = (
        r.field(case, "stage", normalized=case.stage)
        if "stage" in case.model_fields_set
        else r.fact("stage", case.stage, source="DEFAULT_DRAFT")
    )
    r.check(
        "WORK-REVIEW",
        None,
        "FAIL" if r.blocked else "NOT_EVALUATED",
        "Có lỗi dữ liệu cản chuyển bước nội bộ."
        if r.blocked
        else "Kiểm soát theo giai đoạn " + case.stage + ". Chưa cấp phép gửi tờ khai.",
        action="BLOCK" if r.blocked else "CONTINUE",
        facts=[stage],
    )
    r.check(
        "WORK-COVERAGE",
        None,
        "NOT_EVALUATED",
        "Bản nghiên cứu chưa được phê duyệt pháp lý. Cần đối chiếu trước khi dùng cho tờ khai thực.",
        action="HUMAN_REVIEW",
    )
    if not case.items or not r.day or not case.trade:
        coverage = "INSUFFICIENT_INFORMATION"
    elif r.conflicts:
        coverage = "CONFLICTING_EVIDENCE"
    elif not r.regulatory_rows or (
        case.domains and not any(k in s.domains and k != "OTHER" for k in case.domains)
    ):
        coverage = "NOT_RESEARCHED"
    else:
        coverage = "PARTIAL"
    missing_docs = sorted(
        {d.requirement_id + "@" + d.item_id for d in r.docs if d.status == "MISSING"}
    )
    overall = s.decide(
        "DT-WORKFLOW",
        blocked=yes(r.blocked),
        conflict=yes(r.conflicts),
        missing=yes(r.missing or missing_docs),
    )
    verified = set()
    candidates = set()
    by_item = defaultdict(list)
    for result in r.rules:
        key = result.rule_id + "@" + result.rule_version
        if result.verification_status == "VERIFIED":
            verified.add(key)
        else:
            candidates.add(key)
        if result.item_id:
            by_item[result.item_id].append(result)
    items = []
    for it in case.items:
        i = it.item_id
        entry = r.hs.get(i)
        rows = by_item[i]
        items.append(
            dict(
                item_id=i,
                hs_code=hs_key(it.hs_code),
                reference=s.hs_view(entry),
                application_actions=sorted(r.assessment[i]),
                rules_evaluated=len(rows),
                candidate_matches=[
                    x.rule_id
                    for x in rows
                    if x.applicability == "APPLICABLE" and "source_version" in x.conditions
                ],
                missing_attributes=sorted({m for row in rows for m in row.missing}),
                unmapped_rules=r.scope_info.get(i, []),
                requires_review=True,
            )
        )
    versions = {
        **s.versions,
        "code": build,
        "event_set": digest(active),
        "input_references": {v.ref_id: v.version for v in case.fx_rates + case.tariffs},
    }
    input_hash = digest(raw(case))
    key = "DEC-" + digest([__version__, input_hash, versions])
    note = f"{len(items)} dòng hàng, {r.regulatory_rows} lượt xét quy tắc pháp lý, {len(missing_docs)} liên kết chứng từ còn thiếu, {len(r.missing)} dữ kiện hoặc kết quả cần bổ sung. "
    if r.blocked:
        note += "Chặn chuyển bước nội bộ. "
    if r.conflicts:
        note += f"Cần xử lý {len(r.conflicts)} xung đột. "
    note += "Kết quả hỗ trợ nghiệp vụ, chưa xác nhận đủ điều kiện thông quan."
    for path, meta in sorted(case.provenance.items()):
        if path not in r.facts:
            r.queue(
                "UNBOUND_PROVENANCE",
                None,
                "Nguồn khai thêm chưa gắn được vào dữ kiện chuẩn.",
                [path],
                scope=path,
            )
    audit = dict(
        input_sha256=input_hash,
        events=[raw(x) for x in active],
        regulatory_evaluations=r.regulatory_rows,
        conditions_evaluated=r.evaluations,
        lookup_hits=r.ref_hits,
        lookup_misses=r.ref_misses,
        blocked=r.blocked,
        scope_versions=sorted(
            {
                x.conditions.get("source_version")
                for x in r.rules
                if x.conditions.get("source_version")
            }
        ),
        knowledge_at=str(case.knowledge_at or s.known_at),
        reference_known_at=s.known_at.isoformat(),
        confirmations=[raw(x) for x in case.confirmations],
        input_evidence=sorted(r.input_refs),
        declared_domains=case.domains,
        reference_status="PENDING_REVIEW",
    )
    return Decision(
        decision_id=key,
        case_id=case.case_id,
        engine_version=__version__,
        evaluation_date=case.evaluation_date,
        legal_effective_date=r.day,
        mode="FIXTURE" if s.fixture else case.mode,
        overall_status=overall,
        coverage_status=coverage,
        evaluated_items=items,
        verified_rules=sorted(verified),
        candidate_rules=sorted(candidates),
        validation_results=r.rules,
        required_documents=r.docs,
        shipment_checklist=shipment_checklist(r),
        missing_documents=missing_docs,
        missing_attributes=sorted(r.missing),
        calculation_results=r.calcs,
        applicable_exemptions=r.exempt,
        conflicts=r.conflicts,
        warnings=r.warnings,
        legal_references=[s.citation(k) for k in sorted(r.refs)],
        human_review_required=True,
        review_queue=r.review,
        data_versions=versions,
        audit_reference="local:" + key,
        fact_trace=sorted(r.facts.values(), key=lambda x: x.path),
        audit=audit,
        explanation_vi=note,
    )


class Engine:
    def __init__(
        self,
        snapshot: Snapshot | None = None,
        *,
        archive: Archive | None = None,
        cache_size: int = 16,
    ):
        self._lock = RLock()
        self.archive = archive
        self._cache = OrderedDict()
        self._size = max(0, cache_size)
        self.build = release_hash()
        self._state = (snapshot or Snapshot(), ())
        self._past = []
        self.hits = 0
        self.misses = 0

    @property
    def snapshot(self):
        return self._state[0]

    @property
    def events(self):
        return tuple(x.model_copy(deep=True) for x in self._state[1])

    def evaluate(self, data: Case | dict) -> Decision:
        c = Case.model_validate(raw(data) if isinstance(data, Case) else data)
        key = digest(raw(c))
        with self._lock:
            state = self._state
            if key in self._cache:
                self.hits += 1
                self._cache.move_to_end(key)
                return self._cache[key].model_copy(deep=True)
            self.misses += 1
        s, events = state
        d = evaluate(c, s, tuple(x for x in events if touches_input(x, c)), self.build)
        with self._lock:
            if state is not self._state:
                raise IntegrityError("Phiên bản đã thay đổi trong lần chạy. Hãy đánh giá lại.")
            if self.archive:
                self.archive.save(c, d)
            if self._size and len(c.items) <= 100:
                self._cache[key] = d.model_copy(deep=True)
                if len(self._cache) > self._size:
                    self._cache.popitem(last=False)
        return d

    def _impacted(self, x, d):
        if not x.active(d.legal_effective_date):
            return False
        if x.hs_prefixes:
            return any(
                (i["hs_code"] or "").startswith(tuple(x.hs_prefixes)) for i in d.evaluated_items
            )
        if set(x.rule_ids) & self.snapshot.formulas.keys() or any(
            set(x.provision_ids) & set(z["references"]) for z in self.snapshot.formulas.values()
        ):
            return True
        return affects(x, d)

    def update(self, *signals: Update) -> list[str]:
        with self._lock:
            s, old = self._state
            signals = tuple(
                Update.model_validate(raw(x) if isinstance(x, Update) else x) for x in signals
            )
            if len(set(x.event_id for x in (*old, *signals))) != len(old) + len(signals):
                raise ValueError("Sự kiện trùng")
            self._past.append(self._state)
            self._state = (s, tuple(sorted(old + signals, key=lambda x: x.event_id)))
            ids = set()
            for k, d in list(self._cache.items()):
                if any(self._impacted(x, d) for x in signals):
                    ids.add(d.decision_id)
                    del self._cache[k]
            if self.archive:
                for k in self.archive.keys():
                    _, d = self.archive.read(k)
                    if any(self._impacted(x, d) for x in signals):
                        ids.add(k)
            return sorted(ids)

    def activate(self, snapshot: Snapshot):
        with self._lock:
            if self.snapshot.fixture != snapshot.fixture:
                raise ValueError("Không trộn kho thử nghiệm và kho nghiên cứu")
            self._past.append(self._state)
            self._state = (snapshot, self._state[1])
            self._cache.clear()

    def rollback(self):
        with self._lock:
            if not self._past:
                raise ValueError("Không có phiên bản trước")
            self._state = self._past.pop()
            self._cache.clear()

    def historical(self, key: str) -> Decision:
        if not self.archive:
            raise ValueError("Chưa chọn nhật ký")
        return self.archive.read(key)[1]

    def replay(self, key: str) -> Decision:
        if not self.archive:
            raise ValueError("Chưa chọn nhật ký")
        c, d = self.archive.read(key)
        with self._lock:
            snap = next(
                (
                    s
                    for s, _ in [self._state, *self._past]
                    if s.identity == d.data_versions["snapshot"]
                ),
                None,
            )
        if not snap or d.data_versions["code"] != self.build:
            raise IntegrityError("Cần đúng bản dữ liệu và mã thực thi cũ để chạy lại")
        copy = evaluate(
            c, snap, tuple(Update.model_validate(x) for x in d.audit["events"]), self.build
        )
        if digest(copy) != digest(d):
            raise IntegrityError("Không tái hiện được nhật ký")
        return copy

    def reevaluate(self, key: str) -> Decision:
        if not self.archive:
            raise ValueError("Chưa chọn nhật ký")
        return self.evaluate(self.archive.read(key)[0])

    def supplement(
        self,
        key: str,
        *,
        facts: dict | None = None,
        item_facts: dict | None = None,
        scope_matches: dict | None = None,
    ) -> Decision:
        if not self.archive:
            raise ValueError("Chưa chọn nhật ký")
        c, _ = self.archive.read(key)
        values = raw(c)
        if facts:
            values.setdefault("facts", {}).update(facts)
        for k, fields in (("facts", item_facts), ("scope_matches", scope_matches)):
            for ident, attrs in (fields or {}).items():
                it = next((x for x in values.get("items", []) if x["item_id"] == ident), None)
                if not it:
                    raise ValueError("Dòng hàng không tồn tại")
                it.setdefault(k, {}).update(attrs)
        return self.evaluate(values)
