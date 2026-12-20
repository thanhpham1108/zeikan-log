"""Portable typed datasets, emitted in bounded batches. CSV is a review aid."""

from schema import *
import pyarrow.parquet as pq
import csv, shutil
from collections import Counter
from functools import lru_cache


@lru_cache(maxsize=8192)
def day(s):
    return s if not isinstance(s, str) else date.fromisoformat(s)


@lru_cache(maxsize=8192)
def moment(s):
    t = s if isinstance(s, datetime) else datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError("Naive timestamp")
    return t


def rows(root, name, cols=None, filters=None, batch=8192):
    p = Path(root) / "parquet" / (name + ".parquet")
    if filters:
        yield from pq.read_table(p, columns=cols, filters=filters).to_pylist()
        return
    for block_ in pq.ParquetFile(p).iter_batches(batch, columns=cols):
        yield from block_.to_pylist()


def text_dates(row):
    return {k: v.isoformat() if isinstance(v, (date, datetime)) else v for k, v in row.items()}


def csv_safe(v):
    if not isinstance(v, str):
        return v
    return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v


class Sink:
    def __init__(self, root):
        self.root = Path(root)
        for folder in ("parquet", "csv", "metadata"):
            (self.root / folder).mkdir(exist_ok=True, parents=True)
        self.counts = {}
        self.writers = {}
        self.buffers = {}
        self.spec = {}
        for name, m in TABLES.items():
            self.buffers[name] = []
            self.counts[name] = 0
            self.spec[name] = [
                (c.name, day if c.typ == "d" else moment) for c in m.cols.values() if c.typ in ("t", "d")
            ]

    def add(self, name, d):
        if d.keys() != TABLES[name].cols.keys():
            raise ValueError((name, d.keys() ^ TABLES[name].cols.keys()))
        buf = self.buffers[name]
        buf.append(d)
        if len(buf) >= 6000:
            self.flush(name)

    def flush(self, name):
        data = self.buffers[name]
        spec = self.spec[name]
        m = TABLES[name]
        if name not in self.writers:
            self.writers[name] = pq.ParquetWriter(
                self.root / "parquet" / (name + ".parquet"),
                m.arrow(),
                compression="zstd",
                compression_level=5,
                version="2.6",
                write_statistics=True,
            )
        if not data:
            return
        for row in data:
            for k, conv in spec:
                if row[k] is not None:
                    row[k] = conv(row[k])
        t = pa.Table.from_pylist(data, schema=m.arrow())
        for i in range(t.num_columns):
            if not t.schema.field(i).nullable and t.column(i).null_count:
                raise ValueError((name, t.column_names[i], "unexpected null"))
        self.writers[name].write_table(t)
        self.counts[name] += len(data)
        data.clear()

    def close(self):
        for name in TABLES:
            self.flush(name)
            self.writers[name].close()
        self.writers.clear()
        write(self.root / "metadata/schema.json", dictionary())
        shutil.copy2(CFG / "condition.schema.json", self.root / "metadata/condition.schema.json")
        for n in [
            "regulatory_sources",
            "legal_documents",
            "regulatory_domains",
            "regulatory_rules",
            "document_requirements",
            "review_queue",
            "hs_code_crosswalks",
            "regulatory_change_events",
        ]:
            with (self.root / "csv" / (n + ".csv")).open("w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(list(TABLES[n].cols))
                for row in rows(self.root, n):
                    writer.writerow([csv_safe(s) for s in row.values()])
        return self.counts


def checksum_tree(root):
    return {
        p.relative_to(root).as_posix(): dict(sha256=filehash(p), bytes=p.stat().st_size)
        for p in sorted(Path(root).rglob("*"))
        if p.is_file() and p != Path(root) / "manifest.json"
    }


def snapshot_time(d):
    return max(a["retrieved_at"] for a in [d["page"]] + d["assets"])


def deps_signature(sources, inventory_hash, phase1_hash, at):
    return digest(
        jsonstr(
            [
                at,
                NOM,
                PARSER,
                VERSION,
                inventory_hash,
                phase1_hash,
                [(x["number"], x["snapshot"]) for x in sources],
            ]
        )
    )
