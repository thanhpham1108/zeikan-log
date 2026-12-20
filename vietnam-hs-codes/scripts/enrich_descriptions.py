from common import *


def paths(nodes):
    loc = {n["node_id"]: n for n in nodes}
    for n in nodes:
        if n["node_type"] != "line":
            continue
        u = n
        a = []
        while u:
            assert u not in a
            a.append(u)
            u = loc[u["parent_node_id"]] if u["parent_node_id"] else None
        yield a[::-1]


def enrich(nodes):
    lines = []
    index = {}
    for path in paths(nodes):
        n = path[-1]
        code = n["hs_code"]
        ch = path[1]
        r = dict(
            record_id="VN:" + VER + ":" + code,
            country_code="VN",
            hs_code=code,
            hs_code_formatted=formatted(code),
            section_id=path[0]["section_id"],
            chapter_code=code[:2],
            heading_code=code[:4],
            subheading_code=code[:6],
            node_id=n["node_id"],
            parent_node_id=n["parent_node_id"],
            hierarchy_node_ids=[x["node_id"] for x in path],
        )
        for ty, d in [("heading", 4), ("subheading", 6)]:
            k = code[:d]
            anchor = next((x for x in path if x["hs_code"] == k), None)
            basis = "PRINTED"
            if not anchor:
                if ty == "heading" or code.endswith("00"):
                    anchor = n
                    basis = "TERMINAL_SCOPE"
                elif code[4:6] == "00":
                    anchor = next(x for x in path if x["node_type"] == "heading")
                    basis = "HEADING_SCOPE"
                else:
                    assert k == "480429"
                    anchor = path[-2]
                    basis = "UNCODED_SCOPE"
            r[ty + "_basis"] = basis
            r[ty + "_node_id"] = anchor["node_id"]
            assert index.setdefault(k, anchor["node_id"]) == anchor["node_id"]
            for lng in ["vi", "en"]:
                r[ty + "_description_" + lng] = anchor["description_" + lng]
        for lang in ["vi", "en"]:
            ds = "description_" + lang
            r["section_" + ds] = path[0][ds]
            r["chapter_" + ds] = ch[ds]
            r[ds] = n[ds]
            r["hierarchy_path_" + lang] = [x[ds] for x in path]
            r["full_" + ds] = " > ".join(r["hierarchy_path_" + lang])
            r["search_text_" + lang] = " ".join([code, r["hs_code_formatted"], r["full_" + ds]])
        r.update(
            unit=n["unit_vi"] or n["unit_en"],
            unit_basis="VI" if n["unit_vi"] else "EN",
            hs_edition="HS 2022",
            ahtn_edition="AHTN 2022",
            is_active=True,
        )
        for f in [
            "unit_vi",
            "unit_en",
            "nomenclature_version",
            "translation_type",
            "translation_source",
            "translation_version",
            "translation_status",
            "effective_from",
            "effective_to",
            "source_id",
            "source_location",
            "source_order",
            "pdf_id",
            "pdf_page",
            "verification_status",
        ]:
            r[f] = n[f]
        lines.append(r)
    return lines


def run():
    save(OUT / "hs_codes.parquet", enrich(load(OUT / "hierarchy.parquet")))


if __name__ == "__main__":
    run()
