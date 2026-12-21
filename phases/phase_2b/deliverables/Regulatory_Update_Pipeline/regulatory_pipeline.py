"""Local command line. This application never starts a daemon or writes to a remote database."""

from regbase import *
import argparse, sys
from contextlib import nullcontext
from collectors.discover import discover
from collectors.synchronize import run_sync, analyze, exclusive
from change_detection.ledger import Ledger
from normalization.release import export
from retrieval.store import init_index
from retrieval.query import Research
from scheduling.monitor import status, once
from validation.integrity import integrity


def obj(s):
    v = json.loads(s)
    if not isinstance(v, dict):
        raise argparse.ArgumentTypeError("Cần một JSON object.")
    return v


def parser():
    p = argparse.ArgumentParser(description="Tra cứu và cập nhật bộ nghiên cứu hải quan cục bộ.")
    group = p.add_subparsers(dest="command", required=True)
    for cmd in ("discover", "sync", "check-updates", "once"):
        sub = group.add_parser(cmd)
        choice = sub.add_mutually_exclusive_group()
        for mode in ("incremental", "offline", "refresh", "fill"):
            choice.add_argument("--" + mode, action="store_const", const=mode, dest="mode")
        if cmd == "discover":
            sub.add_argument("--probe", action="store_true")
        else:
            sub.add_argument(
                "--ocr-public",
                action="store_true",
                help="OCR cục bộ tệp quy định công khai đã thu thập. Cần Tesseract và dữ liệu ngôn ngữ đã khóa.",
            )
            sub.add_argument("--include-discovered", type=int, default=0, metavar="N")
            if cmd == "once":
                sub.add_argument("--coverage", action="store_true")
            else:
                sub.add_argument("--number")
                if cmd == "sync":
                    sub.add_argument("--all", action="store_true")
    for c in ("analyze-impact", "status", "activate-due"):
        group.add_parser(c)
    v = group.add_parser("validate")
    v.add_argument("--raw", action="store_true", help="Kiểm tra cả các tệp gốc đã lưu cục bộ.")
    ex = group.add_parser("export")
    ex.add_argument("--force", action="store_true")
    ex.add_argument("--version", default=VERSION)
    ex.add_argument("--as-of", default=CUTOFF)
    ex.add_argument("--allow-incomplete", action="store_true")
    group.add_parser("index").add_argument("--force", action="store_true")
    q = group.add_parser("query")
    q.add_argument(
        "kind",
        choices=[
            "regulations",
            "rules",
            "documents",
            "missing",
            "search",
            "commodity",
            "history",
            "validity",
            "recent",
            "verified",
        ],
    )
    for name in [
        "hs",
        "at",
        "as-known-at",
        "number",
        "article",
        "clause",
        "appendix",
        "domain",
        "document-type",
        "cas",
        "rule",
        "role",
        "since",
        "text",
    ]:
        q.add_argument("--" + name)
    q.add_argument("--direction", choices=["IMPORT", "EXPORT"])
    q.add_argument("--limit", type=int, default=15)
    for k in ["facts", "scope-matches", "rule-facts"]:
        q.add_argument("--" + k, type=obj, default={})
    for k in ("direct-only", "include-unmapped", "include-historical", "include-baseline", "brief"):
        q.add_argument("--" + k, action="store_true")
    group.add_parser("stage").add_argument("--path", type=Path, default=OUT)
    for c in ["review", "resolve", "publish", "rollback"]:
        z = group.add_parser(c)
        z.add_argument("digest")
        if c in ["review", "resolve"]:
            z.add_argument("--reviewer", required=True)
            z.add_argument("--evidence", required=True)
            z.add_argument("--confirm", action="store_true", required=True)
            if c == "resolve":
                z.add_argument("--event", required=True)
            else:
                z.add_argument("--rule", action="append", default=[])
                z.add_argument("--available-on")
                choice = z.add_mutually_exclusive_group(required=True)
                choice.add_argument("--accept", action="store_true")
                choice.add_argument("--reject", action="store_true")
    z = group.add_parser("compare")
    z.add_argument("first")
    z.add_argument("second")
    return p


