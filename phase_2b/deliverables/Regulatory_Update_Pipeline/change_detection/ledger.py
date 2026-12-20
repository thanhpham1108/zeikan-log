"""Local staging and audit ledger. Only a recorded human decision may advance an active pointer."""

from regbase import *
from dataset_io import checksum_tree, moment
from contextlib import contextmanager, closing
import sqlite3, shutil
from collections import Counter
from pathlib import Path

DDL = """
PRAGMA foreign_keys=ON;
PRAGMA synchronous=FULL;
CREATE TABLE IF NOT EXISTS heads(document_id TEXT PRIMARY KEY,snapshot TEXT NOT NULL,doc_json TEXT NOT NULL,seen_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history(document_id TEXT NOT NULL,snapshot TEXT NOT NULL,doc_json TEXT NOT NULL,first_seen TEXT NOT NULL,PRIMARY KEY(document_id,snapshot));
CREATE TABLE IF NOT EXISTS observations(seq INTEGER PRIMARY KEY AUTOINCREMENT,document_id TEXT NOT NULL,snapshot TEXT NOT NULL,doc_json TEXT NOT NULL,seen_at TEXT NOT NULL, FOREIGN KEY(document_id,snapshot) REFERENCES history(document_id,snapshot));
CREATE INDEX IF NOT EXISTS observations_lookup ON observations(document_id,seen_at DESC,seq DESC);
CREATE TABLE IF NOT EXISTS updates(id TEXT PRIMARY KEY,document_id TEXT NOT NULL,detected_at TEXT,priority TEXT,status TEXT NOT NULL,details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS impacts(change_id TEXT REFERENCES updates(id),entity_type TEXT,entity_id TEXT,details TEXT,PRIMARY KEY(change_id,entity_type,entity_id));
CREATE TABLE IF NOT EXISTS holds(change_id TEXT REFERENCES updates(id),entity_type TEXT,entity_id TEXT,marked_at TEXT,cleared_at TEXT,PRIMARY KEY(change_id,entity_type,entity_id));
CREATE INDEX IF NOT EXISTS holds_open ON holds(entity_type,entity_id,cleared_at);
CREATE TABLE IF NOT EXISTS cache(cache_key TEXT PRIMARY KEY,answer_hash TEXT NOT NULL,valid INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS dependencies(cache_key TEXT REFERENCES cache(cache_key),entity_type TEXT,entity_id TEXT,PRIMARY KEY(cache_key,entity_type,entity_id));
CREATE INDEX IF NOT EXISTS deps ON dependencies(entity_type,entity_id);
CREATE TABLE IF NOT EXISTS releases(digest TEXT PRIMARY KEY,version TEXT,location TEXT,status TEXT,staged_at TEXT,reviewed_at TEXT,reviewer TEXT,review_evidence TEXT,approved_rules TEXT,available_on TEXT,published_at TEXT);
CREATE TABLE IF NOT EXISTS pointer(slot INTEGER PRIMARY KEY CHECK(slot=1),digest TEXT REFERENCES releases(digest));
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,stamp TEXT NOT NULL,action TEXT NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sync_runs(run_id TEXT PRIMARY KEY,started TEXT,ended TEXT,state TEXT,details TEXT);
CREATE TABLE IF NOT EXISTS discovery(source_id TEXT,url TEXT,first_seen TEXT,last_seen TEXT,body TEXT,status TEXT,PRIMARY KEY(source_id,url));
CREATE TABLE IF NOT EXISTS checkpoints(key TEXT PRIMARY KEY,value TEXT);
"""


def audit(db, action, **details):
    db.execute("INSERT INTO audit(stamp,action,payload) VALUES(?,?,?)", (now(), action, jsonstr(details)))


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise


