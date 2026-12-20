"""Compare two processed directories. Never guess mappings from text."""

from common import *
import argparse


def compare(before, after, links=()):
    changes = []

    def add(kind, key, old=None, new=None, evidence=None):
        changes.append(dict(kind=kind, identity=key, before=old, after=new, evidence=evidence))

    def table(folder, name):
        result = {}
        for r in load(Path(folder) / (name + ".parquet")):
            k = (
                r["hs_code"]
                if name == "hs_codes"
                else r["node_id"].split(":", 1)[1]
                if name == "hierarchy"
                else ((r["node_id"] or "II").split(":")[-1], r["note_type"], r["note_number"])
            )
            if k in result:
                raise ValueError(f"Duplicate {k}")
            result[k] = r
        return result

    lines = []
    for name in ["hs_codes", "hierarchy", "notes"]:
        a, b = [table(p, name) for p in [before, after]]
        if name == "hs_codes":
            lines = [a, b]
        prefix = {"hs_codes": "code", "hierarchy": "node", "notes": "note"}[name]
        for k in sorted(a.keys() - b.keys()):
            add(prefix + "_removed", k)
        for k in sorted(b.keys() - a.keys()):
            add(prefix + "_added", k)
        for k in sorted(a.keys() & b.keys()):
            fields = ["effective_from", "effective_to"] + (
                ["block_sha256"]
                if name == "notes"
                else ["description_vi", "description_en", "unit_vi", "unit_en", "parent_node_id"]
            )
            if name == "hs_codes":
                fields += ["hierarchy_node_ids", "unit", "hierarchy_path_vi", "hierarchy_path_en"]
            for field in fields:

                def value(r):
                    x = r[field]
                    if field == "hierarchy_node_ids":
                        return [y.split(":", 1)[1] for y in x]
                    if field == "parent_node_id" and x:
                        return x.split(":", 1)[1]
                    return x.isoformat() if isinstance(x, date) else x

                old, new = map(value, [a[k], b[k]])
                if old != new:
                    add(prefix + "_" + field + "_modified", k, old, new)
    buckets = collections.defaultdict(set)
    for link in links:
        k, v, op, proof = [
            link[f].strip() for f in ("old_code", "new_code", "operation", "evidence")
        ]
        if (
            not proof
            or op not in ("split", "merge", "rename")
            or k not in lines[0]
            or v not in lines[1]
        ):
            raise ValueError(link)
        buckets[(op, k if op == "split" else v)].add(v if op == "split" else k)
        add("verified_" + op, k, k, v, proof)
    if any(len(v) < 2 for (op, _), v in buckets.items() if op != "rename"):
        raise ValueError("Incomplete concordance")
    return changes


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--concordance", type=Path)
    a = ap.parse_args()
    links = (
        list(csv.DictReader(a.concordance.read_text(encoding="utf-8-sig").splitlines()))
        if a.concordance
        else []
    )
    print(json.dumps(compare(a.before, a.after, links), ensure_ascii=False, indent=2))
