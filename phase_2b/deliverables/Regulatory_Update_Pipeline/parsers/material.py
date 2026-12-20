"""Lossless source blocks with location, table cells and merged-cell context."""

from regbase import *
import zipfile, io, csv
from defusedxml import ElementTree as et
from bs4 import BeautifulSoup
from parsers.word import main_text


def clean(s):
    s = re.sub(r"\x13[^\x14\x15]*\x14([^\x15]*)\x15", r"\1", s)
    return re.sub(r"[\x00-\x08\x0e-\x1f]", "", s).strip()


def block(loc, raw, typ="PARAGRAPH", **kw):
    return dict(loc=loc, raw=raw, kind=typ, **kw)


def table_row(loc, cells, table, row, **kw):
    return block(loc, " | ".join(cells), "TABLE_ROW", cells=cells, table=table, row=row, **kw)


def tag(x):
    return x.tag.rsplit("}", 1)[-1]


def getattrw(x, k, default=None):
    if x is None:
        return default
    return next((v for key, v in x.attrib.items() if key.split("}")[-1] == k), default)


def content(p):
    return "".join(
        (x.text or "") if tag(x) == "t" else " " if tag(x) in ("tab", "br", "cr") else "" for x in p.iter()
    ).strip()


def docx(path):
    with zipfile.ZipFile(path) as z:
        names = {k.replace("\\", "/"): k for k in z.namelist()}

        def xml(part):
            if z.getinfo(names[part]).file_size > 200_000_000:
                raise ValueError("Document component too large")
            return et.fromstring(z.read(names[part]))

        document = xml("word/document.xml")
        numbering = {}
        if "word/numbering.xml" in names:
            root = xml("word/numbering.xml")
            abstracts = {getattrw(x, "abstractNumId"): x for x in root.findall("{*}abstractNum")}
            for e in root.findall("{*}num"):
                aid = getattrw(e.find("{*}abstractNumId"), "val")
                cs = abstracts.get(aid)
                if cs is None:
                    continue
                lvl = cs.find("{*}lvl")
                if lvl is None:
                    continue
                text = getattrw(lvl.find("{*}lvlText"), "val", "")
                if "điều %1" in text.lower() and getattrw(lvl.find("{*}numFmt"), "val") == "decimal":
                    start = getattrw(
                        e.find("{*}lvlOverride/{*}startOverride"),
                        "val",
                        getattrw(lvl.find("{*}start"), "val", 1),
                    )
                    numbering[getattrw(e, "numId")] = [int(start), text]
        counter = 0
        para = 0
        for node in document.find("{*}body"):
            typ = tag(node)
            if typ == "p":
                para += 1
                v = content(node)
                own = getattrw(node.find("{*}pPr/{*}numPr/{*}numId"), "val")
                if (
                    v
                    and own in numbering
                    and getattrw(node.find("{*}pPr/{*}numPr/{*}ilvl"), "val", "0") == "0"
                    and not re.match("(?i)^điều [0-9]", v)
                ):
                    num, pattern = numbering[own]
                    numbering[own][0] += 1
                    yield block("p" + str(para), pattern.replace("%1", str(num)) + " " + v, auto_numbered=True)
                elif v:
                    yield block("p" + str(para), v)
            elif typ == "tbl":
                counter += 1
                prior = {}
                header = None
                repeated = set()
                for row, tr in enumerate(node.findall("{*}tr"), 1):
                    cells = []
                    ctx = []
                    spans = []
                    col = 0
                    cur = {}
                    for tc in tr.findall("{*}tc"):
                        v = "\n".join(filter(None, (content(x) for x in tc.findall(".//{*}p"))))
                        width = int(getattrw(tc.find("./{*}tcPr/{*}gridSpan"), "val", "1"))
                        vm = tc.find("./{*}tcPr/{*}vMerge")
                        continuous = vm is not None and getattrw(vm, "val") != "restart"
                        effective = prior.get(col, "") if continuous and not v else v
                        if vm is not None:
                            cur[col] = effective
                        cells.append(v)
                        ctx.append(effective)
                        spans.append(
                            [col + 1, width, "continue" if continuous else "start" if vm is not None else ""]
                        )
                        col += width
                    prior = cur
                    if not any(ctx):
                        continue
                    packed = norm(" ".join(cells))
                    if not header:
                        header = cells
                    repeat = packed in repeated and cells == header
                    repeated.add(packed)
                    yield table_row(
                        f"T{counter}.R{row}",
                        cells,
                        counter,
                        row,
                        context=ctx,
                        spans=spans,
                        repeat=repeat,
                        header=header,
                    )
            elif typ == "sdt":
                for j, p in enumerate(node.findall(".//{*}p"), 1):
                    para += 1
                    if content(p):
                        yield block(f"control.p{para}", content(p))
        for part in ("word/footnotes.xml", "word/endnotes.xml"):
            if part not in names:
                continue
            for note in xml(part):
                v = " ".join(content(x) for x in note.findall(".//{*}p")).strip()
                if v:
                    yield block(part.split("/")[1] + ":" + str(getattrw(note, "id")), v, "FOOTNOTE")


