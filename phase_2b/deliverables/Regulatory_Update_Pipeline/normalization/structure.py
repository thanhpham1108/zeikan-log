"""Deterministic segmentation, versioned addresses and separate legal/observation time."""

from regbase import *
from parsers.scan import resolved, catalog
from normalization.dictionary import authority, domains, slug, kind, classify
from collections import defaultdict, Counter
import gzip

STRUCTURE = "2.7"
IDENTIFIER = re.compile(
    r"(?<![\w/])\d{1,4}/(?:\d{4}/)?(?:NĐ-CP|NQ-(?:CP|QH\d+)|(?:TT|QĐ|VBHN)-[a-zA-ZĐđ0-9-]{2,26}|QH\d{1,2})(?!\w)",
    re.I,
)
SECTION = re.compile(
    r"^(Chương|Mục|Tiểu mục|Phụ lục|Phần)\s*(?:số\s+)?([IVXLCDM]+[a-z]?|\d+[a-z]?)(?=$|[\s.,:)–\-])", re.I
)
ARTICLE = re.compile(r"^Điều\s+(\d{1,4}[a-zđ]?)(?:[.:)\s]|$)", re.I)
CLAUSE = re.compile(r"^(?:Khoản\s+)?(\d{1,3}[a-zđ]?)[.)]\s+")
POINT = re.compile(r"^(?:Điểm\s+)?([a-zđ])\)\s*")
SUBPOINT = re.compile(r"^([a-zđ]\.?\d{1,3}(?:\.\d+)*|\d{1,3}\.\d+(?:\.\d+)*)(?:[.)\s]|$)")
EFFECT = re.compile(
    r"(hiệu lực thi hành|có hiệu lực|hết hiệu lực|ngưng hiệu lực|thời điểm áp dụng|thời hạn áp dụng)", re.I
)
EXCEPT = re.compile(
    r"(ngoại trừ|loại trừ|không bao gồm|trừ trường hợp|được miễn|không áp dụng|không phải nộp|trừ các|miễn kiểm tra)",
    re.I,
)
IDREF = re.compile(
    r"(?i)\b(?:(?:điểm\s+[\w.]+\s+)?khoản\s+\d+[a-z]?\s+)?(?:Điều\s+\d+[a-z]?|Phụ lục\s+[IVX0-9]+)"
)
TAGS = {
    "phần": (0, "PART"),
    "chương": (1, "CHAPTER"),
    "mục": (2, "SECTION"),
    "tiểu mục": (3, "SUBSECTION"),
    "phụ lục": (0, "APPENDIX"),
}
# Only full-document dates are recorded here. End dates are exclusive.
END = {
    "BCT61.25": "2030-02-25",
    "ND206.25": "2030-02-25",
    "BXD04.23": "2027-07-01",
    "BXD10.24": "2026-07-01",
    "BNNPTNT22.23": "2027-01-15",
    "BTC72.22": "2022-12-30",
    "ND72.26": "2026-07-01",
    "NQ25.26": "2026-07-01",
    "ND174.25": "2027-01-01",
    "ND69.18": "2026-09-05",
    "BCT12.18": "2026-09-05",
    "BTTTT11.18": "2027-01-01",
    "BKHCN26.25": "2027-01-01",
    "BNNMT01.26": "2027-01-01",
    "BNNMT03.26": "2027-01-01",
}
START = {
    "BNNPTNT22.23": "2024-02-01",
    "BTNMT43.24": "2025-06-30",
    "QDBCT2948": "2026-11-06",
    "ND69.18": "2018-05-15",
    "BNNMT44.26": "2026-10-09",
    "BTC31.22": "2022-12-30",
}
PARTIAL = {
    "BCT51.20",
    "BXD04.23",
    "BNNPTNT16.22",
    "BNNPTNT01.24",
    "BTC38.15",
    "BTC121.25",
    "BTC39.18",
    "BNNMT27.26",
    "ND26.23",
    "ND08.15",
    "ND08.22",
    "ND134.16",
    "QH54.14",
    "QH107.16",
    "BTC33.23",
    "BYT15.24",
    "BNNMT75.25",
    "ND98.21",
}


