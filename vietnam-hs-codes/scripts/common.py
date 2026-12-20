from download_sources import *
import unicodedata, re, csv, collections
from datetime import date
import pyarrow as pa, pyarrow.parquet as pq
from word import norm

VER = "VN-TT31-2022"
FROM = date(2022, 12, 30)
RELEASE = "1.0.0"
ASOF = "2026-12-20"
INT = Path("data/interim")
OUT = Path("data/processed")
REP = Path("reports")
for d in [INT, OUT, REP]:
    d.mkdir(exist_ok=True, parents=True)


def save(p, arr):
    assert arr
    t = pa.Table.from_pylist(arr)
    for f in ["effective_from", "effective_to", "published"]:
        if f in t.column_names:
            j = t.column_names.index(f)
            t = t.set_column(j, f, t.column(j).cast(pa.date32()))
    assert not any(pa.types.is_null(f.type) for f in t.schema), t.schema
    # Stage new bytes beside the destination. Never replace a pinned historical table.
    publish = Path(p)
    candidate = publish.with_suffix(".parquet.part")
    pq.write_table(t, candidate, compression="zstd")
    manifest = META / "version_manifest.json"
    if manifest.exists() and publish.parent == OUT:
        pinned = read(manifest)["outputs"].get(str(publish))
        if pinned and (sha(candidate) != pinned or (publish.exists() and sha(publish) != pinned)):
            raise ValueError(
                f"Output differs from the pinned release. Keep {publish} and build in a new directory."
            )
    candidate.replace(publish)


def load(p):
    return pq.read_table(p).to_pylist()


def csvw(p, arr, keys=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys or list(arr[0]))
        w.writeheader()
        w.writerows(arr)


def sources():
    return read(META / "source_manifest.json")


def docs():
    return [a for a in sources() if a["path"].endswith(".doc")]


def pdfs():
    return [a for a in sources() if a["path"].endswith(".pdf") and a["id"].startswith("GAZ")]


def clean(s):
    return norm(re.sub(r"[\x01-\x08\x0e-\x1f]", " ", s))


def depth(s):
    m = re.match(r"^((?:[-–—]\s*)+)", s)
    return len(re.sub(r"\s", "", m[1])) if m else 0


def undash(s):
    return re.sub(r"^(?:[-–—]\s*)+", "", clean(s))


def compact(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s or ""))


def textkey(s):
    return re.sub(r"\s+", "", undash(s or "")).casefold()


def formatted(k):
    return {
        4: k[:2] + "." + k[2:],
        6: k[:4] + "." + k[4:],
        8: k[:4] + "." + k[4:6] + "." + k[6:],
    }.get(len(k), k)


def counts(a, k):
    return dict(collections.Counter(r[k] for r in a))
