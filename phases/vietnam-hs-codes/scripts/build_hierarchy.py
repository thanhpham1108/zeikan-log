from common import *


def build(rows):
    stack = []
    out = []
    groups = collections.Counter()
    chapter = None
    section = None
    for r in rows:
        typ = r["node_type"]
        code = r["hs_code"]
        if typ == "section":
            section = r["section_id"]
            chapter = None
            stack = []
            key = "S" + section
        elif typ in ("chapter", "reserved"):
            chapter = code
            stack = stack[:1]
            key = code
        elif typ == "subchapter":
            stack = stack[:2]
            key = chapter + ".SC" + r["subchapter_label"]
        else:
            assert chapter and chapter != "77" and (not code or code.startswith(chapter))
            d = r["dash_depth"] + int(len(stack) > 2 and stack[2]["node_type"] == "subchapter")
            assert len(stack) >= 2 + d
            stack = stack[: 2 + d]
            assert stack[-1]["node_type"] not in ("line", "reserved")
            if not code:
                pid = stack[-1]["node_id"]
                groups[pid] += 1
                key = pid.split(":", 1)[1] + f".G{groups[pid]:03}"
            else:
                key = code
        node = dict(
            node_id=VER + ":" + key,
            parent_node_id=stack[-1]["node_id"] if stack else None,
            hierarchy_depth=len(stack),
            **r,
        )
        node["section_id"] = section
        out.append(node)
        stack.append(node)
    return out


def run():
    nodes = build(load(INT / "normalized_records.parquet"))
    assert len(set(n["node_id"] for n in nodes)) == len(nodes)
    save(OUT / "hierarchy.parquet", nodes)


if __name__ == "__main__":
    run()
