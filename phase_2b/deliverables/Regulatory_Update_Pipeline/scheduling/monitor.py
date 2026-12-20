"""Status from local observations. This module never installs a scheduler."""

from change_detection.ledger import *
from normalization.registry import registry
from normalization.structure import catalog
from collectors.synchronize import run_sync, analyze
from validation.integrity import integrity
from collections import Counter


def status(l, root=OUT):
    times = now()
    cfg = policy()
    work = l.work
    inventory = registry(work) if (work / "SOURCE_REGISTRY.json").exists() else []
    versions = catalog(work)
    manifest = read(Path(root) / "manifest.json", {})
    current = l.active()
    last = l.one("SELECT * FROM sync_runs ORDER BY started DESC LIMIT 1")
    success = l.one("SELECT * FROM sync_runs WHERE state='OK' ORDER BY started DESC LIMIT 1")
    online = l.one(
        """SELECT ended,details FROM sync_runs WHERE state='OK' AND json_extract(details,'$.mode') IN ('incremental','refresh','fill') AND COALESCE(json_extract(details,'$.http.requests'),0)>0 ORDER BY started DESC LIMIT 1"""
    )

    def number(q):
        return l.db.execute(q).fetchone()[0]

    affected = number(
        "SELECT count(DISTINCT entity_id) FROM impacts JOIN updates ON updates.id=impacts.change_id WHERE entity_type='HS_RECORD' AND updates.status NOT IN ('VERIFIED','PARSER_RECOVERED')"
    )
    wait = number("SELECT count(*) FROM updates WHERE status NOT IN ('VERIFIED','PARSER_RECOVERED')")
    dbstale = number("SELECT count(*) FROM holds WHERE cleared_at IS NULL")
    info = l.one("SELECT document_id,seen_at AS detected_at FROM observations ORDER BY seq DESC LIMIT 1")
    sources = {}
    bad = []
    stale = []
    for v in inventory:
        name = v["source_id"]
        at = v["checked_at"]
        index = l.get("index:" + name, {})
        if index.get("checked_at") and index["checked_at"] > at:
            at = index["checked_at"]
        old = (moment(times) - moment(at)).total_seconds() > 3600 * cfg["stale_hours"]
        if v["availability"] != "REACHABLE":
            bad.append(name)
        if old:
            stale.append(name)
        sources[name] = dict(availability=v["availability"], last_checked=at, stale=old)
    latest = max(versions, key=lambda d: d.get("signed") or "") if versions else None
    data = dict(
        timestamp=times,
        last_online_sync=online["ended"] if online else None,
        last_mode=json.loads(last["details"]).get("mode") if last else None,
        last_successful_sync=success["ended"] if success else None,
        last_attempt=last["started"] if last else None,
        last_status=last["state"] if last else "NOT_RUN",
        last_run_id=last["run_id"] if last else None,
        source_availability=sources,
        stale_sources=stale,
        unavailable_sources=bad,
        latest_signed_document=latest["number"] if latest else None,
        latest_detected=info,
        documents=len(versions),
        changes=number("SELECT count(*) FROM updates"),
        last_detected_changes=sum(
            1 for x in l.db.execute("SELECT id FROM updates WHERE detected_at>=?", (last["started"],))
        )
        if last
        else 0,
        pending_review=wait,
        processing=number("SELECT COUNT(*) FROM checkpoints WHERE key LIKE 'processing:%'"),
        technical_recoveries=number("SELECT COUNT(*) FROM updates WHERE status='PARSER_RECOVERED'"),
        review_questions=manifest.get("counts", {}).get("review_queue"),
        candidate_rules=manifest.get("counts", {}).get("regulatory_rules"),
        failed_records=json.loads(last["details"]).get("failures", 0) if last else None,
        held_dependencies=dbstale,
        affected_hs=affected,
        discovered_urls=number("SELECT COUNT(*) FROM discovery"),
        new_topic_matches=number("SELECT COUNT(*) FROM discovery WHERE status='TOPIC_MATCH'"),
        staging_datasets=number("SELECT COUNT(*) FROM releases WHERE status='PENDING_VERIFICATION'"),
        active_version=current["version"] if current else None,
        active_digest=current["digest"] if current else None,
        research_version=manifest.get("dataset_version"),
        scheduled=number("SELECT count(*) FROM releases WHERE status='SCHEDULED'"),
        schedule_installed_by_pipeline=False,
        active_monitoring=False,
        notification=cfg["notification"],
    )
    write(work / "checkpoints/status.json", data)
    return data


def once(l, mode, root=OUT, *, coverage=False, include_discovered=0, settings=None):
    report = run_sync(
        l,
        mode,
        root=root,
        check_index=True,
        include_discovered=include_discovered,
        force_all=mode == "refresh",
        settings=settings,
    )
    out = dict(sync=report)
    if coverage:
        out["audit"] = integrity(root)
    out["status"] = status(l, root)
    return out