class Ledger:
    def __init__(self, work=WORK):
        self.work = Path(work)
        self.folder = self.work / "state"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "ledger.sqlite", timeout=20, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(DDL)
        # Migrate once. Snapshot identity is content-based, observations retain A→B→A.
        with transaction(self.db):
            if not self.get("timeline_migrated"):
                self.db.execute(
                    "INSERT INTO observations(document_id,snapshot,doc_json,seen_at) SELECT document_id,snapshot,doc_json,first_seen FROM history ORDER BY first_seen"
                )
                self.save("timeline_migrated", True)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.db.close()

    def one(self, q, *args):
        x = self.db.execute(q, args).fetchone()
        return dict(x) if x else None

    def get(self, key, default=None):
        r = self.one("SELECT value FROM checkpoints WHERE key=?", key)
        return json.loads(r["value"]) if r else default

    def save(self, key, obj):
        self.db.execute(
            "INSERT INTO checkpoints VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, jsonstr(obj)),
        )

    def old(self, ident):
        r = self.one("SELECT doc_json FROM heads WHERE document_id=?", ident)
        return json.loads(r["doc_json"]) if r else None

    def evidence(self, document_id, at=None):
        if not at:
            return self.old(document_id)
        r = self.one(
            "SELECT doc_json FROM observations WHERE document_id=? AND seen_at<=? ORDER BY seen_at DESC,seq DESC LIMIT 1",
            document_id,
            at,
        )
        return json.loads(r["doc_json"]) if r else None

    def checkpoint(self, doc):
        stamp = now()
        d = doc["document_id"]
        s = doc["snapshot"]
        body = jsonstr(doc)
        self.db.execute("INSERT OR IGNORE INTO history VALUES(?,?,?,?)", (d, s, body, stamp))
        head = self.one("SELECT snapshot FROM heads WHERE document_id=?", d)
        if not head or head["snapshot"] != s:
            self.db.execute(
                "INSERT INTO observations(document_id,snapshot,doc_json,seen_at) VALUES(?,?,?,?)",
                (d, s, body, stamp),
            )
        self.db.execute(
            "INSERT INTO heads VALUES(?,?,?,?) ON CONFLICT(document_id) DO UPDATE SET snapshot=excluded.snapshot,doc_json=excluded.doc_json,seen_at=excluded.seen_at",
            (d, s, body, stamp),
        )

    def new_run(self, mode):
        t = now()
        ident = uid("RUN", t, mode)
        with transaction(self.db):
            self.db.execute("UPDATE sync_runs SET state='INTERRUPTED',ended=? WHERE state='RUNNING'", (t,))
            self.db.execute(
                "INSERT INTO sync_runs VALUES(?,?,?,?,?)", (ident, t, None, "RUNNING", jsonstr({"mode": mode}))
            )
            audit(self.db, "START", run=ident, mode=mode)
        return ident

    def finish(self, ident, result):
        status = "PARTIAL" if result.get("failures") else "OK"
        with transaction(self.db):
            self.db.execute(
                "UPDATE sync_runs SET ended=?,state=?,details=? WHERE run_id=?",
                (now(), status, jsonstr(result), ident),
            )
            audit(self.db, "SYNC_" + status, run=ident)

    def recovering(self):
        return bool(
            self.one("SELECT 1 FROM checkpoints WHERE key LIKE 'processing:%' LIMIT 1")
            or self.one("SELECT 1 FROM updates WHERE status='CHANGE_DETECTED' LIMIT 1")
        )

    def cache_valid(self, key_):
        if self.recovering():
            return False
        return bool(
            self.one(
                """SELECT 1 FROM cache c WHERE c.cache_key=? AND c.valid=1
   AND NOT EXISTS(SELECT 1 FROM holds h WHERE h.cleared_at IS NULL AND
    (h.entity_type IN ('ALL','UNBOUNDED_CHANGE') OR EXISTS(SELECT 1 FROM dependencies d WHERE d.cache_key=c.cache_key AND d.entity_type=h.entity_type AND d.entity_id=h.entity_id)))""",
                key_,
            )
        )

    def baseline_recovered(self, doc):
        # Only a failed read of the identical pinned initial file. Never close legal changes here.
        pinned = {d["number"]: d["snapshot"] for d in read(CFG / "evidence_lock.json").values()}
        if pinned.get(doc["number"]) != doc["snapshot"]:
            return
        for row in list(
            self.db.execute(
                "SELECT id,details FROM updates WHERE document_id=? AND status IN ('CHANGE_DETECTED','PENDING_VERIFICATION')",
                (doc["document_id"],),
            )
        ):
            details = json.loads(row["details"])
            if (
                details.get("change_type") == "PARSER_FAILURE"
                and not details.get("previous_version_id")
                and details.get("new_content_reference") == doc["snapshot"]
            ):
                self.db.execute("UPDATE updates SET status='PARSER_RECOVERED' WHERE id=?", (row["id"],))
                self.db.execute("UPDATE holds SET cleared_at=? WHERE change_id=?", (now(), row["id"]))
                audit(self.db, "TECHNICAL_RECOVERY", document=doc["document_id"], event=row["id"])

    def register_cache(self, key_, hash_, dependencies):
        with transaction(self.db):
            dependencies = set(dependencies)
            if self.recovering() or not dependencies:
                raise ValueError("Pending analysis or missing dependencies")
            self.db.execute(
                "INSERT INTO cache VALUES(?,?,1) ON CONFLICT(cache_key) DO UPDATE SET answer_hash=excluded.answer_hash,valid=1",
                (key_, hash_),
            )
            self.db.execute("DELETE FROM dependencies WHERE cache_key=?", (key_,))
            for t, x in set(dependencies):
                if self.one(
                    "SELECT 1 FROM holds WHERE (entity_type=? AND entity_id=? OR entity_type IN ('ALL','UNBOUNDED_CHANGE')) AND cleared_at IS NULL",
                    t,
                    x,
                ):
                    raise ValueError("Blocked dependency")
                self.db.execute("INSERT INTO dependencies VALUES(?,?,?)", (key_, t, x))

    def dependent(self, kind_, ident):
        return [
            row[0]
            for row in self.db.execute(
                "SELECT cache_key FROM dependencies WHERE entity_type=? AND entity_id=?", (kind_, ident)
            )
        ]

    def observe(self, event, doc=None):
        # Fence before analysis. A crash cannot leave a cache presented as current.
        t = now()
        eid = event["change_event_id"]
        d = event["document_id"]
        with transaction(self.db):
            row = self.one("SELECT status FROM updates WHERE id=?", eid)
            if doc and row:
                head = self.one(
                    "SELECT snapshot,seq FROM observations WHERE document_id=? ORDER BY seq DESC LIMIT 1", d
                )
                if head and head["snapshot"] != doc["snapshot"]:
                    eid = uid("CHANGE", eid, head["seq"])
                    event["change_event_id"] = eid
                    row = self.one("SELECT status FROM updates WHERE id=?", eid)
            if not row:
                self.db.execute(
                    "INSERT INTO updates VALUES(?,?,?,?,?,?)",
                    (eid, d, event["detected_at"], event["review_priority"], "CHANGE_DETECTED", jsonstr(event)),
                )
                self.db.execute("INSERT INTO holds VALUES(?,'DOCUMENT',?,?,NULL)", (eid, d, t))
                if "NEW_DOCUMENT" in event["change_flags"] or "PARSER_FAILURE" in event["change_flags"]:
                    self.db.execute("INSERT INTO holds VALUES(?,'UNBOUNDED_CHANGE',?,?,NULL)", (eid, d, t))
                audit(self.db, "CHANGE_DETECTED", event=eid, document=d)
            if doc:
                self.checkpoint(doc)
        return row is None

    def assessed(self, event, impacts):
        eid = event["change_event_id"]
        t = now()
        with transaction(self.db):
            meta = self.one("SELECT status FROM updates WHERE id=?", eid)
            if not meta:
                raise KeyError(eid)
            if meta["status"] != "CHANGE_DETECTED":
                return False
            self.db.execute("DELETE FROM holds WHERE change_id=?", (eid,))
            for v in impacts:
                ty = v["entity_type"]
                x = v["entity_id"]
                self.db.execute("INSERT OR IGNORE INTO impacts VALUES(?,?,?,?)", (eid, ty, x, jsonstr(v)))
                if ty in (
                    "PROVISION",
                    "DOCUMENT",
                    "SCOPE",
                    "MAPPING",
                    "RULE_HS",
                    "RULE_VERSION",
                    "RULE",
                    "UNBOUNDED_CHANGE",
                    "ALL",
                ):
                    self.db.execute("INSERT OR IGNORE INTO holds VALUES(?,?,?,?,NULL)", (eid, ty, x, t))
                if ty == "CACHED_ANSWER":
                    self.db.execute("UPDATE cache SET valid=0 WHERE cache_key=?", (x,))
                if ty in ("UNBOUNDED_CHANGE", "ALL"):
                    self.db.execute("UPDATE cache SET valid=0")
                if ty in ("RULE_VERSION", "MAPPING", "SCOPE", "RULE_HS", "DOCUMENT", "HS_RECORD", "PROVISION"):
                    self.db.execute(
                        "UPDATE cache SET valid=0 WHERE cache_key IN (SELECT cache_key FROM dependencies WHERE entity_type=? AND entity_id=?)",
                        (ty, x),
                    )
            self.db.execute("UPDATE updates SET status='PENDING_VERIFICATION' WHERE id=?", (eid,))
            audit(self.db, "IMPACT_ANALYZED", event=eid, impacts=len(impacts))
        return True

    def pending(self):
        return [
            json.loads(x[0])
            for x in self.db.execute(
                "SELECT details FROM updates WHERE status='CHANGE_DETECTED' ORDER BY detected_at"
            )
        ]

    def export_events(self):
        path = self.work / "review_queue"
        path.mkdir(parents=True, exist_ok=True)
        for table in ("updates", "impacts"):
            tmp = path / (table + ".tmp")
            with tmp.open("w") as f:
                for row in self.db.execute("SELECT * FROM " + table + " ORDER BY rowid"):
                    a = dict(row)
                    d = json.loads(a.pop("details"))
                    f.write(jsonstr(dict(d, **a)) + "\n")
            tmp.replace(path / (table + ".jsonl"))

    def stage(self, path, *, checked=False):
        from validation.integrity import integrity

        src = Path(path)
        m = read(src / "manifest.json")
        if not m:
            raise ValueError("Missing manifest")
        if not checked:
            integrity(src)
        h = filehash(src / "manifest.json")
        out = self.folder / "releases" / h
        if not out.exists():
            out.parent.mkdir(exist_ok=True)
            tmp = out.with_name(h + ".copy-" + str(os.getpid()))
            if tmp.exists():
                shutil.rmtree(tmp)
            shutil.copytree(src, tmp)
            if checksum_tree(tmp) != m["files"] or filehash(tmp / "manifest.json") != h:
                raise ValueError("Snapshot checksum mismatch")
            tmp.rename(out)
        with transaction(self.db):
            count = self.db.execute(
                "INSERT OR IGNORE INTO releases(digest,version,location,status,staged_at) VALUES(?,?,?,?,?)",
                (h, m["dataset_version"], str(out), "PENDING_VERIFICATION", now()),
            ).rowcount
            if count:
                audit(self.db, "STAGED", digest=h, version=m["dataset_version"])
        return h

    def release(self, ref):
        x = self.one("SELECT * FROM releases WHERE digest=?", ref)
        if not x:
            raise KeyError(ref)
        root = Path(x["location"])
        if (
            filehash(root / "manifest.json") != ref
            or checksum_tree(root) != read(root / "manifest.json")["files"]
        ):
            raise ValueError("Immutable snapshot changed")
        return x

    def active(self):
        return self.one("SELECT r.* FROM pointer p JOIN releases r USING(digest) WHERE slot=1")

    def review(
        self, ref, reviewer, evidence, approved_rules, *, accept=False, confirm=False, available_on=None
    ):
        from dataset_io import rows

        x = self.release(ref)
        source = Path(x["location"])
        if not confirm or not norm(reviewer) or not norm(evidence):
            raise ValueError("Explicit accountable reviewer and evidence required")
        codes = set(approved_rules)
        if accept and not codes:
            raise ValueError("Review scope is required")
        if accept:
            eligible = {
                r["rule_code"]
                for r in rows(source, "regulatory_rules")
                if r["effective_from"]
                and r["requirement_type"] not in ("LAYOUT_CHECK", "INVESTIGATION")
                and r["temporal_status"] != "SUSPENDED_RECHECK"
            }
            if not codes <= eligible:
                raise ValueError("Unknown or ineligible rule")
        start = date.fromisoformat(available_on or today()).isoformat()
        with transaction(self.db):
            state = "VERIFIED" if accept else "REJECTED"
            cur = self.db.execute(
                "UPDATE releases SET reviewer=?,review_evidence=?,reviewed_at=?,approved_rules=?,status=?,available_on=? WHERE digest=? AND status='PENDING_VERIFICATION'",
                (reviewer, evidence, now(), jsonstr(sorted(codes)), state, start, ref),
            )
            if not cur.rowcount:
                raise ValueError("Release already decided")
            audit(
                self.db,
                state,
                digest=ref,
                reviewer=reviewer,
                evidence=evidence,
                scope=sorted(codes),
                available_on=start,
            )
        return state

    def _switch(self, ref, rollback=False, day=None):
        x = self.release(ref)
        when = day or today()
        with transaction(self.db):
            actual = self.one("SELECT * FROM releases WHERE digest=?", ref)
            allowed = ("SUPERSEDED",) if rollback else ("VERIFIED", "SCHEDULED")
            if actual["status"] not in allowed or not actual["reviewer"]:
                raise ValueError("No approved release in required state")
            if actual["available_on"] > when:
                if rollback:
                    raise ValueError("Not yet active")
                self.db.execute("UPDATE releases SET status='SCHEDULED' WHERE digest=?", (ref,))
                audit(self.db, "SCHEDULED", digest=ref)
                return "SCHEDULED"
            prior = self.active()
            self.db.execute("UPDATE releases SET status='SUPERSEDED' WHERE status='ACTIVE'")
            self.db.execute("UPDATE releases SET status='ACTIVE',published_at=? WHERE digest=?", (now(), ref))
            self.db.execute(
                "INSERT INTO pointer VALUES(1,?) ON CONFLICT(slot) DO UPDATE SET digest=excluded.digest", (ref,)
            )
            self.db.execute("UPDATE cache SET valid=0")
            if rollback:
                self.db.execute("UPDATE holds SET cleared_at=NULL WHERE cleared_at IS NOT NULL")
                self.db.execute("UPDATE updates SET status='PENDING_VERIFICATION' WHERE status='VERIFIED'")
            audit(
                self.db,
                "ROLLBACK" if rollback else "ACTIVE",
                digest=ref,
                prior=prior["digest"] if prior else None,
            )
        return "ACTIVE"

    def publish(self, ref):
        return self._switch(ref)

    def rollback(self, ref):
        return self._switch(ref, True)

    def activate_due(self):
        due = list(
            self.db.execute(
                "SELECT digest FROM releases WHERE status='SCHEDULED' AND available_on<=? ORDER BY available_on,reviewed_at",
                (today(),),
            )
        )
        for row in due:
            self.publish(row[0])
        return len(due)

    def compare(self, first, second):
        a, b = [read(Path(self.release(i)["location"]) / "manifest.json") for i in (first, second)]
        return dict(
            first=first,
            second=second,
            changed_files=sorted(
                k for k in set(a["files"]) | set(b["files"]) if a["files"].get(k) != b["files"].get(k)
            ),
            deltas={
                k: b["counts"].get(k, 0) - a["counts"].get(k, 0)
                for k in set(a["counts"]) | set(b["counts"])
                if a["counts"].get(k) != b["counts"].get(k)
            },
        )

    def resolve(self, change_id, reviewer, evidence, ref, *, confirm=False):
        if not confirm or not norm(reviewer) or not norm(evidence):
            raise ValueError("Review evidence required")
        meta = self.one("SELECT * FROM updates WHERE id=?", change_id)
        if not meta:
            raise KeyError(change_id)
        if meta["status"] != "PENDING_VERIFICATION":
            raise ValueError("Analyze first")
        snapshot = self.release(ref)
        if snapshot["status"] != "ACTIVE":
            raise ValueError("Only an active reviewed snapshot")
        source = json.loads(meta["details"])
        if source.get("new_content_reference") not in {
            v["snapshot"] for v in read(Path(snapshot["location"]) / "metadata/source_lock.json").values()
        }:
            raise ValueError("Revised document missing in selected snapshot")
        from dataset_io import rows

        affected = {
            x[0]
            for x in self.db.execute(
                "SELECT entity_id FROM impacts WHERE change_id=? AND entity_type IN ('RULE_VERSION','RULE_SCOPE_REVIEW')",
                (change_id,),
            )
        }
        approved = set(json.loads(snapshot["approved_rules"]))
        if affected:
            old_codes = set()
            for path in [Path(v[0]) for v in self.db.execute("SELECT location FROM releases")] + [OUT]:
                if (path / "parquet/regulatory_rules.parquet").is_file():
                    for r in rows(path, "regulatory_rules"):
                        if r["rule_version_id"] in affected:
                            old_codes.add(r["rule_code"])
                            affected.discard(r["rule_version_id"])
            if affected or not old_codes <= approved:
                raise ValueError("Affected scope not covered by review")
        with transaction(self.db):
            self.db.execute("UPDATE updates SET status='VERIFIED' WHERE id=?", (change_id,))
            self.db.execute("UPDATE holds SET cleared_at=? WHERE change_id=?", (now(), change_id))
            audit(self.db, "VERIFIED_CHANGE", digest=ref, event=change_id, reviewer=reviewer, evidence=evidence)

    def verified_lookup(self, code, direction, **kwargs):
        from retrieval.query import Research

        a = self.active()
        if not a:
            return {"status": "NO_ACTIVE_RELEASE", "verified_requirements": []}
        x = self.release(a["digest"])
        allowed = set(json.loads(x["approved_rules"]))
        kwargs.pop("as_known_at", None)
        kwargs.setdefault("at", today())
        with Research(Path(x["location"]), self.work) as repo:
            # Look across all controls on this transaction before applying display filters.
            wanted = kwargs.pop("rule_code", None)
            domain = kwargs.pop("domain", None)
            general = kwargs.pop("include_general", True)
            res = repo.get_regulations_by_hs_code(code, direction, **kwargs)
            if res["conflicts"]:
                return dict(
                    status="REQUIRES_EXPERT_REVIEW",
                    verified_requirements=[],
                    conflicts=res["conflicts"],
                    release=a["digest"],
                    scope=sorted(allowed),
                    notice_vi=res["conflicts"][0]["notice_vi"],
                )
            results = [
                r
                for r in res["results"]
                if r["rule_code"] in allowed
                and (not wanted or r["rule_code"] == wanted)
                and (not domain or r["domain_id"] == domain)
                and (general or r["scope_id"] is not None)
                and r["evaluation"] == "APPLICABLE"
                and not r["issues"]
                and not r["review_fields"]
            ]
            out = []
            for r in results:
                missing_docs = [
                    d["type_code"]
                    for d in r["documents"]
                    if d["evaluation"] in ("INSUFFICIENT_INFORMATION", "REQUIRES_EXPERT_REVIEW")
                ]
                if missing_docs:
                    continue
                v = dict(
                    r,
                    documents=[d for d in r["documents"] if d["evaluation"] == "APPLICABLE"],
                    approval_reference=x["review_evidence"],
                    reviewed_at=x["reviewed_at"],
                    status="APPROVED_SCOPE_MATCH",
                )
                out.append(v)
            return dict(
                status="APPROVED_SCOPE_MATCH" if out else "REQUIRES_EXPERT_REVIEW",
                verified_requirements=out,
                release=a["digest"],
                scope=sorted(allowed),
                notice_vi="Kết quả chỉ trong phạm vi phê duyệt. Không kết luận thay cơ quan có thẩm quyền.",
            )
