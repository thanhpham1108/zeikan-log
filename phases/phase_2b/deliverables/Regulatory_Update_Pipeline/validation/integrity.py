"""Full key, evidence, count, interval and scope reconciliation. No legal certification."""

from dataset_io import *
from mapping.logic import check, leaves
from mapping.hs import Inventory, PHASE2A
from normalization.registry import P1_SOURCE
from collections import defaultdict
import pyarrow.compute as pc
import time


def require(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def nofail(arr, desc):
    if pc.any(arr).as_py():
        raise ValueError(desc)


def integrity(root=OUT, check_code=True, inventory=None, raw=None):
    root = Path(root)
    manifest = read(root / "manifest.json")
    require(manifest is not None, "Missing manifest")
    require(checksum_tree(root) == manifest["files"], "Dataset file integrity or unexpected path")
    require(set(manifest["counts"]) == set(TABLES), "Schema inventory")
    if check_code:
        require(json.loads((root / "metadata/schema.json").read_text()) == dictionary(), "Dictionary drift")
        require(manifest["reference_hashes"]["dbml"] == digest(dbml()), "DBML content")
        require(manifest["reference_hashes"]["phase_1"] == filehash(P1_SOURCE), "Phase 1 reference changed")
        require(manifest["reference_hashes"]["phase_2a"] == filehash(PHASE2A), "Phase 2A reference changed")
    keys = {}
    seen = Counter()
    checks = {}
    st = time.perf_counter()
    for n, m in TABLES.items():
        p = root / "parquet" / (n + ".parquet")
        f = pq.ParquetFile(p)
        require(f.schema_arrow.equals(m.arrow(), check_metadata=True), "Type drift " + n)
        require(f.metadata.num_rows == manifest["counts"][n], n + " count")
        cols = pq.read_table(p, columns=[m.pk])
        ids = cols[m.pk].combine_chunks()
        require(pc.count_distinct(ids).as_py() == len(ids), "PK " + n)
        keys[n] = ids
    for n, m in TABLES.items():
        p = root / "parquet" / (n + ".parquet")
        table = pq.read_table(p)
        for col in m.cols.values():
            arr = table[col.name]
            if not col.optional:
                require(not arr.null_count, "NULL in " + n + "." + col.name)
            if col.target:
                choices = keys[col.target]
                if n == "hs_regulatory_coverage":
                    arr = pc.unique(arr)
                nofail(
                    pc.invert(pc.is_in(pc.drop_null(arr), value_set=choices)), "Orphan " + n + "." + col.name
                )
                seen["foreign_keys"] += 1
            if col.typ == "j" and n != "hs_regulatory_coverage":
                for batch in (
                    pc.drop_null(arr).iterchunks()
                    if isinstance(pc.drop_null(arr), pa.ChunkedArray)
                    else [pc.drop_null(arr)]
                ):
                    for cell in batch.to_pylist():
                        json.loads(cell)
            if col.typ == "s":
                nofail(pc.match_substring(arr, pattern="\x00"), "Null byte " + n + "." + col.name)
        for fields in m.unique:
            unique = table.select(fields).group_by(fields).aggregate([]).num_rows
            require(unique == len(table), "Duplicate key " + n + " " + str(fields))
            seen["unique_keys"] += 1
        for start, end in [("effective_from", "effective_to"), ("known_from", "known_to")]:
            if end in m.cols:
                nofail(pc.greater_equal(table[start], table[end]), "Invalid interval " + n)
        del table

    def index(n, fields=None):
        return {x[TABLES[n].pk]: x for x in rows(root, n, fields)}

    inv = inventory or Inventory()
    hs = index("hs_reference")
    require({x["hs_code"] for x in hs.values()} == set(inv.data), "Missing HS universe")
    for x in hs.values():
        y = inv.data[x["hs_code"]]
        require(
            x["nomenclature_version"] == NOM and all(str(y[k]) == str(x[k]) for k in x), "Inventory key drift"
        )
    r = index("regulatory_rules")
    ex = index("rule_conditions")
    docs = index("legal_document_versions")
    require(all(d["source_url"].startswith("https://") for d in docs.values()), "Source origin")
    assets = index("source_assets")
    sources = defaultdict(set)
    for a in assets.values():
        require(len(a["sha256"]) == 64 and a["direct_url"].startswith("https://"), "Asset integrity")
        if raw:
            require(
                filehash(Path(raw) / (a["sha256"] + "." + a["file_type"])) == a["sha256"],
                "Missing original file",
            )
    for v in rows(
        root,
        "legal_provisions",
        [
            "asset_id",
            "provision_version_id",
            "document_version_id",
            "parent_version_id",
            "ordinal",
            "content_hash",
            "normalized_text_vi",
        ],
    ):
        require(
            assets[v["asset_id"]]["document_version_id"] == v["document_version_id"], "Source file mismatch"
        )
        require(digest(v["normalized_text_vi"]) == v["content_hash"], "Text digest mismatch")
        if v["parent_version_id"]:
            require(v["parent_version_id"] in sources[v["document_version_id"]], "Invalid parent order")
        sources[v["document_version_id"]].add(v["provision_version_id"])
    require(set(sources) == set(docs), "Document without evidence")
    require(
        {x["document_version_id"] for x in assets.values() if x["is_primary"]} == set(docs),
        "Document lacks primary asset",
    )
    require(len({x["document_id"] for x in docs.values()}) == len(docs), "Multiple current versions")
    if manifest["counts"]["regulatory_rules"]:
        require(len({u["rule_code"] for u in r.values()}) == len(r), "Duplicate current rule code")
        require(
            all(x["verification_status"] == "PENDING_VERIFICATION" for x in r.values()),
            "Research release includes an approval",
        )
        for field in ("direction", "hs_code", "registered_at", "origin_code"):
            require(
                any(x["column_name"] == field for x in rows(root, "phase1_attributes", ["column_name"])),
                "Missing Phase 1 reference " + field,
            )
    for v in rows(root, "legal_relationships"):
        require(v["evidence_id"] in sources[v["source_version_id"]], "Edge source mismatch")
        if v["target_provision_version_id"]:
            require(
                any(
                    s["document_id"] == v["target_document_id"]
                    and v["target_provision_version_id"] in sources[sid]
                    for sid, s in docs.items()
                ),
                "Edge target mismatch",
            )
    primary = Counter(
        v["rule_version_id"] for v in rows(root, "rule_sources") if v["evidence_role"] == "PRIMARY"
    )
    names = read(root / "metadata/facts_vi.json")
    require(names and all(names.values()), "Empty Vietnamese fact labels")
    triggers = Counter()
    for x in ex.values():
        tree = check(json.loads(x["condition_json"]))
        require(set(json.loads(x["fields_json"])) <= set(names), "Missing Vietnamese field name")
        require(set(json.loads(x["fields_json"])) == {v["field"] for v in leaves(tree)}, "Condition metadata")
        if x["condition_role"] == "TRIGGER":
            triggers[x["rule_version_id"]] += 1
    require(
        primary == triggers == Counter({k: 1 for k in r}), "Missing or multiple primary evidence or trigger"
    )
    for n, role in [("document_requirements", "DOCUMENT"), ("rule_exceptions", "EXCEPTION")]:
        for d in rows(root, n):
            if d["condition_id"]:
                cond = ex[d["condition_id"]]
                require(
                    cond["condition_role"] == role and cond["rule_version_id"] == d["rule_version_id"],
                    "Foreign condition",
                )
    spec = defaultdict(set)
    scope_owners = defaultdict(set)
    cv = defaultdict(set)
    for s in rows(root, "scope_expressions"):
        require(s["original_expression_vi"].strip() and s["target_nomenclature"] == NOM, "Scope evidence")
        c = set(inv.expand(json.loads(s["expression_json"])))
        require(len(c) == s["candidate_count"], "Expansion size " + s["scope_id"])
        spec[s["scope_id"]] = c
    for link in rows(root, "rule_scopes"):
        scope_owners[link["scope_id"]].add(link["rule_version_id"])
    require(
        set(scope_owners) == set(spec) or read(root / "metadata/profile_gaps.json")["unsupported"],
        "Unlinked scope",
    )
    expected = sum(len(v) * len(scope_owners[k]) for k, v in spec.items())
    cutoff = date.fromisoformat(manifest["research_cutoff"])
    hs_mapped = set()
    exp = set()
    imp = set()
    outside = set()
    for link in rows(root, "rule_hs_mappings"):
        rv = link["rule_version_id"]
        rule = r[rv]
        sid = link["scope_id"]
        x = hs[link["record_id"]]
        require(rv in scope_owners[sid] and x["hs_code"] in spec[sid], "Code outside legal scope")
        require(
            link["last_verified"] is None and link["verification_status"] != "VERIFIED", "Spurious approval"
        )
        if valid_on(cutoff, link["effective_from"], link["effective_to"]):
            hs_mapped.add(link["record_id"])
            if rule["domain_id"] != "TARIFF_POLICY":
                outside.add(x["record_id"])
            for dr in ("IMPORT", "EXPORT") if rule["trade_direction"] == "BOTH" else [rule["trade_direction"]]:
                (imp if dr == "IMPORT" else exp).add(x["record_id"])
                cv[x["record_id"], rule["domain_id"], dr].add(rv)
    require(expected == manifest["counts"]["rule_hs_mappings"], "Missing expansions")
    cols = "record_id domain_id trade_direction research_status candidate_count applicable_count candidate_rules_json applicable_rules_json unresolved_conditions_json reference_date verification_status".split()
    for block_ in pq.ParquetFile(root / "parquet/hs_regulatory_coverage.parquet").iter_batches(
        30000, columns=cols
    ):
        a = pa.Table.from_batches([block_])
        empty = pc.equal(a["candidate_count"], 0)
        for k, v in [
            ("reference_date", cutoff),
            ("applicable_count", 0),
            ("applicable_rules_json", "[]"),
            ("verification_status", "NOT_VERIFIED"),
        ]:
            nofail(pc.not_equal(a[k], v), "Claims beyond evidence")
        nofail(pc.not_equal(empty, pc.equal(a["candidate_rules_json"], "[]")), "Empty coverage mismatch")
        nofail(
            pc.not_equal(
                empty, pc.is_in(a["research_status"], value_set=pa.array(["DISCOVERED", "NOT_RESEARCHED"]))
            ),
            "Coverage status mismatch",
        )
        nofail(
            pc.invert(pc.is_in(a["trade_direction"], value_set=pa.array(["IMPORT", "EXPORT"]))),
            "Coverage direction",
        )
        for v in a.filter(pc.invert(empty)).to_pylist():
            ids = json.loads(v["candidate_rules_json"])
            k = v["record_id"], v["domain_id"], v["trade_direction"]
            require(
                len(ids) == v["candidate_count"] and set(ids) == cv.pop(k, None), "Coverage dependency mismatch"
            )
            json.loads(v["unresolved_conditions_json"])
    require(
        not cv
        and manifest["counts"]["hs_regulatory_coverage"] == len(hs) * len(keys["regulatory_domains"]) * 2,
        "Coverage universe",
    )
    for field, value in [
        ("mapped", len(hs_mapped)),
        ("import_mapped", len(imp)),
        ("export_mapped", len(exp)),
        ("outside_tariff", len(outside)),
    ]:
        require(manifest["coverage"][field] == value, "Counter drift " + field)
    for x in manifest["metrics"]:
        if x["denominator"]:
            require(x["percent"] == round(100 * x["numerator"] / x["denominator"], 3), "Metric mismatch")
    return dict(
        ok=True,
        tables=len(keys),
        rows=sum(len(x) for x in keys.values()),
        **seen,
        mappings=expected,
        elapsed_seconds=round(time.perf_counter() - st, 3),
    )


if __name__ == "__main__":
    import sys

    print(integrity(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT, raw=WORK / "raw"))
