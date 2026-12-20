"""Source access evidence and compatibility anchors in the existing project."""

from regbase import *
from normalization.dictionary import *
from connectors.registry import sources
from connectors.feeds import FEEDS
from connectors.client import Client
from urllib.parse import urlsplit
from openpyxl import load_workbook
from collections import Counter, defaultdict
import csv

P1_SOURCE = P1 / "Data_Dictionary.xlsx"
RIGHTS_EVIDENCE = "https://congbaocdn.chinhphu.vn/180507251028987904/2026/10/6/470657-1791273236_v1_1791273883_signed.pdf#page=14"
VISUAL = {
    "BYT09.24",
    "BCT51.20",
    "HNBCT145.26",
    "QDBCT3334",
    "BCT37.26",
    "QDBCT3352",
    "HNBCT143",
    "HNBCT144.26",
    "BNNMT01.26",
    "BYT16.24",
    "BTC176.26",
    "QDBCT1959",
    "QDBCT2948",
    "QH90.25",
}


def registry(work):
    p = Path(work) / "SOURCE_REGISTRY.json"
    if not p.exists():
        raise FileNotFoundError("Run discover first")
    result = read(p)
    for s in result:
        k = s["source_id"]
        e = {}
        if k == "GAZETTE":
            e["rss_index"] = "https://congbao.chinhphu.vn/rss.htm"
            e["feeds"] = FEEDS
            s["api_status"] = "PUBLIC_RSS_XML"
            s["formats"] = "HTML,RSS/XML,DOC,DOCX,PDF"
            s["access_method"] = "PUBLIC_HTML_RSS"
            s["observations_vi"] = (
                "Danh sách văn bản và số Công báo có hai kênh RSS riêng. URL tải tệp không chứng minh quyền tải toàn bộ kho."
            )
        if k == "VBPL":
            s["api_status"] = "SOAP_CREDENTIALS_REQUIRED"
            s["authentication"] = "Dịch vụ tra cứu SOAP nêu tham số tài khoản, chưa có quyền kết nối."
            e["soap_description"] = "https://ws.vbpl.vn/vbqppl.asmx?op=TimKiemVanBan"
            s["observations_vi"] = (
                "Không vượt hạn chế thu thập. Xin cấp quyền hoặc dùng nguồn Công báo. Chỉ xem mô tả dịch vụ."
            )
        if k == "TVPL":
            e["terms"] = "https://thuvienphapluat.vn/en/viewcontentleft.aspx?key=20"
            s["observations_vi"] = (
                "Chỉ tra thông tin cấp phép, cần thỏa thuận riêng về khai thác dữ liệu thương mại."
            )
        if k == "WCO":
            s["observations_vi"] = (
                "Đối chiếu tương quan HS 2017–2022 ở cấp quốc tế. Thiếu bằng chứng chi tiết 8 số Việt Nam."
            )
        if s["availability"] == "CHECK_FAILED":
            s["observations_vi"] = (
                "Chưa xác nhận truy cập qua HTTPS. "
                + (
                    "Lỗi xác minh chứng chỉ."
                    if "SSLError" in str(s["observations_vi"])
                    else "Kết nối lỗi hoặc quá thời hạn."
                )
                + " Giữ nguyên kiểm tra chứng chỉ."
            )
        if k in ("GAZETTE", "VANBAN", "MOIT"):
            e["rights_reference"] = RIGHTS_EVIDENCE
        s["access_evidence_json"] = jsonstr(e) if e else None
    return result


def attributes():
    book = load_workbook(P1_SOURCE, read_only=True, data_only=True)
    try:
        for r in book["02_Data_Dictionary"].iter_rows(min_row=4, max_col=6, values_only=True):
            if not re.fullmatch("ATTR-[0-9]+", str(r[0])):
                continue
            yield dict(attribute_id=r[0], table_name=r[4], column_name=r[5], business_name_vi=r[2])
    finally:
        book.close()


def affected_fields(rule, fields=()):
    keys = {"direction", "registered_at"}
    if rule.groups:
        keys.update(["hs_code", "goods_description"])
    if (
        rule.domain in ("TRADE_REMEDIES", "ORIGIN_REQUIREMENTS")
        or "origin_country" in fields
        or rule.code == "atiga"
    ):
        keys.add("origin_code")
    if "customs_procedure" in fields or "declaration_type" in fields:
        keys.add("procedure_code")
    if rule.typ == "LICENSE" or rule.code.endswith("license"):
        keys.update(["permit_code", "permit_reference"])
    if any(d["type_code"].endswith("entry") for d in rule.documents):
        keys.add("declaration_number")
    if rule.domain in ("RESTRICTED_GOODS", "CHEMICAL_MANAGEMENT") or set(fields) & {
        "quantity",
        "parts_count_pieces",
        "chemical_mass_kg",
    }:
        keys.update(["quantity_1", "quantity_unit_1", "quantity_2", "quantity_unit_2"])
    return keys


def events(path):
    if not path.exists():
        return
    with path.open() as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def source_history(work, registry_, docs):
    logs = Path(work) / "logs"
    group = defaultdict(list)
    src = {}
    for d in docs:
        a = d["source_id"]
        src[d["number"]] = a
        for m in [d["page"]] + d["assets"]:
            group[m["url"]] = a
    for s in registry_:
        group[s["url"]] = s["source_id"]
    requests = Counter()
    for x in events(logs / "requests.jsonl"):
        if x.get("state") == "HTTP" and x["url"] in group:
            requests[x["run"], group[x["url"]]] += 1
    for s in registry_:
        ts = s["checked_at"]
        source = s["source_id"]
        yield dict(
            sync_id=uid("SYNC", source, ts, "PROBE"),
            source_id=source,
            attempted_at=ts,
            completed_at=ts,
            mode="REGISTRY",
            status=s["availability"],
            requests=0,
            documents=0,
            failures=int(s["availability"] == "CHECK_FAILED"),
            details_vi="Quan sát khả năng truy cập. Số yêu cầu ở đây chỉ ghi cho đợt lấy hồ sơ có nhật ký tương ứng.",
        )
    reported = set()
    for a in events(logs / "sync.jsonl"):
        oks = Counter(src[x] for x in a["success"] if x in src)
        bad = Counter(src[e["number"]] for e in a["errors"] if e["number"] in src)
        for sid in sorted(set(oks) | set(bad)):
            group_key = (a["start"], sid)
            calls = requests[group_key] if group_key not in reported else 0
            reported.add(group_key)
            yield dict(
                sync_id=uid("SYNC", sid, a["start"], a["finished"]),
                source_id=sid,
                attempted_at=a["start"],
                completed_at=a["finished"],
                mode=a["mode"].upper(),
                status="PARTIAL" if bad[sid] and oks[sid] else "FAILED" if bad[sid] else "OK",
                requests=calls,
                documents=oks[sid],
                failures=bad[sid],
                details_vi="Chỉ đếm phản hồi HTTP khớp URL trang và tệp đã xác định trong danh mục.",
            )
