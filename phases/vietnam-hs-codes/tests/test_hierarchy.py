from collections import defaultdict
from common import *


def test_scope(lines):
    descendants = defaultdict(set)
    for r in lines:
        for k in r["hierarchy_node_ids"]:
            descendants[k].add(r["hs_code"])
    for level in ["heading", "subheading"]:
        groups = defaultdict(set)
        for r in lines:
            groups[r[level + "_code"]].add(r["hs_code"])
        for r in lines:
            assert descendants[r[level + "_node_id"]] == groups[r[level + "_code"]], r["hs_code"]


def test_special(lines):
    pair = [r for r in lines if r["hs_code"].startswith("480429")]
    assert (
        len(pair) == 2
        and len({r["parent_node_id"] for r in pair}) == 1
        and all(r["subheading_basis"] == "UNCODED_SCOPE" for r in pair)
    )


def test_reserved(tree, lines):
    assert len([r for r in tree if r["node_type"] == "reserved" and r["hs_code"] == "77"]) == 1
    assert not any(r["chapter_code"] in ("77", "98") for r in lines)


def test_all_ancestors(tree, lines):
    assert {x["node_id"] for x in tree if x["node_type"] != "reserved"} == {
        k for r in lines for k in r["hierarchy_node_ids"]
    }


def test_dash(tree):
    nodes = {r["node_id"]: r for r in tree}
    for r in tree:
        if r["dash_depth"]:
            assert nodes[r["parent_node_id"]]["dash_depth"] == r["dash_depth"] - 1
