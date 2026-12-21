"""Validate the many-to-many legal evidence and keep a reusable evidence index."""

from mapping.policies import rules
from normalization.structure import *
from mapping.logic import check, leaves


def address(family, anchor):
    doc, loc = anchor.split(":", 1) if ":" in anchor else (family, anchor)
    return doc, loc if re.match(r"^\d+\.", loc) else "1." + loc


def anchors(r):
    pairs = (
        [("PRIMARY", r.anchor)]
        + [("SUPPORT", s) for s in r.sources]
        + [("DOCUMENT", s["anchor"]) for s in r.documents]
        + [("EXCEPTION", a[2]) for a in r.exceptions]
    )
    return list(dict.fromkeys((role, *address(r.family, k)) for role, k in pairs))


def expressions(r):
    yield "TRIGGER", r.when
    for d in r.documents:
        if d["condition"]:
            yield "DOCUMENT", d["condition"]
    for _, test, _ in r.exceptions:
        yield "EXCEPTION", test


def validate_policies(out=WORK, rs=None):
    rs = rs or rules()
    need = defaultdict(set)
    for r in rs:
        for _, t in expressions(r):
            check(t)
        for _, doc, loc in anchors(r):
            need[doc].add(loc)
    seen = {}
    docs = {slug(d["number"]): d for d in catalog(out)}
    for k, locs in need.items():
        if k in docs:
            for p in stream(docs[k], out):
                if p["source_location"] in locs:
                    if (k, p["source_location"]) in seen:
                        raise ValueError("Ambiguous " + k + " " + p["source_location"])
                    seen[k, p["source_location"]] = p
    errors = []
    with (out / "logs" / "anchors.tsv").open("w") as f:
        for r in rs:
            for role, doc, loc in anchors(r):
                if (doc, loc) not in seen:
                    errors.append((r.code, doc, loc))
                    continue
                p = seen[doc, loc]
                print(
                    r.code,
                    role,
                    doc,
                    loc,
                    p["article_number"],
                    p["clause_number"],
                    p["normalized_text_vi"][:250],
                    sep="\t",
                    file=f,
                )
    print(len(rs), "rules", len(seen), "anchors", len(errors), "missing")
    if errors:
        raise ValueError(errors)


if __name__ == "__main__":
    validate_policies()
