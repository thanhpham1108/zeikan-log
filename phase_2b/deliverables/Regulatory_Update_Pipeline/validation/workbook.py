"""Independent comparison of the packaged XLSX and the underlying Parquet rows."""

from pathlib import Path
from collections import Counter, defaultdict
from zipfile import ZipFile
from openpyxl import load_workbook
from dataset_io import rows
from regbase import OUT, WORK, read, write, filehash, jsonstr
from scripts.workbook import MAPPING, REVIEW, NAMES


def verify(book=None, root=OUT):
    root = Path(root)
    book = Path(book or root.parent / "Regulatory_Knowledge_Base.xlsx")
    with ZipFile(book) as z:
        assert z.testzip() is None and not any(
            "vbaProject" in name or "externalLinks/" in name for name in z.namelist()
        )
    wb = load_workbook(book, data_only=False, read_only=False)
    try:
        assert wb.sheetnames == NAMES
        m = read(root / "manifest.json")
        c = m["counts"]
        main = wb.worksheets[0]
        assert [main.cell(4, col).value for col in (1, 3, 5)] == [c["hs_reference"], c["rule_hs_mappings"], 0]
        assert filehash(root / "manifest.json") in main["A27"].value
        tabs = {i: s for i, s in enumerate(wb.worksheets, 1)}
        raw = {
            2: "regulatory_sources",
            3: "legal_document_versions",
            6: "regulatory_rules",
            8: "document_requirements",
            9: "rule_conditions",
            10: "rule_exceptions",
            11: "legal_relationships",
            12: "hs_reference",
            13: "regulatory_change_events",
            15: "review_queue",
        }

        def vals(i):
            return list(tabs[i].iter_rows(min_row=4, values_only=True))

        counts = {}
        links = 0
        internal = 0
        cell_count = 0
        for i, ws in tabs.items():
            assert ws.freeze_panes and ws.auto_filter.ref and ws.sheet_state == "visible"
            for row in ws.iter_rows():
                for cell in row:
                    assert cell.data_type not in ("e", "f"), (ws.title, cell.coordinate)
                    if cell.value is not None:
                        cell_count += 1
                    if getattr(cell, "hyperlink", None):
                        h = cell.hyperlink
                        if h.location and not h.target:
                            assert h.location.split("!")[0].strip("'") in NAMES
                            internal += 1
                        else:
                            assert h.target.startswith("https://"), h.target
                            links += 1
            if i == 1:
                continue
            count = ws.max_row - 3
            counts[ws.title] = count
            assert count > 0 and main.cell(6 + i, 3).value == count
            assert main.cell(6 + i, 1).value == ws.title
            if i in raw:
                assert count == c[raw[i]]
            assert ws.auto_filter.ref.endswith(str(ws.max_row))
        assert internal == 32 and links > c["legal_documents"]
        for i, h in ((7, MAPPING), (15, REVIEW)):
            assert [x.value for x in tabs[i][3]][: len(h.split("|"))] == h.split("|")
            assert len(tabs[i].conditional_formatting) > 0

        def match(i, col, table, field):
            values = {r[field] for r in rows(root, table, [field])}
            assert values == {r[col - 1] for r in vals(i)}, (i, col, table, field)

        for i, col, t, f in [
            (2, 1, "regulatory_sources", "source_id"),
            (3, 23, "legal_document_versions", "document_version_id"),
            (4, 17, "rule_sources", "provision_version_id"),
            (6, 21, "regulatory_rules", "rule_version_id"),
            (8, 17, "document_requirements", "requirement_id"),
            (9, 7, "rule_conditions", "condition_id"),
            (10, 9, "rule_exceptions", "exception_id"),
            (11, 12, "legal_relationships", "relationship_id"),
            (12, 13, "hs_reference", "record_id"),
            (13, 12, "regulatory_change_events", "change_event_id"),
            (15, 1, "review_queue", "issue_id"),
        ]:
            match(i, col, t, f)
        assert len(vals(5)) == 2 * c["regulatory_domains"]
        assert sum(t[7] for t in vals(5)) == m["coverage"]["mapped_cells"]
        assert sum(t[5] for t in vals(14)) == c["regulatory_update_impacts"]
        assert sum(t[17] for t in vals(6)) == c["rule_hs_mappings"]
        assert set(t[0] for t in vals(17)) == set(read(root / "metadata/facts_vi.json"))
        assert len(vals(16)) == len(m["metrics"])
        for row, metric in zip(vals(16), m["metrics"], strict=True):
            assert row[:5] == tuple(
                metric[k] for k in ("metric_id", "definition_vi", "numerator", "denominator", "percent")
            )
        records = {v["record_id"]: v["hs_code"] for v in rows(root, "hs_reference", ["record_id", "hs_code"])}
        rules = {v["rule_version_id"]: v for v in rows(root, "regulatory_rules")}
        sample = read(root / "metadata/sample_checks.json")
        selected = {v[0]: v for v in vals(7)}
        assert len(selected) == counts[tabs[7].title]
        got = set()
        by = defaultdict(set)
        for mapp in rows(root, "rule_hs_mappings"):
            k = mapp["rule_version_id"]
            obj = rules[k]
            c_ = records[mapp["record_id"]]
            identifier = mapp["mapping_id"]
            if c_ in sample:
                assert identifier in selected
            if identifier in selected:
                v = selected[identifier]
                assert (
                    v[1] == c_
                    and v[2] == m["nomenclature_version"]
                    and v[4] == obj["domain_id"]
                    and v[5] == obj["trade_direction"]
                )
                assert (
                    v[10] == obj["rule_id"]
                    and v[11] == mapp["mapping_type"]
                    and v[20] is None
                    and v[21] == mapp["verification_status"]
                )
                assert (
                    v[23] == obj["rule_code"]
                    and v[30] == mapp["scope_id"]
                    and v[31] == k
                    and v[32] == mapp["record_id"]
                )
                got.add(identifier)
            at = m["research_cutoff"]
            if mapp["effective_from"].isoformat() <= at and (
                not mapp["effective_to"] or mapp["effective_to"].isoformat() > at
            ):
                for dr in ["IMPORT", "EXPORT"]:
                    if obj["trade_direction"] in ("BOTH", dr):
                        by[c_, dr].add(k)
        assert got == set(selected)
        for code, v in sample.items():
            assert sorted(rules[r]["rule_code"] for r in by[code, v["direction"]]) == v["direct_candidates"]
        for r in vals(12):
            assert (
                isinstance(r[0], str)
                and r[0] == records[r[12]]
                and r[1] == r[0][:2]
                and r[3] == len(by[r[0], "IMPORT"])
                and r[4] == len(by[r[0], "EXPORT"])
            )
        assert tabs[12]["A4"].value == "01012100"
        assert all(t[10] for t in vals(15))
        return dict(
            ok=True,
            sheet_count=17,
            nonempty_cells=cell_count,
            source_links=links,
            internal_links=internal,
            rows=counts,
            workbook_sha=filehash(book),
            data_sha=filehash(root / "manifest.json"),
        )
    finally:
        wb.close()


if __name__ == "__main__":
    result = verify()
    write(WORK / "checkpoints/workbook_qa.json", result)
    print(jsonstr(result))
