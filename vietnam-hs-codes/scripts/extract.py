"""Split the bilingual Annex I, retaining empty-code rows and exact Word offsets."""

from common import *
from word import main_text

# Empty cells encode the same BEL pair as end-of-row in these four records.
REJOIN = {("GAZ-41007", 901), ("GAZ-41025", 381), ("GAZ-41019", 682), ("GAZ-41019", 767)}


def run():
    data = []
    seen = set()
    log = []
    notes = []
    for f in docs():
        sid = f["id"]
        a = main_text(f["path"]).split("\x07\x07")

        def issue(i, tag, details):
            log.append(dict(source_id=sid, segment=i + 1, event=tag, detail=details))

        def emit(i, typ, no, vi, en, uv="", ue="", code_en="", span=1):
            data.append(
                dict(
                    source_id=sid,
                    source_location=f"Word segment {i + 1}–{i + span}",
                    segment=i + 1,
                    source_order=len(data) + 1,
                    node_type=typ,
                    raw_code=no,
                    raw_code_en=code_en,
                    raw_vi=vi,
                    raw_en=en,
                    raw_unit=uv,
                    raw_unit_en=ue,
                    raw_segment="\x07\x07".join(a[i : i + span]),
                )
            )

        for i, r in enumerate(a):
            z = clean(r)
            sub = re.search(r"PHÂN CHƯƠNG ([IVX]+)\b", z)
            if sub:
                label = sub[1]
                enlabel = "SUB-CHAPTER " + label
                assert clean(a[i + 1]).startswith(enlabel)
                ident = ("subchapter", chapter, label)
                if ident in seen:
                    issue(i, "continued_subchapter", chapter + " " + label)
                    continue
                seen.add(ident)
                tail = [j for j in range(i + 2, i + 10) if clean(a[j])]
                vi = z[sub.end() :].strip()
                en = clean(a[i + 1])[len(enlabel) :].strip()
                end = i + 1
                if not vi:
                    end = tail.pop(0)
                    vi = a[end]
                if not en:
                    end = tail.pop(0)
                    en = a[end]
                emit(i, "subchapter", label, vi, en, span=end - i + 1)
                continue
            m = re.search(r"(Chương (\d{1,2})|PHẦN ([IVX]+))$", z)
            if m:
                typ = "chapter" if m[2] else "section"
                no = m[2].zfill(2) if m[2] else m[3]
                if typ == "chapter":
                    chapter = no
                if (typ, no) in seen:
                    issue(i, "continued_header", m[0])
                    continue
                seen.add((typ, no))
                indices = [j for j in range(i + 1, i + 16) if clean(a[j])][:3]
                b, c, d = indices
                assert re.sub(r"\s", "", clean(a[b])).casefold() in [
                    "section" + no.lower(),
                    "chapter" + no.lstrip("0"),
                ], (sid, i, a[b], m[0])
                emit(i, "reserved" if no == "77" else typ, no, a[c], a[d], span=d - i + 1)
                continue
            if re.match(r"^(?:Chú giải|CHÚ GIẢI|Chú thích|QUY TẮC|Quy tắc)\b", z) and len(z) < 95:
                notes.append(dict(source_id=sid, segment=i + 1, anchor_order=len(data), label=z))
            if (sid, i) in REJOIN:
                r += "\x07\x07" + a[i + 1]
                issue(
                    i, "empty_cell_rejoin", "Join next segment. Check parallel code, unit and PDF."
                )
            elif (sid, i - 1) in REJOIN:
                continue
            x = r.split("\x07")
            if len(x) == 7 and not clean(x[0]):
                x = x[1:]
            if len(x) != 6:
                continue
            k, vi, uv, h, en, ue = x
            if clean(h) == "Code" or not any(map(clean, x)):
                continue
            assert clean(k) == clean(h), (sid, i, x)
            code = clean(k).replace(".", "")
            typ = {8: "line", 6: "subheading", 4: "heading", 0: "group"}[len(code)]
            emit(i, typ, k, vi, en, uv, ue, h, 2 if (sid, i) in REJOIN else 1)
    save(INT / "raw_records.parquet", data)
    write(INT / "markers.json", notes)
    write(INT / "extract_log.json", log)
    print(counts(data, "node_type"), len(notes))


if __name__ == "__main__":
    run()