def temporal(d, at=CUTOFF):
    n = slug(d["number"])
    start = START.get(n, d.get("effective"))
    end = END.get(n)
    st = "START_REPORTED"
    if "VBHN" in d["number"]:
        st = "CONSOLIDATION_ONLY"
    elif not start:
        st = "DATE_UNCONFIRMED"
    elif start > at:
        st = "FUTURE"
    elif end and end <= at:
        st = (
            "WINDOW_PASSED"
            if n in ("ND72.26", "NQ25.26", "ND174.25", "BTC72.22", "BCT61.25", "ND206.25")
            else "REPLACED"
        )
    elif n == "ND46.26" and at >= "2026-04-06":
        st = "SUSPENDED_RECHECK"
    elif n == "ND15.18":
        st = "TRANSITION_RECHECK"
    elif n in PARTIAL:
        st = "AMENDED_CHECK_SCOPE"
    elif n == "ND119.26":
        st = "RETROACTIVE_REVIEW"
    elif n == "BTC72.22":
        st = "WINDOW_PASSED"
    elif end:
        st = "WINDOW_OPEN" if n in ("BCT61.25", "ND206.25") else "REPLACEMENT_PENDING"
    elif n in ("QDBCT2948", "QDBCT3334"):
        st = "INVESTIGATION"
    return start, end, st


def ver(d):
    return uid("DOCV", d["document_id"], d["snapshot"])


def asset_id(d, a, i):
    return uid("FILE", ver(d), i, a["sha256"])


def primary(d):
    # A PDF and its editable counterpart are parallel evidence, never two obligations.
    assets = d["assets"]
    w = {re.sub(r"\.\w+$", "", x["name"]) for x in assets if x["kind"] in ("docx", "doc")}
    seen = set()
    for i, a in enumerate(assets, 1):
        if a["sha256"] in seen:
            continue
        seen.add(a["sha256"])
        if (
            a["kind"] == "pdf"
            and w
            and (re.sub(r"\.\w+$", "", a["name"]) in w or len(w) >= sum(t["kind"] == "pdf" for t in assets))
        ):
            continue
        yield i, a


def heading(b, s, has_article):
    if b["kind"] != "PARAGRAPH":
        return (9, b["kind"], None)
    m = SECTION.match(s)
    if m:
        lvl, t = TAGS[m[1].lower()]
        if t != "APPENDIX" or len(s) < 95 or s.isupper() or s.split(" ", 3)[-1][:12].isupper():
            return lvl, t, m[2]
    if re.fullmatch(r"(?i)phụ lục|phụ lục\s+ban hành.{0,55}", s):
        return 0, "APPENDIX", "∅"
    if m := ARTICLE.match(s):
        return 4, "ARTICLE", m[1]
    if m := SUBPOINT.match(s):
        return 7, "SUBPOINT", m[1]
    if m := CLAUSE.match(s):
        return 5, "CLAUSE" if has_article else "NUMBERED_ITEM", m[1]
    if m := POINT.match(s):
        return 6, "POINT", m[1]
    if s.lower().startswith(("ghi chú", "chú thích", "lưu ý", "(*)")):
        return 8, "NOTE", None
    return (9, "PARAGRAPH", None)


