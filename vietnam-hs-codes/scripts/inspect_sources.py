"""Independently index the printed, bilingual tables and control spreadsheets."""

from common import *
import openpyxl, pymupdf


def run():
    refs = {}
    stats = []
    for f in pdfs():
        cached = INT / (f["sha256"] + ".json")
        if not cached.exists():
            lines = []
            heads = []
            book = pymupdf.open(f["path"])
            for page in book:
                words = page.get_text("words")
                for x0, y0, x1, y1, w, *_ in words:
                    if re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", w):
                        lines.append(
                            [page.number + 1, w.replace(".", ""), round(x0, 2), round(y1, 2)]
                        )
                    if re.fullmatch(r"\d{2}\.\d{2}|\d{4}\.\d{2}", w):
                        heads.append([page.number + 1, w, round(y1, 2)])
            write(cached, dict(pages=len(book), lines=lines, heads=heads))
        idx = read(cached)
        stats.append([f["id"], idx["pages"], len(idx["lines"])])
        for pg, k, x, y in idx["lines"]:
            refs.setdefault(k, []).append([f["id"], pg, x, y])
    write(INT / "pdf_index.json", refs)
    write(INT / "volumes.json", stats)
    print(
        len(refs),
        collections.Counter(len(v) for v in refs.values()),
        sum(t[1] for t in stats),
        flush=True,
    )
    for f in sources():
        if f["path"].endswith(".xlsx"):
            tab = INT / (f["id"] + ".json")
            if tab.exists() and read(tab)["hash"] == f["sha256"]:
                continue
            w = openpyxl.load_workbook(f["path"], read_only=True, data_only=True)
            records = {}
            groups = []
            for i, r in enumerate(
                w["BT2026"].iter_rows(min_row=7, max_col=10, values_only=True), 7
            ):
                k = str(r[5] or "").strip()
                if k and k.isdigit() and k.startswith("98"):
                    break
                if len(k) == 8 and k.isdigit():
                    assert k not in records
                    records[k] = [i, r[6], r[7], r[8], r[9]]
                elif r[6] and (k.isdigit() or depth(clean(str(r[6])))):
                    groups.append([i, k, r[6], r[7]])
            write(tab, {"hash": f["sha256"], "lines": records, "other": groups})
            print(f["id"], len(records), len(groups))


if __name__ == "__main__":
    run()
