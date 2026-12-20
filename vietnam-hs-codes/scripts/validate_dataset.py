"""Independent assertions use the source story, in-print PDF codes and two Excel controls."""

from common import *
from export import SETS, scalar
from word import main_text


def readback(tab, arr):
    assert pq.read_table(f"exports/parquet/{tab}.parquet").equals(
        pq.read_table(OUT / (tab + ".parquet"))
    )
    with (
        open(f"exports/jsonl/{tab}.jsonl", encoding="utf8") as a,
        open(f"exports/csv/{tab}.csv", encoding="utf8", newline="") as b,
    ):
        reader = csv.DictReader(b)
        assert reader.fieldnames == list(arr[0])
        for index, (j, c, target) in enumerate(zip(a, reader, arr, strict=True)):
            for k, v in target.items():
                if c[k] == "":
                    c[k] = None
                elif isinstance(v, list):
                    c[k] = json.loads(c[k])
                elif isinstance(v, bool):
                    c[k] = {"True": True, "False": False}[c[k]]
                elif isinstance(v, int):
                    c[k] = int(c[k])
            assert json.loads(j) == c == {k: scalar(v) for k, v in target.items()}, (index, tab)


def run():
    checks = []

    def ok(key, valid, total):
        if not valid:
            raise ValueError(key)
        checks.append(dict(test=key, status="PASS", evaluated=total))

    tables = {k: load(OUT / (k + ".parquet")) for k in SETS}
    lines, tree, notes, src = [tables[k] for k in SETS]
    nd = {r["node_id"]: r for r in tree}
    ids = {s["source_id"] for s in src}
    raw = load(INT / "raw_records.parquet")
    codes = [r["hs_code"] for r in lines]
    cc = set(codes)
    n = len(lines)
    t = len(tree)
    checkpdf = read(INT / "pdf_index.json")
    allpdf = {code: p[0:2] for code, points in checkpdf.items() for p in points if p[3] >= 750}
    ref = read(META / "reference.json")
    ok("Distinct national codes", len(cc) == n == len({r["record_id"] for r in lines}), n)
    ok(
        "Reference count and complete PDF set",
        len(allpdf) == ref["lines"] and cc == set(allpdf),
        len(allpdf),
    )
    ok(
        "ASCII string length and order",
        codes == sorted(cc) and all(re.fullmatch("[0-9]{8}", k) for k in codes),
        n,
    )
    ok(
        "Leading zeros",
        any(c.startswith("0") for c in cc)
        and {c for c in cc if c.startswith("0")} == {c for c in checkpdf if c.startswith("0")},
        sum(c[0] == "0" for c in cc),
    )
    ok(
        "Legal and release versions",
        all(r["nomenclature_version"] == ref["version"] for r in lines + tree + notes)
        and all(
            r["country_code"] == "VN"
            and r["hs_edition"] == "HS 2022"
            and r["ahtn_edition"] == "AHTN 2022"
            for r in lines
        ),
        n + t,
    )
    ok(
        "Effective periods",
        all(
            r["effective_from"] == date.fromisoformat(ref["from"]) <= date.fromisoformat(ASOF)
            and (not r["effective_to"] or r["effective_from"] <= r["effective_to"])
            for r in tree + lines + notes
        ),
        n + t + len(notes),
    )
    ok(
        "Source files intact",
        all(
            sha(q["path"]) == q["sha256"] and Path(q["path"]).stat().st_size == q["bytes"]
            for q in sources()
        ),
        len(src),
    )
    ok(
        "Source identifiers",
        all(r["source_id"] in ids and r["source_location"] for r in lines + tree + notes),
        t + n + len(notes),
    )
    ok(
        "Independent printed code on cited page",
        all([r["pdf_id"], r["pdf_page"]] == allpdf[r["hs_code"]] for r in lines),
        n,
    )
    ok("Unique node identifiers", len(nd) == t, t)
    ok(
        "Section, chapter, reserve",
        len({r["section_id"] for r in lines}) == ref["sections"]
        and {c[:2] for c in cc} == {f"{i:02d}" for i in range(1, 98) if i != 77}
        and [r["hs_code"] for r in tree if r["node_type"] == "reserved"] == ["77"],
        t,
    )
    ok(
        "Prefix coverage",
        len({c[:4] for c in cc}) == ref["headings"] and len({c[:6] for c in cc}) == ref["hs6"],
        n,
    )
    ok("Complete VI and EN", all(r["description_vi"] and r["description_en"] for r in tree), t)
    ok(
        "NFC, clean controls",
        all(
            unicodedata.is_normalized("NFC", r[k])
            and not re.search(r"[\x00-\x1f\ufffd\u200b]|CÔNG BÁO/|Mô tả hàng hóa Đơn vị", r[k])
            for r in tree
            for k in ("description_vi", "description_en")
        ),
        2 * t,
    )
    ok(
        "Bilingual provenance",
        all(
            r["translation_type"] == "OFFICIAL"
            and r["translation_version"] == VER
            and r["translation_source"] == r["source_id"]
            for r in lines + tree
        ),
        n + t,
    )
    ok(
        "Original numerals, exclusions and body retained",
        all(
            undash(b["raw_" + lang]) == r["description_" + lang]
            and re.findall("[0-9]+", b["raw_" + lang])
            == re.findall("[0-9]+", r["description_" + lang])
            for r, b in zip(tree, raw, strict=True)
            for lang in ["vi", "en"]
        ),
        2 * t,
    )
    ok(
        "Ordered parent edges, acyclic",
        all(
            (a["node_type"] == "section" and a["hierarchy_depth"] == 0)
            if not a["parent_node_id"]
            else (
                a["parent_node_id"] in nd
                and (p := nd[a["parent_node_id"]])["source_order"] < a["source_order"]
                and p["hierarchy_depth"] + 1 == a["hierarchy_depth"]
                and p["section_id"] == a["section_id"]
            )
            for a in tree
        ),
        t,
    )
    parents = {r["parent_node_id"] for r in tree}
    ok(
        "No dead intermediate or nested leaf",
        all(
            (r["node_id"] in parents) == (r["node_type"] not in ("reserved", "line")) for r in tree
        ),
        t,
    )
    ok(
        "Note links",
        len({q["note_id"] for q in notes}) == len(notes)
        and all(
            q["node_id"] in nd if q["node_id"] else q["note_type"] == "general_rule" for q in notes
        ),
        len(notes),
    )
    ok(
        "Independent subchapter enumeration",
        sum(r["node_type"] == "subchapter" for r in tree)
        == len(
            {
                (r["hs_code"][:2], nd[p]["subchapter_label"])
                for r in lines
                for p in r["hierarchy_node_ids"]
                if nd[p]["node_type"] == "subchapter"
            }
        ),
        t,
    )
    ok(
        "Independent code check in Word",
        cc
        == {
            x.replace(".", "")
            for f in docs()
            for x in re.findall(r"(?<=\x07)\d{4}\.\d\d\.\d\d(?=\s*\x07)", main_text(f["path"]))
        },
        n,
    )
    for r in lines:
        path = [nd[x] for x in r["hierarchy_node_ids"]]
        assert path[0]["node_type"] == "section" and path[1]["node_type"] == "chapter"
        assert all(x["parent_node_id"] == y["node_id"] for x, y in zip(path[1:], path))
        for x in path:
            if x["hs_code"]:
                assert r["hs_code"].startswith(x["hs_code"])
        assert (
            path[-1]["node_id"] == r["node_id"]
            and path[-1]["node_type"] == "line"
            and r["parent_node_id"] == path[-2]["node_id"]
        )
        assert r["chapter_code"] == path[1]["hs_code"] and r["section_id"] == path[0]["section_id"]
        for kind, l in [("heading", 4), ("subheading", 6)]:
            assert (
                r[kind + "_code"] == r["hs_code"][:l]
                and r[kind + "_node_id"] in r["hierarchy_node_ids"]
            )
        for lang in ["vi", "en"]:
            values = [p["description_" + lang] for p in path]
            assert (
                r["hierarchy_path_" + lang] == values
                and r["description_" + lang] == values[-1]
                and r["full_description_" + lang] == " > ".join(values)
            )
    ok("All paths, prefix ancestry, line alignment, contextual text", True, n)
    for lang in ["vi", "en"]:
        ok(
            "Unique full paths " + lang,
            len({tuple(r["hierarchy_path_" + lang]) for r in lines}) == n,
            n,
        )
    schema = read(META / "schema.json")
    for name, rows in tables.items():
        ok(
            "Schema and nullability " + name,
            list(rows[0]) == [c["field"] for c in schema[name]]
            and all(r[c["field"]] is not None or c["nullable"] for c in schema[name] for r in rows),
            len(rows),
        )
        readback(name, rows)
        ok("Value round-trip " + name, True, len(rows))
    exc = []
    for source in ["HG01", "HG04"]:
        data = read(INT / (source + ".json"))
        control = data["lines"]
        ok("Control set " + source, set(control) == cc, n)
        ok(
            "NFC text and indentation " + source,
            all(
                undash(control[x["hs_code"]][j]) == x["description_" + lang]
                and depth(clean(control[x["hs_code"]][j])) == nd[x["node_id"]]["dash_depth"]
                for x in lines
                for j, lang in [(1, "vi"), (2, "en")]
            ),
            2 * n,
        )
        units = [
            x["hs_code"]
            for x in lines
            if textkey(x["unit_vi"]) != textkey(control[x["hs_code"]][3])
        ]
        ok(
            "Units and disclosed exception " + source,
            units == ["53012100"]
            and all(
                textkey(x["unit"]) == textkey(control[x["hs_code"]][3])
                and textkey(x["unit_en"]) == textkey(control[x["hs_code"]][4])
                for x in lines
            ),
            n,
        )
        other = [x for x in tree if x["node_type"] in ("group", "heading", "subheading")]
        j = 0
        for ix, k, v, e in data["other"]:
            if (
                j < len(other)
                and (k or None) == other[j]["hs_code"]
                and textkey(v) == textkey(other[j]["description_vi"])
            ):
                assert depth(clean(v)) == other[j]["dash_depth"] and textkey(e) == textkey(
                    other[j]["description_en"]
                ), (ix, j)
                j += 1
            else:
                assert not k and clean(v).startswith("-")
                exc.append(
                    dict(
                        source=source,
                        worksheet="BT2026",
                        row=ix,
                        reason="Note bullet outside bilingual tariff table",
                    )
                )
        ok("All published nonterminal commodity rows " + source, j == len(other), j)
    csvw(REP / "control_exclusions.csv", exc)
    dist = counts(lines, "chapter_code")
    out = dict(
        results=checks,
        lines=n,
        unique_codes=len(cc),
        nodes=t,
        node_counts=counts(tree, "node_type"),
        notes=counts(notes, "note_type"),
        chapters=dist,
        prefixes={str(i): len({k[:i] for k in cc}) for i in (2, 4, 6, 8)},
        coverage=len(cc & set(allpdf)) / len(allpdf),
        missing=sorted(set(allpdf) - cc),
        unexpected=sorted(cc - set(allpdf)),
        duplicates=n - len(cc),
        source_count=len(ids),
        group_control_exclusions=len(exc),
        control_unit_differences=["53012100"],
        unresolved=[
            "Scope of administrative six-digit subtotal",
            "Blank Vietnamese unit cell for 53012100",
        ],
        as_of=ASOF,
    )
    write(REP / "validation_results.json", out)
    print(len(checks), "passed", counts(tree, "node_type"))


if __name__ == "__main__":
    run()
