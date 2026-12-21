"""Local transport doubles and provision diffs. These are deliberately not live tests."""

import pytest, requests
from collectors.synchronize import exclusive, process, notify
from connectors.client import Client, AccessError
from connectors.public import Gazette
from connectors.feeds import gazette_feed
from collectors.discover import portal_url
from change_detection.compare import *
from change_detection.ledger import transaction
from scheduling.monitor import status


def doc(s="old"):
    return dict(
        document_id="TEST",
        number="000/2099/TT-BCT",
        assets=[dict(sha256=s)],
        snapshot=s,
        semantic_hash="same",
        url="https://unit.invalid/",
        effective="2026-01-01",
        title="Dữ liệu giả lập",
    )


def node(text, idx=1, **kw):
    return dict(
        provision_id="p" + str(idx),
        provision_version_id="v" + str(idx) + digest(text)[:7],
        normalized_text_vi=text,
        content_hash=digest(norm(text)),
        source_location="1.T3.R" + str(idx),
        provision_type="TABLE_ROW",
        article_number="3",
        clause_number="2",
        appendix_number="IV",
        **kw,
    )


@pytest.mark.parametrize(
    "before,after,expected",
    [
        ("A   B", "A B", "FORMATTING_ONLY"),
        ("A", "B", "SUBSTANTIVE_CHANGE"),
        ("1701.13.00", "1701.14.00", "ADDED_HS"),
        ("1701.14.00", "1701.13.00", "REMOVED_HS"),
        ("x", "Miễn nộp hồ sơ", "NEW_EXCEPTION"),
        ("x", "Loại trừ đồng", "EXCLUSION"),
        ("x", "Nộp giấy phép bổ sung", "DOCUMENT_REQUIREMENT"),
        ("x", "Thay thế Nghị định 12/2025/NĐ-CP", "REPLACEMENT"),
        ("x", "Bãi bỏ khoản 1 Điều 9", "PARTIAL_REPEAL"),
        ("x", "Bãi bỏ toàn bộ văn bản", "REPEAL"),
        ("x", "Tạm ngưng hiệu lực", "SUSPENSION"),
        ("x", "Sửa đổi Điều 8", "AMENDMENT"),
        ("x", "Quy định chuyển tiếp", "TRANSITION"),
        ("x", "có hiệu lực từ 1/1", "EFFECTIVE_DATE"),
        ("x", "Dẫn chiếu 51/2020/TT-BCT", "RELATIONSHIP_CHANGED"),
        ("1701.13.00 cũ", "1701.13.00 mới", "DESCRIPTION_CHANGED"),
        (
            "Hàng hóa nhập khẩu theo phạm vi mô tả tại phụ lục kèm theo văn bản",
            "Hàng hóa nhập khẩu theo phạm vi mô tả tại phụ lục kèm theo văn bản.",
            "TYPOGRAPHICAL_CANDIDATE",
        ),
    ],
)
def test_changes(before, after, expected):
    a = diff(doc(), doc("new"), [node(before)], [node(after)])
    assert expected in a["change_flags"]
    assert a["interpretation_status"] == "PENDING_VERIFICATION"
    assert a["change_event_id"] == diff(doc(), doc("new"), [node(before)], [node(after)])["change_event_id"]
    if expected != "FORMATTING_ONLY":
        assert {"APPENDIX_CHANGED", "ARTICLE_CHANGED", "CLAUSE_CHANGED"} <= set(a["change_flags"])


