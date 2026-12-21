"""Local-only OCR for signed, public, image-only regulatory PDFs. Never auto-verified."""

from regbase import *
from parsers.material import cached, catalog, block
import shutil, subprocess, sys

ENGINE_ID = "vie-fast-1"
MODEL_HASH = "79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1"


def target(asset, page, work=WORK):
    return Path(work) / "interim" / "ocr" / asset["sha256"] / (ENGINE_ID + "-" + str(page) + ".json")


def resolved(asset, work=WORK):
    rec, used = cached(asset, work)
    if rec["scans"]:
        blocks = []
        inspected = read(CFG / "page_inspections.json", {}).get(asset["sha256"], {})
        from parsers.grid import SIGNED_COPY, profile, grid_rows

        grid = asset["sha256"] == SIGNED_COPY and profile(work)
        patches = read(CFG / "transcriptions.json", {}).get(asset["sha256"], {})
        for b in rec["blocks"]:
            if b["kind"] != "SCAN":
                blocks.append(b)
                continue
            reviewed = inspected.get(str(b["page"]))
            if reviewed:
                if reviewed["heading"]:
                    blocks.append(
                        block(f"p{b['page']}.heading", reviewed["heading"], page=b["page"], inspected=True)
                    )
                continue
            result = read(target(asset, b["page"], work), {})
            if (
                result.get("model_sha256") == MODEL_HASH
                and result.get("source") == asset["sha256"]
                and result.get("blocks")
            ):
                for text in result["blocks"]:
                    patch = patches.get(text["loc"])
                    if patch and digest(text["raw"]) == patch["machine_hash"]:
                        text = dict(text, ocr_raw=text["raw"], raw=patch["transcription_vi"], transcribed=True)
                    blocks.append(text)
                if grid and b["page"] >= 5:
                    blocks.extend(grid_rows(work, b["page"]))
            else:
                blocks.append(b)
        rec["blocks"] = blocks
        rec["ocr_pages"] = len({b["page"] for b in blocks if b.get("ocr")})
    return rec, used


def ocr_public(doc, work=WORK):
    import pymupdf

    if doc["source_id"] not in ("GAZETTE", "VANBAN", "MOIT", "TRAV", "QUACERT", "SKDS"):
        raise ValueError("Unsupported source")
    model = Path(work) / "interim/tessdata/vie.traineddata"
    if not shutil.which("tesseract") or filehash(model) != MODEL_HASH:
        raise ValueError("Install pinned public language data")
    for a in doc["assets"]:
        if a["kind"] != "pdf":
            continue
        rec, _ = cached(a, work)
        targets = {
            b["page"] for b in rec["blocks"] if b["kind"] == "SCAN" and not target(a, b["page"], work).exists()
        }
        if not targets:
            continue
        with pymupdf.open(Path(work) / "raw" / a["file"]) as pdf:
            print(doc["number"], len(targets), flush=True, file=sys.stderr)
            for page in sorted(targets):
                p = pdf[page - 1]
                blocks = []
                if p.get_images() or p.get_drawings():
                    im = p.get_pixmap(dpi=210, colorspace=pymupdf.csGRAY, alpha=False)
                    if im.width * im.height > 20000000:
                        raise ValueError("Large raster")
                    r = subprocess.run(
                        [
                            "tesseract",
                            "stdin",
                            "stdout",
                            "--tessdata-dir",
                            str(model.parent),
                            "-l",
                            "vie",
                            "--psm",
                            "6",
                        ],
                        input=im.tobytes("png"),
                        capture_output=True,
                        check=True,
                        timeout=60,
                        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                    )
                    for line, v in enumerate(r.stdout.decode().splitlines(), 1):
                        if norm(v):
                            blocks.append(
                                block(f"p{page}.ocr{line}", v, page=page, ocr=True, layout_review=True)
                            )
                write(
                    target(a, page, work),
                    dict(model_sha256=MODEL_HASH, source=a["sha256"], page=page, blocks=blocks),
                )


if __name__ == "__main__":
    for doc in catalog():
        ocr_public(doc)
