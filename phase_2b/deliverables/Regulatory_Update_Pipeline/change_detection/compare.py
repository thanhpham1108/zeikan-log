"""Local diff. Signals prioritize review, never create effective law by inference."""

from normalization.structure import *
from mapping.hs import canonical
from difflib import SequenceMatcher
from collections import Counter

CODES = re.compile(r"(?<![\d.])(?:\d{4}\.\d{2}(?:\.\d{2})?|\d{8}|\d{2}\.\d{2})(?!\d|\.\d)")
IMPORTANT = {
    "PARTIAL_REPEAL": r"bãi bỏ (?:một số|khoản|điểm|điều|phần|cụm từ|quy định)|hết hiệu lực một phần",
    "REPLACEMENT": r"thay thế (?:thông tư|nghị định|quyết định|luật|toàn bộ)",
    "REPEAL": r"bãi bỏ|hết hiệu lực",
    "SUSPENSION": r"(?:tạm )?ngưng hiệu lực|đình chỉ",
    "AMENDMENT": r"sửa đổi|bổ sung",
    "NEW_EXCEPTION": r"miễn (?:nộp|trừ|thuế|kiểm|cấp)|không áp dụng|trừ trường hợp|không phải",
    "DOCUMENT_REQUIREMENT": r"giấy phép|chứng từ|chứng nhận|hồ sơ|đơn đề nghị|hóa đơn|tờ khai|tài liệu",
    "HIGH_RISK": r"cấm (?:xuất|nhập)|thuế suất|thuế chống bán phá giá|kiểm dịch|hạn ngạch|xử phạt",
    "EFFECTIVE_DATE": r"hiệu lực|áp dụng từ|từ ngày|đến hết ngày|thời hạn áp dụng",
    "TRANSITION": r"chuyển tiếp|tiếp tục áp dụng",
    "EXCLUSION": r"ngoại trừ|loại trừ|không bao gồm|trừ các",
}
TRIGGERS = {k: re.compile(v, re.I) for k, v in IMPORTANT.items()}


def detect_codes(line):
    text = line.get("normalized_text_vi", "")
    cells = json.loads(line.get("context_json") or "{}").get("cells", [])
    # Preserve the eight-digit parent when a ten-digit tariff row changes.
    tariff = {m[1].replace(".", "") for m in re.finditer(r"(?<!\d)(\d{4}\.\d{2}\.\d{2})\.\d{2}(?!\d)", text)}
    # Do not parse a serial number or a date as a commodity code.
    result = tariff | {canonical(x[0]) for x in CODES.finditer(text) if len(x[0]) >= 7 or cells}
    for i, cell in enumerate(cells[:-1]):
        if re.fullmatch("[0-9]{4}", norm(cell)) and re.fullmatch("[0-9]{2}", norm(cells[i + 1])):
            result.add("".join(norm(v) for v in cells[i : i + 3] if re.fullmatch(r"\d{2}|\d{4}", norm(v))))
    return sorted(v for v in result if v and len(v) in (4, 6, 8))


def signals(s):
    return [k for k, v in TRIGGERS.items() if v.search(s)]


def citations(s):
    return sorted(set(m[0] for m in IDENTIFIER.finditer(s)))


def event_type(flags):
    for k in (
        "PARSER_FAILURE",
        "NEW_DOCUMENT",
        "PARTIAL_REPEAL",
        "REPLACEMENT",
        "SUSPENSION",
        "REPEAL",
        "EFFECTIVE_DATE",
        "ADDED_HS",
        "REMOVED_HS",
        "DOCUMENT_REQUIREMENT",
        "NEW_EXCEPTION",
        "AMENDMENT",
        "DESCRIPTION_CHANGED",
        "SUBSTANTIVE_CHANGE",
        "TYPOGRAPHICAL_CANDIDATE",
        "METADATA_CHANGE",
        "FORMATTING_ONLY",
    ):
        if k in flags:
            return k
    return "CHANGED"


def stamp(p):
    if not p:
        return None
    return {
        k: p.get(k)
        for k in (
            "provision_id",
            "provision_version_id",
            "source_location",
            "article_number",
            "clause_number",
            "appendix_number",
            "provision_type",
            "content_hash",
        )
    }


def comparable(p):
    ctx = json.loads(p.get("context_json") or "{}")
    return (
        norm(p.get("normalized_text_vi")),
        p.get("provision_type"),
        p.get("article_number"),
        p.get("clause_number"),
        p.get("appendix_number"),
        jsonstr(ctx.get("spans")),
        tuple(norm(x) for x in ctx.get("context", [])),
    )