def test_code_and_metadata():
    row = node("1234.56.78.90")
    assert detect_codes(row) == ["12345678"]
    assert detect_codes(node("A", context_json=jsonstr(dict(cells=["0101", "21", "00", "A"])))) == ["01012100"]
    e = diff(doc(), dict(doc("new"), effective="2027-01-01", semantic_hash="z"), [row], [row])
    assert set(e["change_flags"]) == {"METADATA_CHANGE", "FILE_DIGEST_CHANGED", "EFFECTIVE_DATE"}
    assert e["effective_from"] == "2027-01-01"
    assert diff(doc(), doc(), [row], [row]) is None
    assert "NEW_DOCUMENT" in diff(None, doc(), [], [row])["change_flags"]
    assert "ORDER_CHANGED" in diff(doc(), doc("new"), [row, node("B", 2)], [node("B", 2), row])["change_flags"]
    with pytest.raises(ValueError):
        diff(doc(), doc("new"), [row], [])


def test_compare_index():
    d = compare_index({"items": {"a": "a", "b": "b"}}, {"a": "d", "c": "c"}, "x")
    assert d["new"] == ["c"] and d["not_listed"] == ["b"] and d["changed"] == ["a"]
    assert (
        portal_url("https://vanban.chinhphu.vn/?pageid=27160&docid=123")
        == "https://vanban.chinhphu.vn/?docid=123&pageid=27160"
    )


class Response:
    def __init__(self, code=200, body=b"%PDF-TEST", headers=None):
        self.status_code = code
        self.content = body
        self.headers = headers or {}
        self.is_redirect = code == 302

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def close(self):
        pass

    def iter_content(self, _):
        yield self.content


class Transport:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def get(self, url, **kw):
        self.calls.append((url, kw))
        if not self.replies:
            raise AssertionError("Unexpected transport call")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


URL = "https://unit.invalid/1"


def client(p, *replies, mode="refresh", **kw):
    return Client(
        mode,
        p,
        {
            **policy(),
            "hosts": ["unit.invalid", "congbao.chinhphu.vn"],
            "attempts": 2,
            "min_delay_s": 0,
            "retry_base_s": 0,
            **kw,
        },
        Transport(*replies),
    )


def test_unchanged_and_conditional(tmp_path):
    c = client(tmp_path, Response(headers={"ETag": "T"}), Response(304))
    one = c.get(URL, "pdf")
    two = c.get(URL, "pdf")
    assert (
        one["sha256"] == two["sha256"]
        and two["check_status"] == 304
        and two["retrieved_at"] == one["retrieved_at"]
    )
    assert c.session.calls[1][1]["headers"]["If-None-Match"] == "T"
    assert client(tmp_path, mode="incremental").get(URL, "pdf") == two
    assert client(tmp_path, mode="offline").get(URL, "pdf") == two


def test_interrupted_resume(tmp_path):
    c = client(tmp_path, Response(206, b"-OK", {"Content-Range": "bytes 4-6/7", "ETag": "T"}))
    c.path(URL).with_suffix(".part").write_bytes(b"%PDF")
    write(c.path(URL).with_suffix(".partmeta"), {"token": "T"})
    rec = c.get(URL, "pdf")
    assert c.body(rec).read_bytes() == b"%PDF-OK" and c.session.calls[0][1]["headers"]["Range"] == "bytes=4-"


def test_network_failure_and_retry(tmp_path):
    c = client(tmp_path, requests.Timeout("fixture"), Response())
    original = c.get(URL, "pdf")
    assert c.stats["requests"] == 2
    for codes in [
        (Response(503), Response(503)),
        (Response(403),),
        (Response(429, headers={"Retry-After": "600"}),),
        (Response(200, b"<!doctype html>"),),
    ]:
        with pytest.raises(AccessError):
            client(tmp_path, *codes).get(URL, "pdf")
        assert client(tmp_path, mode="offline").get(URL, "pdf")["sha256"] == original["sha256"]
    c.body(original).write_bytes(b"corrupt")
    with pytest.raises(AccessError):
        client(tmp_path, mode="offline").get(URL, "pdf")


