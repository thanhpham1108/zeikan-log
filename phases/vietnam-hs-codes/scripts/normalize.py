from common import *


def run():
    raw = load(INT / "raw_records.parquet")
    log = read(INT / "extract_log.json")
    pdf = read(INT / "pdf_index.json")
    pdf_of = {d["id"]: p["id"] for d, p in zip(docs(), pdfs(), strict=True)}
    rows = []
    for r in raw:
        k = r["node_type"]
        sid = r["source_id"]
        c = clean(r["raw_code"]).replace(".", "")
        if k not in ("section", "group", "subchapter"):
            assert re.fullmatch("[0-9]{2,8}", c)

        def note(tag, why):
            log.append(dict(source_id=sid, segment=r["segment"], event=tag, detail=why))

        if r["raw_code"].strip() != r["raw_code"] and c:
            note("code_whitespace", c)
        if "\x07" in r["raw_en"]:
            note("cell_separator_removed", c)
        vi, en = map(clean, [r["raw_vi"], r["raw_en"]])
        assert depth(vi) == depth(en) and vi and en, (sid, c)
        page = None
        if k == "line":
            hits = [p for p in pdf[c] if p[0] == pdf_of[sid] and p[3] >= 750]
            assert len(hits) == 1, (c, hits)
            page = hits[0][1]
        unit = clean(r["raw_unit"]) or None
        ue = clean(r["raw_unit_en"]) or None
        if k == "line" and not unit:
            assert c == "53012100" and ue == "kg"
            note(
                "vi_unit_blank",
                c
                + " · VI unit null in both national files. EN kg, HG01/HG04 kg. Use EN explicitly.",
            )
        rec = dict(
            node_type=k,
            subchapter_label=c if k == "subchapter" else None,
            hs_code=None if k in ("section", "subchapter") else c or None,
            section_id=c if k == "section" else None,
            description_vi=undash(vi),
            description_en=undash(en),
            dash_depth=depth(vi),
            unit_vi=unit,
            unit_en=ue,
            source_id=sid,
            source_location=r["source_location"],
            source_order=r["source_order"],
            pdf_id=pdf_of[sid],
            pdf_page=page,
            nomenclature_version=VER,
            translation_type="OFFICIAL",
            translation_source=sid,
            translation_version=VER,
            translation_status="BILINGUAL_ANNEX",
            verification_status="SOURCE_TRANSCRIBED" if k != "line" else "DUAL_CODE_CHECKED",
            effective_from=FROM,
            effective_to=None,
        )
        rows.append(rec)
    save(INT / "normalized_records.parquet", rows)
    csvw(META / "extraction_issues.csv", log)


if __name__ == "__main__":
    run()