def parsed(d, work=WORK):
    vid = ver(d)
    dkey = d["document_id"]
    baseline = domains(d["number"])[0]
    start, end, status = temporal(d)
    count = 0
    stack = {}
    outer = None
    counts = Counter()
    k = slug(d["number"])
    locked = read(CFG / "evidence_lock.json", {}).get(k, {}).get("snapshot") == d["snapshot"]
    # Printed captions lost inside table cells and PDF running headers.
    forced = {
        ("BNNPTNT16.22", "1.seg5.p83"): "A",
        ("BXD49.26", "1.T3.R1"): "I",
        ("BNNPTNT01.24", "8.seg570"): "III",
        ("ND174.25", "1.seg2.p40"): "I",
        ("BYT15.24", "1.seg4.p5"): "∅",
        ("QDTTG13.23", "1.seg2.p32"): "∅",
        ("BYT16.24", "1.p3.ocr1"): "∅",
        ("BYT19.24", "1.p4.ocr1"): "∅",
        ("QDTTG31.26", "1.p5.ocr1"): "∅",
        ("ND108.25", "1.p3.l1"): "∅",
    }
    for i, a in primary(d):
        aid = asset_id(d, a, i)
        rec, _ = resolved(a, work)
        for b in rec["blocks"]:
            count += 1
            loc = str(i) + "." + b["loc"]
            raw = b["raw"]
            s = norm(raw)
            quote = s.startswith(("“", '"', "«"))
            clean = s.lstrip('“"« ').strip()
            lvl, typ, num = heading(b, clean, 4 in stack)
            caption = forced.get((k, loc)) if locked else None
            if locked and k == "BYT09.24" and b.get("computed"):
                from parsers.grid import list_for

                caption = str(list_for(b["page"]))
            if locked and k == "ND126.22" and s.startswith("BIỂU THUẾ NHẬP KHẨU ƯU ĐÃI ĐẶC BIỆT"):
                caption = "∅"
            if caption:
                lvl, typ, num = 0, "APPENDIX", caption
            if typ == "APPENDIX":
                outer = None
            if typ == "PART" and stack.get(0, (0, 0, 0, None))[3] == "APPENDIX":
                lvl = 0.5
            if outer and (
                (lvl <= 4 and not quote and not s.startswith("Điều này"))
                or (lvl == 5 and not quote and re.search(r"(Sửa đổi|Bổ sung|Bãi bỏ|Thay thế)\b", clean[:52]))
            ):
                stack = outer
                outer = None
            if quote and lvl in (4, 5, 6) and 4 in stack and outer is None:
                outer = stack.copy()
            if lvl <= 7:
                stack = {k: v for k, v in stack.items() if k < lvl}
            if typ == "FOOTNOTE":
                parent = None
            else:
                parent = stack[max(stack)] if stack else outer[max(outer)] if outer else None
            if typ == "ARTICLE" and quote and outer:
                parent = outer[max(outer)]
            # Stable logical identity per legal path; retain repeated labels by ordinal.
            anchor = (parent[0] if parent else None, typ, num)
            if typ == "TABLE_ROW":
                ident = tuple(v.strip() for v in b["cells"][:2] if v.strip())[:1]
                anchor = (*anchor, i, b.get("table"), ident or (b["loc"],))
            counts[anchor] += 1
            pid = uid("P", dkey, anchor, counts[anchor])
            pvid = uid("PV", pid, vid, STRUCTURE)
            if lvl <= 7:
                stack[lvl] = (pid, pvid, num, typ)

            def val(level):
                return stack.get(level, (None, None, None))[2]

            header = clean if lvl <= 4 else None
            signals = []
            if caption:
                signals.append("PROFILE_CAPTION")
            if EFFECT.search(s):
                signals.append("EFFECT")
            if "chuyển tiếp" in s.lower():
                signals.append("TRANSITION")
            if EXCEPT.search(s):
                signals.append("EXCEPTION")
            if b.get("repeat"):
                signals.append("REPEATED_HEADER")
            if b.get("layout_review"):
                signals.append("LAYOUT")
            if outer:
                signals.append("QUOTED")
            if typ == "TABLE_ROW" and b.get("row") == 1:
                signals.append("FIRST_ROW")
            if b.get("auto_numbered"):
                signals.append("AUTO_NUMBERING")
            if b.get("ocr"):
                signals.append("OCR")
            if b.get("transcribed"):
                signals.append("VISUAL_TRANSCRIPTION")
            if b.get("grid"):
                signals.append("DUAL_OCR")
            if b.get("computed"):
                signals.append("DERIVED_HEADER")
            refs = list(
                dict.fromkeys(
                    [m[0] for m in IDENTIFIER.finditer(s)] + [m[0] for m in IDREF.finditer(s) if m.start() > 2]
                )
            )
            extra = {
                k: b[k]
                for k in ("cells", "context", "spans", "header", "repeat", "grid", "ocr_raw", "inspected_row")
                if k in b
            }
            if outer:
                extra["enclosing_amendment"] = {x[3]: x[2] for x in outer.values()}
            if locked and k == "BNNMT44.26" and b.get("table") == 2:
                extra["amends_appendix"] = "II"
            if refs:
                extra["citations"] = refs
            extraction = (
                "IMAGE_SCOPE_REVIEW"
                if b.get("computed_row")
                else "DERIVED_CONTEXT"
                if b.get("computed")
                else "IMAGE_CODE_REVIEW"
                if b.get("grid", {}).get("inspection")
                else "OCR_DUAL"
                if b.get("grid")
                else "IMAGE_TRANSCRIPTION"
                if b.get("transcribed")
                else "IMAGE_HEADING"
                if b.get("inspected")
                else "OCR_VIE"
                if b.get("ocr")
                else a["kind"].upper()
            )
            result = dict(
                provision_version_id=pvid,
                provision_id=pid,
                document_version_id=vid,
                asset_id=aid,
                parent_version_id=parent[1] if parent else None,
                ordinal=count,
                provision_type=typ,
                article_number=val(4),
                clause_number=val(5) if 4 in stack else None,
                point_number=val(6),
                subpoint_number=val(7),
                appendix_number=val(0) if stack.get(0, (0, 0, 0, None))[3] == "APPENDIX" else None,
                chapter_number=val(1),
                section_number=val(2),
                table_number=str(b["table"]) if "table" in b else None,
                row_number=b.get("row"),
                heading_vi=header,
                original_text_vi=raw,
                normalized_text_vi=s,
                source_page=b.get("page"),
                source_location=loc,
                domain_id=classify(s, baseline),
                context_json=jsonstr(extra) if extra else None,
                signals=",".join(signals) or None,
                content_hash=digest(s),
                extraction_method=extraction,
                verification_status="UNREADABLE"
                if typ == "SCAN"
                else "OCR_REVIEW"
                if b.get("ocr")
                else "LAYOUT_REVIEW"
                if b.get("layout_review")
                else "PARSED",
            )
            yield result
            if outer and re.search('[”"»][;,.]?$|[;.][”"»]$', s) and not quote:
                stack = outer
                outer = None