def test_boundaries(tmp_path):
    with pytest.raises(AccessError):
        client(tmp_path, Response(), request_budget=0).get(URL, "pdf")
    with pytest.raises(AccessError):
        client(tmp_path, Response(302, headers={"Location": "https://else.invalid/"})).get(URL, "pdf")
    with pytest.raises(AccessError):
        client(tmp_path, Response(), max_file_bytes=5).get(URL, "pdf")
    with pytest.raises(AccessError):
        client(tmp_path, mode="offline").get(URL, "pdf")


def test_fixture_feed(tmp_path):
    data = b"<rss><channel><item><link>https://congbao.chinhphu.vn/van-ban/test</link><title>1</title></item><item><link>https://else.invalid/</link></item></channel></rss>"
    _, items = gazette_feed(client(tmp_path, Response(body=data)), "DOCUMENT_RSS")
    assert list(items) == ["https://congbao.chinhphu.vn/van-ban/test"]


def test_journal_crash_and_lock(ledger):
    a = ledger.new_run("offline")
    b = ledger.new_run("offline")
    ledger.finish(b, {})
    assert ledger.one("SELECT state FROM sync_runs WHERE run_id=?", a)["state"] == "INTERRUPTED"
    with pytest.raises(RuntimeError), exclusive(ledger.work), exclusive(ledger.work):
        pass
    with pytest.raises(RuntimeError), transaction(ledger.db):
        ledger.save("rolled-back", True)
        raise RuntimeError("synthetic interruption")
    assert ledger.get("rolled-back") is None


def test_parser_failure_is_not_repeal(ledger, monkeypatch):
    import collectors.synchronize as sync

    old = doc()
    ledger.checkpoint(old)

    def fail(*args):
        raise ValueError("synthetic bad file")

    monkeypatch.setattr(sync, "prepare", fail)
    with pytest.raises(ValueError):
        process(ledger, doc("new"), {})
    assert ledger.recovering() and ledger.old("TEST")["snapshot"] == "old"
    assert ledger.pending()[0]["change_type"] == "PARSER_FAILURE"
    assert not ledger.active()
    assert (ledger.work / "logs/local_alerts.jsonl").exists()


def test_selective_cache_idempotency(ledger):
    ledger.register_cache("a", "1", [("PROVISION", "p")])
    ledger.register_cache("b", "1", [("PROVISION", "b")])
    d = diff(doc(), doc("new"), [node("A")], [node("B")])
    assert ledger.observe(d, doc("new")) and not ledger.observe(d, doc("new"))
    assert not ledger.cache_valid("a") and not ledger.cache_valid("b")
    with pytest.raises(ValueError):
        ledger.register_cache("c", "1", [("PROVISION", "p")])
    assert ledger.assessed(d, [dict(entity_type="PROVISION", entity_id="p")])
    assert not ledger.assessed(d, [])
    assert ledger.cache_valid("b") and not ledger.cache_valid("a")
    with pytest.raises(ValueError):
        ledger.register_cache("c", "1", [("PROVISION", "p")])
    ledger.export_events()
    assert len(list(ledger.db.execute("SELECT * FROM updates"))) == 1
    assert not ledger.active()


def test_date_signal_without_text_change():
    rec = [node("a")]
    d = diff(doc(), dict(doc("b"), effective="2027-02-07"), rec, rec)
    assert "FORMATTING_ONLY" not in d["change_flags"] and "EFFECTIVE_DATE" in d["change_flags"]
    assert d["review_priority"] == "HIGH"


def test_return_to_known_material_is_new_observation(ledger):
    a, b = doc("a"), doc("b")
    ledger.checkpoint(a)
    t0 = now()
    one = diff(a, b, [node("cũ")], [node("mới")])
    assert ledger.observe(one, b)
    assert not ledger.observe(one, b)
    t1 = now()
    assert ledger.observe(diff(b, a, [node("mới")], [node("cũ")]), a)
    t2 = now()
    again = diff(a, b, [node("cũ")], [node("mới")])
    assert ledger.observe(again, b) and one["change_event_id"] != again["change_event_id"]
    assert not ledger.observe(again, b)
    assert [ledger.evidence("TEST", t)["snapshot"] for t in (t0, t1, t2, now())] == ["a", "b", "a", "b"]
    assert ledger.db.execute("SELECT COUNT(*) FROM history").fetchone()[0] == 2
    assert ledger.db.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 4


