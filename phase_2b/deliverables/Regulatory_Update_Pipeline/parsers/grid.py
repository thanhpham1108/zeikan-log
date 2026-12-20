"""Opt-in second read of the tabular public scan. Two OCR passes and geometric alignment.
A candidate requires the same 8 digits at the same height in both language passes.
Digit disagreements use a separately transcribed, hash-bound source image review.
No completion from the HS dictionary. Original OCR readings are retained.
"""

from regbase import *
from parsers.scan import MODEL_HASH
from parsers.material import block
from collections import defaultdict, Counter
import shutil, subprocess, io, csv, sys

REVISION = "grid-1.0"
SIGNED_COPY = "9398dc7a96c73b515bcc2fc7af84ea08d88d31cd56e2edd9ffa7cc2ca2026f55"


def target(sha, work=WORK):
    return Path(work) / "interim/grids" / sha / REVISION


def groups(points, gap):
    out = []
    for v in points:
        if not out or v - out[-1][-1] > gap:
            out.append([])
        out[-1].append(v)
    return [int((x[0] + x[-1]) / 2) for x in out]


def geometry(page):
    import numpy as np, cv2, math

    img = page.get_pixmap(dpi=255, colorspace="gray", alpha=False)
    gray = np.frombuffer(img.samples, dtype=np.uint8).reshape(img.height, img.width).copy()
    h, w = gray.shape
    bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    lines = cv2.HoughLinesP(bw, 1, np.pi / 1800, 180, minLineLength=w * 0.18, maxLineGap=25)
    angles = []
    if lines is not None:
        for x, y, x1, y1 in lines.reshape((-1, 4)):
            a = math.degrees(math.atan2(float(y1 - y), float(x1 - x)))
            ang = (a + 45) % 90 - 45
            if abs(ang) < 4:
                angles.append(ang)
    angle = float(np.median(angles)) if angles else 0
    if abs(angle) > 0.008:
        gray = cv2.warpAffine(gray, cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1), (w, h), borderValue=255)
        bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]

    def lines_(dx, dy):
        return cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (dx, dy)))

    ver = lines_(1, 63)
    hor = lines_(79, 1)
    xs = groups(np.where((ver > 0).sum(0) > h * 0.045)[0].tolist(), 16)
    xs = [i for i in xs if 0.075 * w < i < 0.955 * w]
    if len(xs) < 3:
        return None, dict(xs=xs, note="GRID_NOT_FOUND")
    left, x1, x2 = xs[0], xs[-2], xs[-1]
    if not (0.435 * w < x1 < 0.825 * w and 0.7 * w < x2 < 0.952 * w and 0.076 * w < x2 - x1 < 0.37 * w):
        return None, dict(xs=xs, note="CHECK_COLUMN_BOUNDARIES")
    lines_y = groups(np.where((hor[:, x1:x2] > 0).sum(1) > max(58, (x2 - x1) * 0.35))[0].tolist(), 12)
    mask = cv2.dilate(cv2.bitwise_or(ver, hor), np.ones((4, 4), np.uint8))
    gray[mask > 0] = 255
    gray[gray > 190] = 255
    return gray, dict(xs=xs, ys=lines_y, rotation=round(angle, 4), dpi=255, width=w, height=h)


