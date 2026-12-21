from common import *
from word import main_text


def run():
    nodes = load(OUT / "hierarchy.parquet")
    remap = {n["source_order"]: n for n in nodes}
    src = [
        dict(
            source_id=r["id"],
            source_title=r["issue"],
            url=r["url"],
            source_version=r["version"],
            published=r["published"],
            sha256=r["sha256"],
            downloaded_at=r["downloaded_at"],
            role=(
                "CONTROL_ONLY"
                if r["id"].startswith("HG")
                else "EFFECTIVE_DATE"
                if r["id"] == "TT72"
                else "ANNEX_TEXT"
                if r["path"].endswith(".doc")
                else "PDF_EVIDENCE"
            ),
        )
        for r in sources()
    ]
    save(OUT / "sources.parquet", src)
    marks = read(INT / "markers.json")
    values = []

    def add(t, node, num, source, seg, content):
        values.append(
            dict(
                note_id=f"{VER}:{node or 'II'}:{t}:{num or 0}",
                node_id=node,
                note_type=t,
                note_number=num,
                source_id=source,
                source_location=f"Word segment {seg}",
                nomenclature_version=VER,
                effective_from=FROM,
                effective_to=None,
                verification_status="LOCATOR_ONLY",
                block_sha256=hashlib.sha256(content.encode()).hexdigest(),
            )
        )

    for f in docs():
        b = main_text(f["path"])
        s = b.split("\x07\x07")
        sid = f["id"]
        for m in (m for m in marks if m["source_id"] == sid and m["label"].startswith("Chú giải")):
            n = remap[m["anchor_order"]]
            assert n["source_id"] == sid and n["node_type"] in ("section", "chapter")
            start = m["segment"] - 1
            j = start + 1
            while j < len(s) and not re.search(
                r"^(Mã hàng|PHÂN CHƯƠNG|Chương \d|Chú giải)", clean(s[j])
            ):
                j += 1
            t = "subheading_notes" if "phân nhóm" in m["label"] else n["node_type"] + "_notes"
            add(t, n["node_id"], None, sid, start + 1, "\x07\x07".join(s[start:j]))
        if sid == docs()[-1]["id"]:
            start = b.rindex("Phụ lục II")
            mm = list(re.finditer(r"(?<!GIẢI )QUY TẮC\s+([1-6])\b", b[start:]))
            for i, m in enumerate(mm):
                off = start + m.start()
                end = start + mm[i + 1].start() if i + 1 < len(mm) else len(b)
                add("general_rule", None, m[1], sid, 1 + b[:off].count("\x07\x07"), b[off:end])
    assert len(set(n["note_id"] for n in values)) == len(values)
    save(OUT / "notes.parquet", values)
    print(counts(values, "note_type"))


if __name__ == "__main__":
    run()
