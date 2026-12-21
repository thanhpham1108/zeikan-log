"""Private local SQL and FTS5 index. Shipped datasets contain no search cache or embeddings."""

from dataset_io import *
from mapping.hs import *
import sqlite3, contextlib
from collections import defaultdict
from contextlib import closing


def signature(root):
    return filehash(Path(root) / "manifest.json")


def index_path(root, work):
    return Path(work) / "interim/search" / ("r3-" + signature(root) + ".sqlite")


def sql_rows(db, query, args=()):
    return [dict(v) for v in db.execute(query, args)]


def placeholders(seq):
    return ",".join("?" for _ in seq)


def clean_fts(q):
    return " AND ".join('"' + w + '"' for w in re.findall("[a-z0-9]+", fold(q))[:16])


def init_index(root=OUT, work=WORK, *, force=False, inventory=None):
    root = Path(root)
    file = index_path(root, work)
    binding = read(root / "manifest.json")
    if binding["reference_hashes"]["phase_2a"] != filehash(PHASE2A):
        raise ValueError("HS edition or reference changed")
    if not binding.get("files") or checksum_tree(root) != binding["files"]:
        raise ValueError("Research snapshot differs from the manifest")
    if file.exists() and not force:
        return file, True
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix("." + str(os.getpid()) + ".tmp")
    tmp.unlink(missing_ok=True)
    with closing(sqlite3.connect(tmp)) as db:
        db.execute("PRAGMA journal_mode=OFF")
        db.execute("PRAGMA synchronous=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("BEGIN")
        for name, table in TABLES.items():
            if name in ("hs_regulatory_coverage", "verification_records", "source_sync_history"):
                continue
            fields = [c for c in table.cols if not (name == "legal_provisions" and c == "original_text_vi")]
            spec = ",".join(
                '"'
                + c
                + '" '
                + ("INTEGER" if table.cols[c].typ in ("i", "l", "b") else "TEXT")
                + (" PRIMARY KEY" if c == table.pk else "")
                for c in fields
            )
            db.execute("CREATE TABLE " + name + " (" + spec + ")")
            stm = "INSERT INTO " + name + " VALUES (" + placeholders(fields) + ")"
            for batch in pq.ParquetFile(root / "parquet" / (name + ".parquet")).iter_batches(
                4096, columns=fields
            ):
                values = [batch.column(j).to_pylist() for j in range(batch.num_columns)]
                for j, key_ in enumerate(fields):
                    if table.cols[key_].typ in ("d", "t"):
                        values[j] = [v.isoformat() if v is not None else None for v in values[j]]
                db.executemany(stm, zip(*values, strict=True))
            for j, (cols, unique) in enumerate(indexes(table)):
                db.execute(
                    "CREATE "
                    + ("UNIQUE " if unique else "")
                    + "INDEX i_"
                    + name
                    + "_"
                    + str(j)
                    + " ON "
                    + name
                    + "("
                    + ",".join(cols)
                    + ")"
                )
        db.execute(
            'CREATE VIRTUAL TABLE legal_search USING fts5(text_vi,content="",tokenize="unicode61 remove_diacritics 2")'
        )
        db.create_function("fold", 1, fold, deterministic=True)
        db.execute(
            "INSERT INTO legal_search(rowid,text_vi) SELECT rowid,fold(normalized_text_vi) FROM legal_provisions"
        )
        db.execute(
            'CREATE VIRTUAL TABLE goods_search USING fts5(code UNINDEXED,description,tokenize="unicode61 remove_diacritics 2")'
        )
        inv = inventory or Inventory()
        db.executemany(
            "INSERT INTO goods_search VALUES (?,?)",
            (
                (c, fold(v["full_description_vi"]) + " " + fold(v["full_description_en"]))
                for c, v in inv.data.items()
            ),
        )
        db.execute("CREATE INDEX i_cas_valid ON chemical_identifiers(cas_number,checksum_valid)")
        db.execute("CREATE INDEX i_scope_group ON scope_expressions(group_code)")
        db.execute(
            "CREATE VIEW citations AS SELECT p.provision_version_id,p.provision_id,p.article_number,p.clause_number,p.point_number,p.appendix_number,p.source_location,p.source_page,p.row_number,p.source_location AS address,p.normalized_text_vi AS excerpt_vi,p.signals,p.verification_status AS extraction_status,p.document_version_id,p.parent_version_id,v.source_url,v.effective_from AS document_start,v.effective_to AS document_end,v.temporal_status,v.known_from AS document_known,v.checked_at,d.document_id,d.document_number,d.legal_character,a.direct_url,a.sha256 FROM legal_provisions p JOIN legal_document_versions v USING(document_version_id) JOIN legal_documents d USING(document_id) JOIN source_assets a USING(asset_id)"
        )
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Search index verification failed")
    tmp.replace(file)
    return file, False


def open_index(root=OUT, work=WORK):
    file, _ = init_index(root, work)
    db = sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


def article_context(db, provision):
    sql = """WITH RECURSIVE path(id,level) AS (SELECT ?,0 UNION ALL
 SELECT p.parent_version_id,level+1 FROM path JOIN legal_provisions p ON p.provision_version_id=path.id
 WHERE p.parent_version_id IS NOT NULL AND level<14)
 SELECT c.*,path.level FROM path JOIN citations c ON path.id=c.provision_version_id ORDER BY level DESC"""
    return sql_rows(db, sql, (provision,))


if __name__ == "__main__":
    import sys

    print(init_index(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT))
