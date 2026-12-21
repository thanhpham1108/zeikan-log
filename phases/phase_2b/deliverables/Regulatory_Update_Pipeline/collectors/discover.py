"""Monitor bounded official indexes and RSS. Never infer a repeal from pagination."""

from connectors.registry import sources
from connectors.client import Client
from connectors.public import ADAPTERS
from connectors.feeds import *
from normalization.structure import IDENTIFIER
from change_detection.compare import compare_index
from change_detection.ledger import *
from collections import Counter
from urllib.parse import urlsplit, parse_qsl, urlunsplit, urlencode


def portal_url(u):
    url = urlsplit(u)
    if url.hostname == "vanban.chinhphu.vn":
        params = dict(parse_qsl(url.query))
        if params.get("pageid") == "27160" and params.get("docid", "").isdigit():
            return urlunsplit(
                (
                    "https",
                    "vanban.chinhphu.vn",
                    "/",
                    urlencode({"docid": params["docid"], "pageid": params["pageid"]}),
                    "",
                )
            )
    return u


import re

PATTERN = re.compile(
    r"\b(?:hai quan|xuat khau|nhap khau|han ngach|kiem dich|phong ve thuong mai|chong ban pha gia|chung nhan xuat xu|bieu thue|luu hanh thiet bi y te|an toan thuc pham|kiem tra chuyen nganh|danh muc hang hoa|kiem tra chat luong|quan ly hoa chat|quy chuan ky thuat quoc gia)\b"
)


def label(item):
    return norm(" ".join(str(v or "") for v in item.values())) if isinstance(item, dict) else norm(item)


def discover(ledger, mode="offline", client=None, probe=False):
    work = ledger.work
    if probe or not (work / "SOURCE_REGISTRY.json").exists():
        audit_sources(mode, work)
    client = client or Client(mode, work)
    s_id = {x["source_id"]: x["url"] for x in sources()}
    all_diffs = []
    errors = []
    at = now()
    configured = {portal_url(v["url"]) for v in read(CFG / "documents.json")}
    for k in list(ADAPTERS) + list(FEEDS):
        try:
            # Refresh the index on its own TTL, without changing document freshness.
            if k in FEEDS:
                m, items = gazette_feed(client, k)
            else:
                m, items = ADAPTERS[k](client).discover_documents(s_id[k])
            if k == "MOIT":
                items = {u: v for u, v in items.items() if u.endswith(".html")}
            if not items:
                raise ValueError("No recognized index entries")
            state_key = "index:" + k
            prior = ledger.get(state_key)
            delta = compare_index(prior, items, k)
            delta["checked_at"] = m["checked_at"]
            delta["found"] = len(items)
            with transaction(ledger.db):
                for u, v in items.items():
                    source = "GAZETTE" if k == "DOCUMENT_RSS" else k
                    status = (
                        "TRACKED"
                        if portal_url(u) in configured
                        else "ISSUE_INDEX"
                        if k == "ISSUE_RSS"
                        else "TOPIC_MATCH"
                        if PATTERN.search(fold(label(v)))
                        else "INDEX_ONLY"
                    )
                    ledger.db.execute(
                        """INSERT INTO discovery VALUES(?,?,?,?,?,?)
       ON CONFLICT(source_id,url) DO UPDATE SET last_seen=excluded.last_seen,body=excluded.body,
       status=CASE WHEN discovery.status='TRACKED' THEN 'TRACKED' ELSE excluded.status END""",
                        (source, u, at, at, jsonstr(v), status),
                    )
                ledger.save(state_key, dict(items=items, hash=delta["checksum"], checked_at=m["checked_at"]))
                audit(
                    ledger.db,
                    "INDEX",
                    source=k,
                    current=len(items),
                    new=len(delta["new"]),
                    changed=len(delta["changed"]),
                    not_listed=len(delta["not_listed"]),
                )
            all_diffs.append(delta)
        except Exception as exc:
            errors.append(dict(source_id=k, error=type(exc).__name__, time=now()))
            log(work / "logs/index_errors.jsonl", dict(source=k, at=now(), error=str(exc)[:280]))
    result = dict(at=at, mode=mode, indexes=all_diffs, errors=errors, requests=client.stats["requests"])
    write(work / "interim/latest_discovery.json", result)
    log(work / "logs/discovery.jsonl", result)
    tasks = [
        dict(r) for r in ledger.db.execute("SELECT * FROM discovery WHERE status='TOPIC_MATCH' ORDER BY url")
    ]
    write(work / "review_queue/discovery.json", tasks)
    return dict(
        indexes={
            d["source_id"]: dict(
                found=d["found"],
                new=len(d["new"]),
                changed=len(d["changed"]),
                not_listed=len(d["not_listed"]),
                first=d["initial"],
            )
            for d in all_diffs
        },
        errors=errors,
        requests=result["requests"],
        topic_matches=len(tasks),
    )


def audit_sources(mode, work):
    from connectors.registry import audit as review

    return review(mode, work)


def next_refs(ledger, client, limit):
    """Opt-in acquisition for newly spotted official Gazette and Government pages only."""
    selected = []
    for entry in ledger.db.execute(
        "SELECT * FROM discovery WHERE status='TOPIC_MATCH' AND source_id IN ('GAZETTE','VANBAN') ORDER BY last_seen DESC,url LIMIT ?",
        (max(0, min(limit, client.cfg["batch_size"])),),
    ):
        adapter = ADAPTERS[entry["source_id"]](client)
        try:
            candidate = portal_url(entry["url"])
            _, page = adapter.get(candidate)
            t = page.select_one("h1.title") if entry["source_id"] == "GAZETTE" else page.title
            if not t:
                continue
            m = IDENTIFIER.search(norm(t.text))
            if not m:
                continue
            n = m[0].rstrip("-")
            if ledger.old(docid(n)):
                continue
            selected.append(dict(number=n, url=candidate, source=entry["source_id"]))
        except Exception as exc:
            log(
                ledger.work / "logs/discovery_skips.jsonl",
                dict(url=entry["url"], error=str(exc)[:175], at=now()),
            )
    return selected