def test_local_run_never_resets_online_clock(ledger, tmp_path):
    def finish(mode, n):
        rid = ledger.new_run(mode)
        ledger.finish(rid, dict(mode=mode, http={"requests": n}, failures=0))

    finish("offline", 0)
    assert status(ledger, tmp_path)["last_online_sync"] is None
    finish("incremental", 4)
    at = status(ledger, tmp_path)["last_online_sync"]
    finish("offline", 0)
    s = status(ledger, tmp_path)
    assert at and s["last_mode"] == "offline" and s["last_online_sync"] == at
    assert not s["active_monitoring"] and not s["schedule_installed_by_pipeline"]


def test_truncated_download_cannot_replace_good_copy(tmp_path):
    http = client(
        tmp_path,
        Response(200, b"%PDF-old"),
        Response(200, b"%PDF-test", {"Content-Length": "108"}),
        Response(200, b"%PDF-test", {"Content-Length": "108"}),
    )
    previous = http.get(URL, "pdf")
    with pytest.raises(AccessError):
        http.get(URL, "pdf")
    assert client(tmp_path, mode="offline").get(URL, "pdf")["sha256"] == previous["sha256"]


@pytest.mark.integration
def test_unpinned_new_document_and_revision(ledger):
    """Read original bytes locally, quarantine a new doc, then compare an actual table edit."""

    def publish_fixture(code):
        body = f"""<h1>Văn bản giả lập</h1><p>Điều 1. Phạm vi điều chỉnh</p>
        <p>1. Quy định thử nghiệm, không có hiệu lực pháp lý.</p>
        <h2>Phụ lục I</h2><table><tr><th>Mã HS</th><th>Loại hàng</th></tr>
        <tr><td>{code}</td><td>Hàng mẫu, cần giấy phép nhập khẩu.</td></tr></table>"""
        h = digest(body)
        raw = ledger.work / "raw" / (h + ".html")
        raw.parent.mkdir(exist_ok=True)
        raw.write_text(body, encoding="utf8")
        return dict(
            doc(h),
            source_id="TEST",
            signed="2026-01-01",
            assets=[dict(kind="html", name="fixture.html", file=raw.name, sha256=h, bytes=raw.stat().st_size)],
        )

    first = publish_fixture("0101.21.00")
    assert process(ledger, first, {}) == "NEW"
    assert process(ledger, first, {}) == "REUSED"
    pending = ledger.pending()
    assert len(pending) == 1 and "NEW_DOCUMENT" in pending[0]["change_flags"]
    assert not ledger.active()
    assert list((ledger.work / "review_queue" / "candidates").glob("*.json"))
    other = publish_fixture("0101.29.00")
    assert process(ledger, other, {}) == "CHANGED"
    assert process(ledger, other, {}) == "REUSED"
    delta = [row for row in ledger.pending() if row["previous_version_id"]]
    assert len(delta) == 1 and {"REMOVED_HS", "ADDED_HS"} <= set(delta[0]["change_flags"])
    assert len(list((ledger.work / "raw").glob("*.html"))) == 2
    # Pending impact analysis must continue to suppress previously cached guidance.
    assert not ledger.active() and ledger.recovering()
    assert not ledger.one("SELECT 1 FROM checkpoints WHERE key LIKE 'processing:%'")
    for event in ledger.pending():
        assert ledger.assessed(event, [dict(entity_type="UNBOUNDED_CHANGE", entity_id="*")])
    assert not ledger.recovering() and not ledger.active()
    assert not ledger.pending()
    assert status(ledger, ledger.work)["pending_review"] == 2
