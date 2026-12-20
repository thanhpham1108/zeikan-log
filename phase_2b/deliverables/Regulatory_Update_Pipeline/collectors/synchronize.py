"""Resumable one-shot workflow. Candidate processing and release publication are separate."""

from change_detection.compare import *
from change_detection.ledger import *
from impact_analysis.trace import trace
from collectors.discover import discover, next_refs
from collectors.acquire import run
from connectors.client import Client
from parsers.scan import ocr_public
from retrieval.store import open_index
from normalization.graph import *
from contextlib import contextmanager, closing
from collections import Counter
import time, fcntl, os


@contextmanager
def exclusive(work):
    path = Path(work) / "state"
    path.mkdir(parents=True, exist_ok=True)
    with (path / "work.lock").open("a") as gate:
        try:
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("A local ingestion or export is in progress")
        try:
            yield
        finally:
            fcntl.flock(gate, fcntl.LOCK_UN)


def notify(work, event, config):
    rank = {"LOW": 0, "NORMAL": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    if rank.get(event.get("review_priority", "HIGH"), 2) < rank[config["notification_threshold"]]:
        return
    if config["notification"] == "off":
        return
    if config["notification"] != "local_log_only":
        raise ValueError("External delivery disabled")
    log(
        Path(work) / "logs/local_alerts.jsonl",
        dict(
            at=now(),
            id=event["change_event_id"],
            document=event["document_id"],
            kind=event["change_type"],
            status="LOCAL_ONLY",
        ),
    )


def failed_event(old, new, reason):
    return dict(
        change_event_id=uid("BAD", new["document_id"], new["snapshot"], reason),
        document_id=new["document_id"],
        document_number=new["number"],
        previous_version_id=ver(old) if old else None,
        new_version_id=ver(new),
        previous_content_reference=old["snapshot"] if old else None,
        new_content_reference=new["snapshot"],
        change_type="PARSER_FAILURE",
        change_flags=["PARSER_FAILURE"],
        review_priority="HIGH",
        affected_provisions=[],
        effective_from=new.get("effective"),
        evidence_source=new["url"],
        interpretation_status="PENDING_VERIFICATION",
        detected_at=now(),
        reason=reason,
    )


def process(ledger, doc, lock, *, cfg=None):
    work = ledger.work
    cfg = cfg or policy()
    old = ledger.old(doc["document_id"])
    path = work / "interim/catalog" / (key(doc["number"]) + ".json")
    pinned = lock.get(slug(doc["number"]), {}).get("snapshot")
    if not old and path.exists():
        cached = read(path)
        if cached["snapshot"] != doc["snapshot"]:
            old = cached
    from parsers.grid import run as read_grid, SIGNED_COPY, profile

    grid_needed = any(a.get("sha256") == SIGNED_COPY for a in doc["assets"]) and not profile(work)
    if old and doc["snapshot"] == old["snapshot"] and not grid_needed and struct_path(doc, work).exists():
        with transaction(ledger.db):
            ledger.checkpoint(doc)
            if ledger.get("processing:" + doc["document_id"]) == doc["snapshot"]:
                ledger.db.execute("DELETE FROM checkpoints WHERE key=?", ("processing:" + doc["document_id"],))
            ledger.db.execute("UPDATE discovery SET status='TRACKED' WHERE url=?", (doc["url"],))
        write(path, doc)
        return "REUSED"
    baseline = old is None and doc["snapshot"] == pinned
    changed = not old or old["snapshot"] != doc["snapshot"]
    if changed and not baseline:
        # Hold stale responses before parsing. Resume on the same content hash after a crash.
        with transaction(ledger.db):
            ledger.save("processing:" + doc["document_id"], doc["snapshot"])
            audit(ledger.db, "DOWNLOADED", document=doc["document_id"], digest=doc["snapshot"])
    try:
        if cfg.get("ocr_new_public_sources"):
            ocr_public(doc, work)
            for asset in doc["assets"]:
                if asset["sha256"] == SIGNED_COPY and not profile(work):
                    read_grid(asset, work)
        if grid_needed and not profile(work):
            raise ValueError("Public table review required. Run sync --ocr-public after model verification.")
        path_, cached = prepare(doc, work)
        if not baseline and changed:
            fresh = list(stream(doc, work))
            if not fresh or any(p["verification_status"] == "UNREADABLE" for p in fresh):
                raise ValueError("One or more source pages require public OCR or manual inspection")
            prior = stream(old, work) if old else []
            delta = diff(old, doc, prior, fresh)
            known_dates = (
                temporal(doc)
                if pinned == doc["snapshot"]
                else (doc.get("effective"), None, "UNPROFILED_REVIEW")
            )
            payload = dict(
                document_version_id=ver(doc),
                temporal_hints=known_dates,
                source_url=doc["url"],
                review_needed=True,
                signals=list(candidates(doc, fresh)),
            )
            write(work / "review_queue/candidates" / (ver(doc) + ".json"), payload)
            ledger.observe(delta, doc)
            notify(work, delta, cfg)
            status = "CHANGED" if old else "NEW"
        else:
            if baseline and any(p["verification_status"] == "UNREADABLE" for p in stream(doc, work)):
                raise ValueError("Baseline requires OCR")
            with transaction(ledger.db):
                ledger.checkpoint(doc)
                if baseline:
                    ledger.baseline_recovered(doc)
                audit(
                    ledger.db,
                    "PARSED",
                    document=doc["document_id"],
                    baseline=baseline,
                    snapshot=doc["snapshot"],
                )
            status = "BASELINE" if baseline else "REPARSED"
        write(path, doc)
        ledger.db.execute("UPDATE discovery SET status='TRACKED' WHERE url=?", (doc["url"],))
        ledger.db.execute("DELETE FROM checkpoints WHERE key=?", ("processing:" + doc["document_id"],))
        return status
    except Exception as exc:
        ev = failed_event(old, doc, str(exc)[:180])
        ledger.observe(ev)
        notify(work, ev, cfg)
        raise


def analyze(ledger, root=OUT):
    pending = ledger.pending()
    if not pending:
        ledger.export_events()
        return dict(processed=0, impacts=0, pending=0)
    release = ledger.active()
    basis = Path(release["location"]) if release else Path(root)
    if not (basis / "manifest.json").exists():
        ledger.export_events()
        return dict(
            processed=0,
            impacts=0,
            pending=len(pending),
            reason="Chờ bộ nền. Các tài liệu thay đổi đã được đánh dấu.",
        )
    entities = 0
    records = set()
    with closing(open_index(basis, ledger.work)) as db:
        for entry in pending:
            result = trace(entry, db, dependencies=ledger.dependent)
            if ledger.assessed(entry, result):
                entities += len(result)
                records.update(r["entity_id"] for r in result if r["entity_type"] == "HS_RECORD")
    ledger.export_events()
    return dict(
        processed=len(pending), impacts=entities, affected_hs=len(records), pending=len(ledger.pending())
    )


def run_sync(
    ledger,
    mode="incremental",
    *,
    root=OUT,
    check_index=False,
    include_discovered=0,
    number=None,
    refs=None,
    settings=None,
    force_all=False,
):
    cfg = settings or policy()
    t0 = time.perf_counter()
    work = ledger.work
    rid = ledger.new_run(mode)
    stats = Counter()
    errors = []
    client = Client(mode, work, cfg)
    lock = read(CFG / "evidence_lock.json")
    refs = refs if refs is not None else read(CFG / "documents.json")
    report = {}
    if check_index:
        report = discover(ledger, mode, client)
        errors.extend(report.get("errors", []))
    else:
        if not (work / "SOURCE_REGISTRY.json").exists():
            report = discover(ledger, mode, client)
            errors.extend(report.get("errors", []))
    refs = {x["number"]: x for x in refs}
    for r in ledger.db.execute("SELECT doc_json FROM heads"):
        saved = json.loads(r[0])
        refs.setdefault(
            saved["number"], dict(number=saved["number"], url=saved["url"], source=saved["source_id"])
        )
    if include_discovered:
        for r in next_refs(ledger, client, include_discovered):
            refs.setdefault(r["number"], r)
    if number:
        if number not in refs:
            raise ValueError("Unknown configured document")
        refs = {number: refs[number]}
    # Budget pressure favors work left behind last time. No repeated zero-progress prefix.
    order = sorted(refs.values(), key=lambda r: (ledger.get("pass:" + r["number"], "0"), r["number"]))
    for j in range(0, len(order), cfg["batch_size"]):
        batch = order[j : j + cfg["batch_size"]]
        if mode not in ("offline", "fill") and client.stats["requests"] >= cfg["request_budget"]:
            errors.append(dict(reason="BUDGET", remaining=len(order) - j))
            break
        collected, issues, _ = run(batch, mode, work, cfg, staging=True, client=client, quiet=True)
        errors += issues
        for n in sorted(collected):
            doc = collected[n]
            try:
                status = process(ledger, doc, lock, cfg=cfg)
                stats[status] += 1
                ledger.save("pass:" + n, doc["page"]["checked_at"])
            except Exception as exc:
                errors.append(dict(number=n, reason=type(exc).__name__, error=str(exc)[:165]))
                log(work / "logs/parse_errors.jsonl", dict(number=n, at=now(), message=str(exc)[:360]))
    result = dict(
        run_id=rid,
        mode=mode,
        index=report,
        total_documents=len(refs),
        documents=sum(stats.values()),
        dispositions=dict(stats),
        http=dict(client.stats),
        failures=len(errors),
        errors=errors[:8],
        seconds=round(time.perf_counter() - t0, 4),
        llm_calls=0,
    )
    if force_all:
        result["reconciliation"] = "CHECKED_ALL_SELECTED" if not errors else "PARTIAL"
    result["analysis"] = analyze(ledger, root)
    result["seconds"] = round(time.perf_counter() - t0, 4)
    ledger.finish(rid, result)
    return result