def query(l, a):
    kw = dict(
        at=a.at,
        domain=a.domain,
        rule_code=a.rule,
        include_general=not a.direct_only,
        include_unmapped=a.include_unmapped,
        facts=a.facts,
        rule_facts=a.rule_facts,
        scope_matches=a.scope_matches,
        with_evidence=not a.brief,
    )
    if a.kind == "verified":
        if a.as_known_at:
            raise ValueError("Chỉ tra bản phê duyệt đang hoạt động.")
        kw["at"] = a.at or today()
        return l.verified_lookup(a.hs, a.direction, **kw)
    with Research(OUT, WORK, as_known_at=a.as_known_at) as repo:
        if a.kind == "commodity":
            return repo.find_commodities(a.text or "", a.limit)
        if a.kind == "search":
            return repo.search(
                a.text,
                number=a.number,
                article=a.article,
                clause=a.clause,
                appendix=a.appendix,
                domain=a.domain,
                document_type=a.document_type,
                at=a.at,
                cas=a.cas,
                limit=a.limit,
                include_historical=a.include_historical,
            )
        if a.kind == "recent":
            return repo.get_recent_regulatory_changes(
                since=a.since, limit=a.limit, include_baseline=a.include_baseline
            )
        if a.kind in ("validity", "history") and not a.number:
            raise ValueError("Cần số hiệu văn bản.")
        if a.kind == "history":
            return repo.get_regulation_history(a.number, limit=a.limit)
        if a.kind == "validity":
            return repo.check_regulation_validity(a.number, at=a.at)
        if a.kind == "documents":
            return repo.get_required_documents(a.hs, a.direction, role=a.role, **kw)
        op = {
            "rules": repo.get_applicable_rules,
            "missing": repo.get_missing_applicability_conditions,
            "regulations": repo.get_regulations_by_hs_code,
        }[a.kind]
        return op(a.hs, a.direction, **kw)


def execute(a, l):
    cmd = a.command
    if cmd in ("discover", "sync", "check-updates", "once"):
        full = getattr(a, "all", False)
        mode = a.mode or ("refresh" if full else "incremental")
        n = getattr(a, "include_discovered", 0)
        if n < 0 or n > policy()["batch_size"]:
            raise ValueError("Giới hạn phát hiện vượt kích thước lô.")
        if full and (a.number or mode == "incremental"):
            raise ValueError("Chọn một chế độ đồng bộ.")
        if cmd == "discover":
            return discover(l, mode, probe=a.probe)
        cfg = policy()
        if a.ocr_public:
            cfg["ocr_new_public_sources"] = True
        if cmd == "once":
            return once(l, mode, coverage=a.coverage, include_discovered=n, settings=cfg)
        return run_sync(
            l,
            mode,
            check_index=cmd == "check-updates",
            include_discovered=n,
            number=a.number,
            force_all=full,
            settings=cfg,
        )
    if cmd == "analyze-impact":
        return analyze(l)
    if cmd == "validate":
        return integrity(OUT, raw=WORK / "raw" if a.raw else None)
    if cmd == "export":
        return export(at=a.as_of, version=a.version, force=a.force, allow_incomplete=a.allow_incomplete)
    if cmd == "status":
        return status(l)
    if cmd == "index":
        file, cached = init_index(force=a.force)
        return dict(path=file, reused=cached, bytes=file.stat().st_size)
    if cmd == "query":
        return query(l, a)
    if cmd == "stage":
        h = l.stage(a.path)
        return dict(digest=h, state=l.release(h)["status"])
    if cmd == "compare":
        return l.compare(a.first, a.second)
    if cmd == "review":
        return dict(
            state=l.review(
                a.digest,
                a.reviewer,
                a.evidence,
                a.rule,
                confirm=a.confirm,
                accept=a.accept,
                available_on=a.available_on,
            )
        )
    if cmd == "resolve":
        l.resolve(a.event, a.reviewer, a.evidence, a.digest, confirm=a.confirm)
        return dict(state="VERIFIED", event=a.event)
    if cmd == "activate-due":
        return dict(activated=l.activate_due())
    if cmd in ("publish", "rollback"):
        return dict(state=getattr(l, cmd)(a.digest))
    raise ValueError("Unknown command")


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        with nullcontext() if a.command in ("status", "query", "compare") else exclusive(WORK), Ledger() as l:
            result = execute(a, l)
            print(jsonstr(result))
            if isinstance(result, dict):
                actual = result.get("sync", result)
                if (
                    actual.get("failures")
                    or actual.get("errors")
                    or actual.get("analysis", {}).get("pending")
                    or a.command == "analyze-impact"
                    and actual.get("pending")
                ):
                    return 2
        return 0
    except Exception as exc:
        print(
            jsonstr(dict(error=type(exc).__name__, reason=str(exc)[:700], command=a.command)), file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
