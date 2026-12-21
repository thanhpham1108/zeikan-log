"""Bounded, resumable acquisition. Earlier observations remain available on failure."""

from regbase import *
from connectors.client import Client
from connectors.public import collect, ADAPTERS
from concurrent.futures import ThreadPoolExecutor, as_completed


def run(refs, mode="offline", work=WORK, settings=None, *, staging=False, client=None, quiet=False):
    c = client or Client(mode, work, settings)
    path = Path(work) / "interim" / "catalog"
    errors = []
    items = {}

    def one(ref):
        obj = collect(c, ref)
        if obj.get("errors"):
            raise ValueError(str(obj["errors"])[:350])
        target = path / (key(ref["number"]) + ".json")
        obj["snapshot"] = digest(jsonstr([obj["semantic_hash"], [a["sha256"] for a in obj["assets"]]]))
        previous = read(target)
        if not previous or obj["snapshot"] != previous["snapshot"]:
            write(Path(work) / "interim" / "versions" / obj["document_id"] / (obj["snapshot"] + ".json"), obj)
        if not staging:
            write(target, obj)
        return obj

    with ThreadPoolExecutor(max_workers=c.cfg["max_concurrency"]) as pool:
        tasks = {pool.submit(one, r): r for r in refs}
        for job in as_completed(tasks):
            ref = tasks[job]
            n = ref["number"]
            try:
                x = job.result()
                items[n] = x
                if not quiet:
                    print(n, len(x["assets"]), x.get("signed"), x.get("effective"), x["title"][:64], flush=True)
            except Exception as exc:
                err = dict(number=n, url=ref["url"], error=str(exc)[:370], at=now())
                errors.append(err)
                log(Path(work) / "logs" / "failures.jsonl", err)
                if not quiet:
                    print("ERROR", n, err["error"], flush=True)
    log(
        Path(work) / "logs" / "sync.jsonl",
        dict(mode=mode, start=c.start, finished=now(), stats=c.stats, success=sorted(items), errors=errors),
    )
    return items, errors, c.stats


if __name__ == "__main__":
    import sys

    run(read(CFG / "documents.json"), sys.argv[1] if len(sys.argv) > 1 else "offline")