def ocr(im, lang, work, offset=0):
    import cv2

    model = Path(work) / "interim/tessdata"
    args = ["tesseract", "stdin", "stdout", "-l", lang, "--psm", "6"]
    if lang == "vie":
        args += ["--tessdata-dir", str(model)]
    args += ["tsv"] if lang == "eng" else ["-c", "tessedit_create_tsv=1"]
    result = subprocess.run(
        args,
        input=cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes(),
        capture_output=True,
        check=True,
        timeout=70,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    lines = defaultdict(list)
    for line in csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if not line.get("text") or line["level"] != "5":
            continue
        x, y, w, h = [int(line[k]) for k in ("left", "top", "width", "height")]
        lines[line["block_num"], line["par_num"], line["line_num"]].append(
            (x + offset, y, x + offset + w, y + h, line["text"])
        )
    out = []
    for words in lines.values():
        l = min(i[0] for i in words)
        t = min(i[1] for i in words)
        r = max(i[2] for i in words)
        b = max(i[3] for i in words)
        out.append(
            dict(text=norm(" ".join(x[-1] for x in words)), left=l, top=t, right=r, bottom=b, mid=(t + b) // 2)
        )
    return sorted(out, key=lambda x: x["mid"])


def hs_digits(s):
    x = re.sub(r"\s", "", re.sub(r"^[^\w\d]+|[^\w\d]+$", "", s.replace("_", " ")))
    if re.fullmatch(r"[0-9]{4}\.?\d{2}\.?\d{2}", x):
        return x.replace(".", "")
    return None


def evaluate_page(page, work, *, describe=True):
    gray, meta = geometry(page)
    rows = []
    if gray is None:
        return dict(geometry=meta, rows=[])
    left, x1, x2 = meta["xs"][0], meta["xs"][-2], meta["xs"][-1]
    side = gray[:, x1 + 6 : x2 - 6]
    eng = ocr(side, "eng", work, x1 + 6)
    vie = ocr(side, "vie", work, x1 + 6)
    labels = ocr(gray[:, max(0, left + 4) : x1 - 5], "vie", work, left + 4) if describe else []
    used = set()
    for m in eng:
        a = hs_digits(m["text"])
        hits = [(j, t) for j, t in enumerate(vie) if abs(t["mid"] - m["mid"]) < 15]
        if len(hits) == 1:
            j, n = hits[0]
            used.add(j)
        else:
            n = {}
        b = hs_digits(n.get("text", ""))
        if not a and not b and not re.search(r"\d{3}", m["text"]):
            continue
        y = m["mid"]
        above = [k for k in meta["ys"] if k < y]
        below = [k for k in meta["ys"] if k > y]
        top = max(above[-1] if above else 0, y - 138)
        bottom = min(below[0] if below else meta["height"], y + 138)
        label = norm(" ".join(k["text"] for k in labels if top <= k["mid"] < bottom))
        valid = a if a and a == b and len(hits) == 1 else None
        rows.append(
            dict(
                y=y,
                box=[left, top, x2, bottom],
                first=m["text"],
                second=n.get("text"),
                agreed_code=valid,
                label=label,
            )
        )
    for j, m in enumerate(vie):
        if j not in used and hs_digits(m["text"]):
            rows.append(
                dict(
                    y=m["mid"],
                    box=[left, m["top"], x2, m["bottom"]],
                    first=None,
                    second=m["text"],
                    agreed_code=None,
                    label="",
                )
            )
    return dict(geometry=meta, rows=sorted(rows, key=lambda x: x["y"]))


def run(asset, work=WORK):
    import cv2, pymupdf, numpy as np

    if asset["sha256"] != SIGNED_COPY:
        raise ValueError("Unprofiled image")
    p = Path(work) / "raw" / asset["file"]
    dest = target(SIGNED_COPY, work)
    if filehash(p) != SIGNED_COPY or filehash(Path(work) / "interim/tessdata/vie.traineddata") != MODEL_HASH:
        raise ValueError("Unrecognized source or OCR configuration.")
    engines = subprocess.check_output(
        ["tesseract", "--list-langs"], text=True, stderr=subprocess.STDOUT
    ).splitlines()
    directory = Path(re.search(r'"([^"]+)"', engines[0]).group(1))
    if (
        filehash(directory / "eng.traineddata")
        != "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
    ):
        raise ValueError("Install pinned English language file")
    cv2.setNumThreads(1)
    with pymupdf.open(p) as doc:
        for page_number in range(5, len(doc) + 1):
            out = dest / (str(page_number) + ".json")
            if out.exists():
                continue
            data = evaluate_page(doc[page_number - 1], work)
            write(out, dict(data, source=SIGNED_COPY, page=page_number, revision=REVISION))
            if page_number % 20 == 0:
                print("public grid", page_number, flush=True, file=sys.stderr)


if __name__ == "__main__":
    run({"sha256": SIGNED_COPY, "file": SIGNED_COPY + ".pdf"})


# Page bands checked against the captions on the original 203-page copy.
LIST_STARTS = (5, 11, 13, 15, 16, 22, 25, 49, 105, 135, 138, 188, 190, 201)


def list_for(page):
    from bisect import bisect_right

    return bisect_right(LIST_STARTS, page)


def profile(work):
    directory = target(SIGNED_COPY, work)
    if not directory.is_dir():
        return None
    items = [directory / (str(n) + ".json") for n in range(5, 204)]
    if not all(x.is_file() for x in items):
        return None
    return digest(jsonstr([filehash(x) for x in items]))


from functools import lru_cache


@lru_cache(maxsize=1)
def inspected_codes():
    entries = {}
    with (CFG / "inspected_grid.tsv").open("r", encoding="utf8") as src:
        for r in csv.DictReader(src, delimiter="\t"):
            ident = (int(r["page"]), int(r["row"]))
            if ident in entries:
                raise ValueError("Duplicate image transcription")
            entries[ident] = r
    return entries


def grid_rows(work, page):
    data = read(target(SIGNED_COPY, work) / (str(page) + ".json"))
    if not data or data["source"] != SIGNED_COPY or data["revision"] != REVISION or data["page"] != page:
        raise ValueError("Stale table extraction")
    group = list_for(page)
    yield block(
        f"p{page}.list",
        "Danh mục " + str(group) + " · trang tệp " + str(page),
        "LIST_CONTEXT",
        page=page,
        computed=True,
    )
    if page == 21:
        desc = "Danh mục 5, dòng 59 tiếp từ trang 20 · Vancomycin · Các dạng khác"
        yield block(
            "p21.review1",
            desc + " | 3004.20.99",
            "TABLE_ROW",
            table=group,
            row=1,
            page=page,
            computed_row=True,
            cells=[desc, "30042099"],
            inspected_row="59",
        )
        return
    if group in (6, 14):
        inspected = [
            t.split("\t")
            for t in (CFG / "inspected_hs.tsv").read_text().splitlines()
            if t.startswith(str(page) + "\t")
        ]
        if not inspected:
            raise ValueError("Missing visually checked page")
        for index, (_, ref, codes, description) in enumerate(inspected, 1):
            label = "Dòng " + ref.split("–")[0].rstrip("abcdefgh") + " · " + description
            yield block(
                f"p{page}.review{index}",
                label + " | " + codes,
                "TABLE_ROW",
                table=group,
                row=index,
                page=page,
                computed_row=True,
                cells=[label, codes],
                inspected_row=ref,
            )
        return
    for r, row in enumerate(data["rows"], 1):
        if row["agreed_code"] is None and not any(
            len(re.sub(r"[^0-9]", "", s or "")) >= 5 for s in (row["first"], row["second"])
        ):
            continue
        a, b = row["first"], row["second"]
        code = row["agreed_code"]
        if code and (hs_digits(a) != code or hs_digits(b) != code):
            raise ValueError("Inconsistent OCR agreement")
        checked = inspected_codes().get((page, r))
        if checked:
            if checked["detection_hash"] != digest(jsonstr([page, r, row["y"], a or "", b or ""])):
                raise ValueError("Recheck the position and digits of the scanned cell.")
            if checked["method"] == "FOOTNOTE":
                continue
        text = (row["label"] + " | " + (checked["visible_code"] if checked else a or b or "")).strip()
        yield block(
            f"p{page}.R{r}",
            text,
            "TABLE_ROW",
            table=group,
            row=r,
            page=page,
            ocr=True,
            layout_review=True,
            cells=[row["label"], code or ""],
            grid=dict(
                first=a,
                second=b,
                box=row["box"],
                angle=data["geometry"]["rotation"],
                units="px",
                dpi=data["geometry"]["dpi"],
                agreed_code=code,
                inspection=checked,
            ),
        )
