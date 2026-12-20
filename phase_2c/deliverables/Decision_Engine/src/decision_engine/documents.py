"""Document coverage is an explicit link per requirement, item and revision."""

from __future__ import annotations

from collections import defaultdict

from .models import DocResult


def index_documents(run):
    c = run.case
    evidence = {d.document_id: d for d in c.documents}
    run.evidence_docs = evidence
    run.links = defaultdict(list)
    run.confirmations = defaultdict(list)
    run.doc_faults = set()
    run.replaced = set()
    children = defaultdict(list)
    for conf in c.confirmations:
        if (
            set(conf.item_ids) - run.items.keys()
            or (conf.requirement_id and conf.requirement_id not in run.s.requirements)
            or (conf.document_id and conf.document_id not in evidence)
        ):
            run.conflict(
                "CONFLICT-LINK",
                None,
                "Xác nhận tham chiếu đến đối tượng không có trong hồ sơ.",
                [conf.confirmation_id],
                block=True,
            )
            continue
        if conf.kind != "FACT_CHECK" and (not conf.requirement_id or not conf.rule_version):
            run.queue(
                "CONFIRMATION_INCOMPLETE",
                None,
                "Thiếu phiên bản quy tắc hoặc yêu cầu trên xác nhận.",
                [conf.confirmation_id],
            )
            continue
        if conf.kind == "ALTERNATIVE_DOCUMENT" and not conf.document_id:
            run.queue(
                "CONFIRMATION_INCOMPLETE",
                None,
                "Cần xác định chứng từ thay thế.",
                [conf.confirmation_id],
            )
            continue
        if (
            conf.recorded_at.date() > c.evaluation_date
            or (c.knowledge_at and conf.recorded_at > c.knowledge_at)
            or conf.valid_on != run.day
        ):
            run.warn("Có xác nhận ngoài mốc thời gian của hồ sơ.")
            continue
        for item in conf.item_ids:
            key = (item, conf.requirement_id, conf.rule_version, conf.kind)
            run.confirmations[key].append(conf)
    for d in c.documents:
        if d.replacement_of:
            children[d.replacement_of].append(d.document_id)
        if (
            d.issued_on
            and d.expires_on
            and d.expires_on < d.issued_on
            or d.expires_on
            and d.no_expiry_confirmed
        ):
            run.doc_faults.add(d.document_id)
            run.conflict(
                "CONFLICT-DOCUMENT", None, "Khoảng hiệu lực chứng từ mâu thuẫn.", [d.document_id]
            )
        for link in d.links:
            if (
                link.requirement_id not in run.s.requirements
                or set(link.item_ids) - run.items.keys()
            ):
                run.conflict(
                    "CONFLICT-LINK",
                    None,
                    "Liên kết chứng từ không trỏ tới đúng yêu cầu và mặt hàng.",
                    [d.document_id, link.requirement_id],
                    block=True,
                )
                run.doc_faults.add(d.document_id)
                continue
            for i in set(link.item_ids):
                run.links[i, link.requirement_id].append((d, link))
        if not d.links:
            run.queue(
                "DOCUMENT_NOT_LINKED",
                None,
                "Chưa có liên kết chứng từ với từng yêu cầu và mặt hàng.",
                [d.document_id],
                scope=d.document_id,
            )
            run.missing.add("documents[" + d.document_id + "].links")
    for old, news in children.items():
        if old not in evidence or len(news) != 1:
            run.doc_faults.update([old, *news])
            run.conflict(
                "CONFLICT-DOCUMENT",
                None,
                "Thiếu bản trước hoặc nhiều bản đồng thời thay thế một chứng từ.",
                [old, *news],
            )
            continue
        new = evidence[news[0]]
        prev = evidence[old]
        if not new.issued_on:
            run.doc_faults.update([old, *news])
            run.missing.add("documents[" + new.document_id + "].issued_on")
        elif prev.issued_on and new.issued_on < prev.issued_on:
            run.doc_faults.update([old, *news])
            run.conflict("CONFLICT-DOCUMENT", None, "Bản thay thế có trước bản gốc.", [old, *news])
        elif run.day and new.issued_on <= run.day:
            # Unverified replacement needs investigation. Do not fall back to the original.
            run.replaced.add(old)
            if new.verification != "VERIFIED" or not new.verification_ref:
                run.queue(
                    "REPLACEMENT_PENDING",
                    None,
                    "Bản thay thế chưa kiểm tra. Giữ bản gốc trong lịch sử.",
                    [old, *news],
                )
    for start in children:
        seen = set()
        cur = start
        while cur in children and len(children[cur]) == 1:
            if cur in seen:
                if not seen <= run.doc_faults:
                    run.conflict(
                        "CONFLICT-DOCUMENT",
                        None,
                        "Vòng tham chiếu thay thế chứng từ.",
                        sorted(seen),
                    )
                run.doc_faults.update(seen)
                break
            seen.add(cur)
            cur = children[cur][0]
    run.incomplete_docs.update(run.doc_faults)