def binary_word(path):
    text = main_text(path)
    # Segments and offsets reflect the original binary main story. Empty cells
    # can resemble row separators, so this layout is never auto-certified.
    for i, raw in enumerate(text.split("\x07\x07"), 1):
        base = f"seg{i}"
        s = raw.strip("\x08")
        if not s.strip():
            continue
        segments = s.split("\x07")
        fragments = segments[0].split("\r")
        prior = fragments if len(segments) == 1 else fragments[:-1]
        for j, p in enumerate(prior, 1):
            if clean(p):
                yield block(f"{base}.p{j}", clean(p))
        if len(segments) > 1:
            cells = [clean(fragments[-1])] + [clean(p) for p in segments[1:]]
            if any(cells):
                yield table_row(base, cells, 0, i, layout_review=True)


def pdf(path):
    import pymupdf

    with pymupdf.open(path) as book:
        for page in book:
            num = page.number + 1
            text = page.get_text("text", sort=True)
            if (
                len(norm(text)) < 30
                or (
                    len(norm(text)) < 320
                    and any(
                        pymupdf.Rect(x["bbox"]).get_area() > 0.33 * page.rect.get_area()
                        for x in page.get_image_info()
                    )
                )
                or (
                    page.get_images()
                    and len(norm(text)) < 320
                    and ("Email:" in text or "Người ký:" in text or "Ký bởi:" in text)
                )
            ):
                yield block(f"page{num}", "", "SCAN", page=num)
                continue
            # Rejoin wrapped lines until a legal heading, a list marker or end punctuation.
            start = 0
            buf = []
            for j, v in enumerate(text.splitlines(), 1):
                v = v.strip()
                if not v or re.match(r"^(CÔNG BÁO/|\d{1,4}$|Người ký:|Thời gian ký:)", v):
                    continue
                if buf and (
                    re.match(
                        r'^(?:[“"]?(?:Điều|Mục|Chương|Phụ lục)\s+[\dIVX]|[0-9]{1,3}\.\s|[a-zđ]\)|[0-9]{4}\.\d\d\.)',
                        v,
                        re.I,
                    )
                    or buf[-1].endswith((".", ";", "!"))
                ):
                    yield block(f"p{num}.l{start}", "\n".join(buf), page=num, layout_review=True)
                    buf = []
                if not buf:
                    start = j
                buf.append(v)
            if buf:
                yield block(f"p{num}.l{start}", "\n".join(buf), page=num, layout_review=True)


def html(path):
    soup = BeautifulSoup(path.read_bytes().decode("utf-8-sig"), "html.parser")
    for i, x in enumerate(soup.select("p,h1,h2,h3,h4,h5,li,tr"), 1):
        if x.name == "tr":
            cells = [t.get_text(" ", strip=True) for t in x.find_all(["td", "th"])]
            if any(cells):
                yield table_row(f"tr{i}", cells, 0, i, layout_review=True)
        elif x.find_parent("tr") is None and x.get_text(strip=True):
            yield block(f"{x.name}{i}", x.get_text(" ", strip=True))


