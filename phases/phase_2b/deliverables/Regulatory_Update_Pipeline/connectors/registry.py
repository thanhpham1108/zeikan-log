"""One-off source checks. An HTTP response does not establish data rights."""

from regbase import *
import sys
from connectors.client import Client, AccessError
from connectors.public import ADAPTERS, soup_of
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser
from concurrent.futures import ThreadPoolExecutor


def sources():
    return [
        dict(
            zip(
                (
                    "source_id",
                    "source_name_vi",
                    "authority_id",
                    "url",
                    "authority_class",
                    "scope_vi",
                    "formats",
                    "strategy_vi",
                ),
                r.split("\t"),
                strict=True,
            )
        )
        for r in (CFG / "sources.tsv").read_text().strip().splitlines()
    ]


def audit(mode="offline", work=WORK, only=None):
    root = Path(work)
    target = root / "SOURCE_REGISTRY.json"
    cfg = {**policy(), "attempts": 1, "read_timeout_s": 20}
    http = Client(mode, root, cfg)

    def one(s):
        s = s.copy()
        k = s["source_id"]
        u = s["url"]
        adapter = ADAPTERS.get(k)
        s.update(
            api_status="UNCONFIRMED",
            authentication="Chưa xác nhận",
            frequency_vi="Theo đợt công bố, chưa có cam kết tần suất",
            automated_access="UNCONFIRMED",
            redistribution="HOLD",
            commercial_use="UNCONFIRMED",
            rate_limit_vi="Chưa xác nhận hạn mức nguồn. Nội bộ tối thiểu 1,1 giây mỗi máy chủ.",
            completeness_vi="Chưa xác định tổng thể",
            reliability_vi="Tham khảo, đối chiếu bản ký và hiệu lực",
            history_vi="Chưa xác định",
            integration="INDEX_AND_DOCUMENT" if adapter else "RESEARCH_ONLY",
            access_method="MANUAL",
            checked_at=now(),
            availability="NOT_PROBED",
            http_status=None,
            observations_vi=None,
            signals=None,
        )
        if k in ("GAZETTE", "VANBAN", "VBPL"):
            s.update(
                reliability_vi="Nguồn nhà nước, vẫn so khớp số hiệu và điều khoản hiệu lực",
                history_vi="Có hồ sơ riêng theo số và năm. Chưa xác nhận toàn bộ lịch sử.",
            )
        if k in ("QUACERT", "SKDS"):
            s.update(
                access_method="PUBLIC_DOCUMENT_URL",
                integration="FIXED_DOCUMENT",
                observations_vi="Một bản PDF đã xác định. Không có danh mục khám phá tự động.",
            )
            try:
                meta = http.get(u, "pdf")
                s.update(
                    checked_at=meta["checked_at"],
                    http_status=meta["check_status"],
                    authentication="Không yêu cầu cho tệp đã thử",
                    availability="REACHABLE",
                )
            except AccessError as e:
                s.update(availability="CHECK_FAILED", observations_vi=str(e)[:200])
            return s
        if k == "TVPL":
            s.update(
                commercial_use="CONTRACT_REQUIRED",
                availability="MANUAL_ONLY",
                observations_vi="Không dùng nội dung thương mại để lập quy tắc. Chỉ xem thông tin dịch vụ công khai.",
            )
            return s
        if not adapter:
            robot = urljoin(u, "/robots.txt")
            try:
                txt = http.body(http.get(robot, "txt")).read_bytes().decode("utf-8-sig", "replace")
                rp = RobotFileParser()
                rp.parse(txt.splitlines())
                if not rp.can_fetch("ZeikanResearch", u):
                    s.update(availability="ROBOTS_HOLD", automated_access="RESTRICTED")
                    return s
                s.update(
                    automated_access="ROBOTS_NO_BLOCK_SEEN" if "user-agent" in txt.lower() else "UNCONFIRMED"
                )
            except AccessError as e:
                if str(e) in ("HTTP 401", "HTTP 403", "HTTP 429"):
                    s.update(availability="RESTRICTED", observations_vi=str(e))
                    return s
        try:
            if adapter:
                meta, items = adapter(http).discover_documents(u)
                s.update(
                    access_method="PUBLIC_HTML",
                    integration="INDEX_AND_DOCUMENT",
                    observations_vi=f"Chỉ mục mẫu có {len(items)} liên kết. Cần phân loại trước khi nhập.",
                )
            else:
                meta = http.get(u, "html")
                s["access_method"] = "PUBLIC_LANDING_PAGE"
            soup = soup_of(http.body(meta).read_bytes())
            title = norm(soup.title.text) if soup.title else ""
            s.update(checked_at=meta["checked_at"], http_status=meta["check_status"])
            if (
                re.search(
                    r"(captcha|access denied|just a moment|request rejected|403 forbidden|cloudflare|không thể truy cập)",
                    title,
                    re.I,
                )
                or not title
            ):
                s["availability"] = "UNCONFIRMED"
            else:
                s.update(availability="REACHABLE", authentication="Không yêu cầu cho trang đã thử")
            refs = [a.get("href", "") for a in soup.select("a[href],link[href]")]
            s["signals"] = (
                ",".join(
                    t
                    for t, p in {
                        "RSS": r"rss|\.atom",
                        "XML": r"\.xml",
                        "CSV": r"\.csv",
                        "JSON": r"\.json",
                        "XLSX": r"\.xlsx?",
                        "PDF": r"\.pdf",
                        "API_LINK": r"/api/|openapi|swagger",
                        "SEARCH": r"tim-kiem|search",
                        "ARCHIVE": r"luu-tru|archive|trang-",
                        "TERMS": r"dieu-khoan|dieu-kien-su-dung|terms|chinh-sach",
                    }.items()
                    if any(re.search(p, x, re.I) for x in refs)
                )
                or None
            )
            s["observations_vi"] = norm((s["observations_vi"] or "") + " " + title)[:400]
        except Exception as e:
            s.update(availability="CHECK_FAILED", observations_vi=str(e)[:240])
            m = re.fullmatch(r"HTTP (\d+)", str(e))
            if m:
                s["http_status"] = int(m[1])
        print(k, s["availability"], s["http_status"], file=sys.stderr, flush=True)
        return s

    items = sources()
    with ThreadPoolExecutor(max_workers=cfg["max_concurrency"]) as pool:
        result = list(pool.map(one, [s for s in items if not only or s["source_id"] in only]))
    if only:
        by = {x["source_id"]: x for x in read(target, []) + result}
        result = [by[s["source_id"]] for s in items if s["source_id"] in by]
    if mode != "offline" or not target.exists():
        write(target, result)
    return result


if __name__ == "__main__":
    import sys

    audit(sys.argv[1] if len(sys.argv) > 1 else "offline")