def struct_path(d, work=WORK):
    marks = []
    for _, a in primary(d):
        folder = Path(work) / "interim/ocr" / a["sha256"]
        evidence = read(CFG / "page_inspections.json", {}).get(a["sha256"])
        corrections = read(CFG / "transcriptions.json", {}).get(a["sha256"])
        if corrections:
            marks.append(("transcriptions", digest(jsonstr(corrections))))
        if slug(d["number"]) == "BYT09.24":
            from parsers.grid import profile

            marks.append(
                (
                    "grid",
                    profile(work),
                    filehash(CFG / "inspected_hs.tsv"),
                    filehash(CFG / "inspected_grid.tsv"),
                    filehash(BASE / "parsers/grid.py"),
                )
            )
        if evidence:
            marks.append((a["sha256"], digest(jsonstr(evidence))))
        if folder.exists():
            marks.extend(sorted((p.name, filehash(p)) for p in folder.glob("*.json")))
    return (
        Path(work)
        / "interim"
        / "structured"
        / (
            uid(
                "STRUCT",
                ver(d),
                parser_version(d["assets"]),
                STRUCTURE,
                read(CFG / "evidence_lock.json", {}).get(slug(d["number"]), {}).get("snapshot")
                == d["snapshot"],
                marks,
            )
            + ".jsonl.gz"
        )
    )


def prepare(d, work=WORK):
    path = struct_path(d, work)
    if path.exists():
        return path, True
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp-" + str(os.getpid()))
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=2) as f:
        for row in parsed(d, work):
            f.write(jsonstr(row) + "\n")
    tmp.replace(path)
    return path, False


def stream(d, work=WORK):
    path, _ = prepare(d, work)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


if __name__ == "__main__":
    for d in catalog():
        path, used = prepare(d)
        print(slug(d["number"]), path.stem, used, flush=True)