def diff(old, new, previous, current, detected=None):
    if old and old["snapshot"] == new["snapshot"]:
        return None
    before = {x["provision_id"]: x for x in previous}
    after = {x["provision_id"]: x for x in current}
    if not after:
        raise ValueError("No parsed content")
    flags = set()
    rows = []
    rel = set()
    added = set()
    removed = set()
    if not old:
        flags.add("NEW_DOCUMENT")
    else:
        if new["semantic_hash"] != old["semantic_hash"]:
            flags.add("METADATA_CHANGE")
        if new.get("effective") != old.get("effective"):
            flags.add("EFFECTIVE_DATE")
        if [x["sha256"] for x in old.get("assets", [])] != [x["sha256"] for x in new.get("assets", [])]:
            flags.add("FILE_DIGEST_CHANGED")
    for ident in sorted(set(before) | set(after)):
        a = before.get(ident)
        b = after.get(ident)
        if a and b and comparable(a) == comparable(b):
            continue
        oldtext = (a or {}).get("normalized_text_vi", "")
        newtext = (b or {}).get("normalized_text_vi", "")
        kinds = set()
        refs = set(citations(oldtext)) | set(citations(newtext))
        if set(citations(oldtext)) != set(citations(newtext)):
            kinds.add("RELATIONSHIP_CHANGED")
        rel.update(refs)
        if not a:
            kinds.add("ADDED_PROVISION")
        if not b:
            kinds.add("REMOVED_PROVISION")
        if (a or b).get("appendix_number") or (a or b).get("provision_type") in ("TABLE_ROW", "APPENDIX"):
            kinds.add("APPENDIX_CHANGED")
        if (a or b).get("clause_number"):
            kinds.add("CLAUSE_CHANGED")
        if (a or b).get("article_number"):
            kinds.add("ARTICLE_CHANGED")
        c1 = set(detect_codes(a or {}))
        c2 = set(detect_codes(b or {}))
        added |= c2 - c1
        removed |= c1 - c2
        if c2 - c1:
            kinds.add("ADDED_HS")
        if c1 - c2:
            kinds.add("REMOVED_HS")
        if c1 and c1 == c2 and oldtext != newtext:
            kinds.add("DESCRIPTION_CHANGED")
        for k in set(signals(oldtext)) | set(signals(newtext)):
            if k == "NEW_EXCEPTION" and k in signals(oldtext):
                kinds.add("EXCEPTION_CHANGED")
            else:
                kinds.add(k)
        if (
            a
            and b
            and len(oldtext) < 3500
            and oldtext != newtext
            and not kinds & set(TRIGGERS)
            and re.findall(r"\d+", oldtext) == re.findall(r"\d+", newtext)
            and SequenceMatcher(None, oldtext, newtext).ratio() > 0.955
        ):
            kinds.add("TYPOGRAPHICAL_CANDIDATE")
        else:
            kinds.add("SUBSTANTIVE_CHANGE")
        flags |= kinds
        rows.append(
            dict(
                before=stamp(a),
                after=stamp(b),
                flags=sorted(kinds),
                previous_codes=sorted(c1),
                current_codes=sorted(c2),
                cited_numbers=sorted(refs),
                references_in_text=[m[0] for m in IDREF.finditer(newtext)][:35],
            )
        )
    if not rows and not {"NEW_DOCUMENT", "METADATA_CHANGE", "EFFECTIVE_DATE"} & flags:
        flags.add("FORMATTING_ONLY")
    if not rows and list(before) != list(after):
        flags.discard("FORMATTING_ONLY")
        flags.add("SUBSTANTIVE_CHANGE")
        flags.add("ORDER_CHANGED")
    event = dict(
        change_event_id=uid("CHANGE", new["document_id"], old["snapshot"] if old else None, new["snapshot"]),
        document_id=new["document_id"],
        document_number=new["number"],
        previous_version_id=ver(old) if old else None,
        new_version_id=ver(new),
        previous_content_reference=old["snapshot"] if old else None,
        new_content_reference=new["snapshot"],
        change_type=event_type(flags),
        change_flags=sorted(flags),
        affected_provisions=rows,
        added_hs=sorted(added - removed),
        removed_hs=sorted(removed - added),
        cited_numbers=sorted(rel - {new["number"]}),
        effective_from=new.get("effective"),
        detected_at=detected or now(),
        interpretation_status="PENDING_VERIFICATION",
        review_priority="LOW" if "FORMATTING_ONLY" in flags else "HIGH",
        evidence_source=new["url"],
    )
    return event


def compare_index(prior, items, source):
    prev = (prior or {}).get("items", {})
    return dict(
        source_id=source,
        new=sorted(set(items) - set(prev)),
        not_listed=sorted(set(prev) - set(items)),
        changed=sorted(k for k in set(prev) & set(items) if items[k] != prev[k]),
        initial=prior is None,
        checksum=digest(jsonstr(items)),
        notice="Thiếu trên trang danh sách có thể do phân trang. Không suy ra bãi bỏ.",
    )


def candidates(doc, records):
    """Extraction hints for unprofiled evidence. No live rule is generated."""
    for r in records:
        line = r.get("normalized_text_vi", "")
        features = signals(line)
        codes = detect_codes(r)
        if not features and not codes:
            continue
        yield dict(
            candidate_id=uid("HINT", r["provision_version_id"]),
            document_version_id=ver(doc),
            provision_version_id=r["provision_version_id"],
            source_url=doc["url"],
            source_location=r["source_location"],
            signal_types=features,
            hs_mentions=codes,
            citations=citations(line),
            applicability="PENDING_VERIFICATION",
            excerpt_vi=line[:650],
        )