def rows_from(path, kind):
    if kind == "xlsx":
        import openpyxl

        def displayed(cell):
            value = cell.value
            if value is None:
                return ""
            if type(value) is int and re.fullmatch("0{2,8}", cell.number_format):
                return str(value).zfill(len(cell.number_format))
            return str(value)

        w = openpyxl.load_workbook(path, read_only=False, data_only=True)
        try:
            for i, ws in enumerate(w, 1):
                merged = {}
                for span in ws.merged_cells.ranges:
                    if (span.max_col - span.min_col + 1) * (span.max_row - span.min_row + 1) > 1_000_000:
                        raise ValueError("Unbounded merged range")
                    # Inherit the anchor's formatted text. The blank cells do not carry its numeric format.
                    anchor = displayed(ws.cell(span.min_row, span.min_col))
                    for pos in span.cells:
                        merged[pos] = anchor
                for j, row in enumerate(ws.iter_rows(), 1):
                    cells = [displayed(c) for c in row]
                    ctx = [merged.get((j, col), value) for col, value in enumerate(cells, 1)]
                    if any(ctx):
                        yield table_row(f"{ws.title}!{j}", cells, i, j, context=ctx)
        finally:
            w.close()
    elif kind == "xls":
        import xlrd

        for i, ws in enumerate(xlrd.open_workbook(path).sheets(), 1):
            for j in range(ws.nrows):
                cells = [str(x) for x in ws.row_values(j)]
                if any(cells):
                    yield table_row(f"{ws.name}!{j + 1}", cells, i, j + 1, layout_review=True)
    elif kind == "csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            for j, row in enumerate(csv.reader(f), 1):
                if any(row):
                    yield table_row(f"r{j}", row, 1, j)
    elif kind == "json":
        data = read(path)
        rows = data if isinstance(data, list) else [data]
        for j, r in enumerate(rows):
            yield block(f"/{j}", jsonstr(r))
    elif kind == "xml":
        for j, node in enumerate(et.parse(path).iter(), 1):
            if norm(node.text):
                yield block(f"{tag(node)}[{j}]", node.text)
    else:
        raise ValueError("Unsupported format " + kind)


def parse_file(path, kind):
    if kind == "docx":
        return list(docx(path))
    if kind == "doc":
        return list(binary_word(path))
    if kind == "pdf":
        return list(pdf(path))
    if kind == "html":
        return list(html(path))
    return list(rows_from(path, kind))


def cached(asset, work=WORK):
    path = Path(work) / "raw" / asset["file"]
    if filehash(path) != asset["sha256"]:
        raise ValueError("Wrong bytes " + path.name)
    target = Path(work) / "interim" / "blocks" / (asset["sha256"] + "-" + parser_version([asset]) + ".json")
    if target.exists():
        return read(target), True
    blocks = parse_file(path, asset["kind"])
    if not blocks:
        raise ValueError("No blocks parsed")
    record = dict(
        blocks=blocks,
        pages=max([b.get("page", 0) for b in blocks] + [0]),
        scans=sum(b["kind"] == "SCAN" for b in blocks),
    )
    write(target, record)
    return record, False


def catalog(work=WORK):
    return [read(f) for f in sorted((Path(work) / "interim/catalog").glob("*.json"))]


if __name__ == "__main__":
    for d in catalog():
        for j, a in enumerate(d["assets"]):
            try:
                result, used = cached(a)
                print(
                    d["number"],
                    j,
                    a["kind"],
                    len(result["blocks"]),
                    result["pages"],
                    result["scans"],
                    used,
                    flush=True,
                )
            except Exception as e:
                print("ERR", d["number"], j, repr(e), flush=True)
