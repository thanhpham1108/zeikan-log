"""Download only listed public attachments. No authentication or site crawling."""

import json, hashlib, subprocess, tempfile, datetime as dt, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
META = Path("metadata")


def read(f):
    return json.loads(Path(f).read_text("utf8"))


def write(f, v):
    p = Path(f)
    p.parent.mkdir(exist_ok=True, parents=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    tmp.replace(p)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fetch(url, tmp):
    subprocess.run(
        [
            "curl",
            "-fLsS",
            "--max-time",
            "125",
            "--retry",
            "2",
            "--connect-timeout",
            "13",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            url,
            "-o",
            str(tmp),
        ],
        check=True,
    )


def run(offline=False):
    path = META / "source_manifest.json"
    hist = {x["id"]: x for x in read(path)} if path.exists() else {}
    manifests = []
    for x in read(META / "downloads.json"):
        k = x["id"]
        name = x.get("filename", x["url"].split("/")[-1])
        file = Path("data/raw") / ("gazette" if k.startswith("GAZ") else k) / x["version"] / name
        file.parent.mkdir(parents=True, exist_ok=True)
        if not file.exists():
            if offline:
                raise FileNotFoundError(file)
            tmp = file.with_suffix(".part")
            fetch(x["url"], tmp)
            assert (
                tmp.read_bytes()[:2]
                == {".doc": b"\xd0\xcf", ".pdf": b"%P", ".xlsx": b"PK"}[file.suffix]
            ), file
            if k in hist and sha(tmp) != hist[k]["sha256"]:
                raise ValueError(
                    "Changed release. Use check_updates.py, preserve prior snapshot: " + k
                )
            tmp.rename(file)
        stamp = dt.datetime.fromtimestamp(file.stat().st_mtime, dt.timezone.utc).isoformat()
        size = file.stat().st_size
        h = sha(file)
        if k in hist:
            assert hist[k]["sha256"] == h and hist[k]["url"] == x["url"], k
            stamp = hist[k]["downloaded_at"]
        r = dict(
            x,
            original_filename=x.get("original_filename", name),
            path=str(file),
            downloaded_at=stamp,
            bytes=size,
            sha256=h,
        )
        manifests.append(r)
        if k not in hist:
            write(
                path,
                manifests
                + list(v for j, v in hist.items() if j not in {z["id"] for z in manifests}),
            )
        print(k, size, flush=True)
    write(path, manifests)


if __name__ == "__main__":
    run("--offline" in sys.argv)