def proof(run, it, rule, req):
    links = run.links.get((it, req.requirement_id), ())
    if not links:
        return "ABSENT", [], []
    flags = []
    ids = set()
    verified_ids = set()
    missing = set()
    alt = run.confirmations[it, req.requirement_id, rule.rule_version, "ALTERNATIVE_DOCUMENT"]
    for d, link in links:
        if d.document_id in run.doc_faults:
            flags.append("CONFLICT")
            ids.add(d.document_id)
            continue
        if d.document_id in run.replaced:
            continue
        if d.replacement_of and d.issued_on and run.day and d.issued_on > run.day:
            continue
        ids.add(d.document_id)
        if d.verification == "DISPUTED" or any(
            x.startswith("documents[" + d.document_id + "].") for x in run.disputed
        ):
            flags.append("CONFLICT")
            continue
        if d.issued_on and run.day and d.issued_on > run.day:
            flags.append("CONFLICT")
            continue
        if d.expires_on and run.day and d.expires_on < run.day:
            flags.append("EXPIRED")
            continue
        fields = []
        for k in ("number", "issuer", "issued_on", "type_code", "verification_ref"):
            if not str(getattr(d, k) or "").strip():
                fields.append(k)
        if not (d.expires_on or d.no_expiry_confirmed):
            fields.append("expires_on|no_expiry_confirmed")
        if d.verification != "VERIFIED":
            fields.append("verification")
        if not link.verified:
            fields.append(f"links[{req.requirement_id}].verified")
        if not link.reference:
            fields.append(f"links[{req.requirement_id}].reference")
        if d.type_code and d.type_code != req.type_code:
            approvals = {x.confirmed for x in alt if x.document_id == d.document_id}
            if approvals != {True}:
                flags.append("CONFLICT")
                continue
        if fields:
            flags.append("INCOMPLETE")
            missing.update("documents[" + d.document_id + "]." + k for k in fields)
        else:
            flags.append("VERIFIED")
            verified_ids.add(d.document_id)
    state = next(
        (k for k in ["CONFLICT", "VERIFIED", "INCOMPLETE", "EXPIRED"] if k in flags), "ABSENT"
    )
    return (
        state,
        sorted(verified_ids if state == "VERIFIED" else ids),
        sorted(missing) if state == "INCOMPLETE" else [],
    )


EXPLANATIONS = {
    "SATISFIED": "Đủ bằng chứng theo liên kết và xác nhận nội bộ đúng dòng, đúng ngày.",
    "PROVIDED_UNVERIFIED": "Có liên kết chứng từ nhưng chưa đủ thông tin hoặc chưa kiểm tra phạm vi.",
    "MISSING": "Người kiểm tra đã xác nhận cần chứng từ. Chưa có bản phù hợp cho dòng này.",
    "EXPIRED": "Chứng từ liên kết đã hết hạn tại ngày xét.",
    "CONDITIONALLY_REQUIRED": "Điều kiện ứng viên khớp. Cần kiểm tra nghĩa vụ và cách nộp thực tế.",
    "INSUFFICIENT_INFORMATION": "Còn thiếu dữ kiện để xác định yêu cầu hoặc ngoại lệ.",
    "REQUIRES_REVIEW": "Có điểm chưa xác minh trong căn cứ, phạm vi hoặc chứng từ.",
    "NOT_APPLICABLE": "Nhánh đang xét không khớp dữ kiện hoặc có ngoại lệ ứng viên. Không suy ra miễn mọi nghĩa vụ.",
}


def assess(run, rule, item, req, truth, missing, invalid, base_refs):
    key = item, req.requirement_id, rule.rule_version
    confirmations = run.confirmations[*key, "REQUIREMENT"]
    flags = {v.confirmed for v in confirmations}
    decision = "APPROVED" if flags == {True} else "DISPUTED" if flags else "PENDING"
    if (
        invalid
        or run.clock_relevant
        or run.day > run.s.cutoff
        or rule.temporal_status == "TRANSITION_RECHECK"
    ):
        decision = "DISPUTED"
    if len(flags) > 1 or (flags == {True} and truth == "FALSE"):
        run.conflict(
            "CONFLICT-DOCUMENT",
            item,
            "Xác nhận chứng từ mâu thuẫn điều kiện hoặc xác nhận khác.",
            [req.requirement_id, *[v.confirmation_id for v in confirmations]],
        )
    obligation = run.s.decide("DT-DOC", trigger=truth, confirmation=decision)
    state, ids, deficits = proof(run, item, rule, req)
    status = run.s.decide("DT-PROOF", obligation=obligation, proof=state)
    if status in ("MISSING", "EXPIRED", "PROVIDED_UNVERIFIED", "REQUIRES_REVIEW"):
        run.queue(
            "DOC-" + status,
            item,
            EXPLANATIONS[status],
            [req.requirement_id, *ids],
            scope=req.requirement_id,
        )
    deficits = sorted(set(missing) | set(deficits if status == "PROVIDED_UNVERIFIED" else []))
    run.missing.update(deficits)
    if status == "MISSING":
        run.incomplete_docs.add(req.requirement_id + "@" + item)
    refs = list(dict.fromkeys([*base_refs, req.evidence_id]))
    run.refs.update(refs)
    run.docs.append(
        DocResult(
            requirement_id=req.requirement_id,
            rule_id=rule.rule_id,
            rule_version=rule.rule_version,
            item_id=item,
            type_code=req.type_code,
            name_vi=req.name_vi,
            scope=req.scope,
            obligation=obligation,
            status=status,
            document_ids=ids,
            evidence_ids=refs,
            missing=deficits,
            role=req.role,
            explanation_vi=EXPLANATIONS[status],
            candidate=True,
        )
    )


def shipment_checklist(run):
    groups = {}
    for d in run.docs:
        # Retain item decisions, rule identity and distinct scopes even for same document type.
        if d.status == "NOT_APPLICABLE":
            continue
        identity = (
            d.rule_id,
            d.rule_version,
            d.requirement_id,
            d.scope,
            tuple(d.evidence_ids),
            d.type_code,
        )
        row = groups.setdefault(
            identity,
            dict(
                rule_id=d.rule_id,
                rule_version=d.rule_version,
                requirement_id=d.requirement_id,
                type_code=d.type_code,
                name_vi=d.name_vi,
                scope=d.scope,
                role=d.role,
                evidence_ids=d.evidence_ids,
                items=[],
                covered_by={},
                open_items=[],
            ),
        )
        row["items"].append(
            dict(
                item_id=d.item_id,
                status=d.status,
                obligation=d.obligation,
                document_ids=d.document_ids,
            )
        )
        if d.status == "SATISFIED":
            for doc_id in d.document_ids:
                if doc_id not in run.doc_faults:
                    obj = run.evidence_docs[doc_id]
                    if obj.verification == "VERIFIED" and (
                        not obj.expires_on or obj.expires_on >= run.day
                    ):
                        row["covered_by"].setdefault(doc_id, []).append(d.item_id)
        else:
            row["open_items"].append(d.item_id)
    return list(groups.values())
