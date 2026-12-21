from common import *
from package_data import PUBLIC, FIELDS
from export import SETS
import os, yaml, openpyxl

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"


def test_release_boundary():
    expected = {
        "README.md",
        "README.vi.md",
        "CHANGELOG.md",
        "data/sources.parquet",
        "metadata/catalogue.json",
    }
    assert not any(p.is_symlink() for p in PUBLIC.rglob("*"))
    assert expected == {str(p.relative_to(PUBLIC)) for p in PUBLIC.rglob("*") if p.is_file()}
    rows = load(PUBLIC / "data/sources.parquet")
    assert rows == [
        {k: r[k] for k in FIELDS}
        for r in load(OUT / "sources.parquet")
        if r["role"] != "CONTROL_ONLY"
    ]
    assert len(rows) == 37 and all(
        re.match(r"https://(datafiles|congbaocdn)\.chinhphu\.vn/", r["url"]) for r in rows
    )
    assert read(PUBLIC / "metadata/catalogue.json")["sha256"] == sha(
        PUBLIC / "data/sources.parquet"
    )
    assert all(
        not re.search(
            r"@|/Users/|docs\.google|HG0[14]|[0-9]{12,}|\.xlsx|\.xls\b|customer_id|invoice_number",
            p.read_text(),
        )
        for p in PUBLIC.glob("*.md")
    )


def test_configs():
    from datasets import load_dataset

    for root, names in [(ROOT, SETS), (PUBLIC, ["sources"])]:
        meta = yaml.safe_load((root / "README.md").read_text().split("---")[1])
        assert meta["license"] == "unknown" and [c["config_name"] for c in meta["configs"]] == names
        for c in meta["configs"]:
            files = c["data_files"]
            assert len(files) == 1 and files[0]["split"] == "reference"
            rows = load_dataset(str(root.resolve()), name=c["config_name"], split="reference")
            table = pq.read_table(root / files[0]["path"])
            assert len(rows) == len(table) and rows.column_names == table.column_names
            assert rows[0] == table.slice(0, 1).to_pylist()[0]


def test_formats():
    from validate_dataset import readback

    for name in SETS:
        readback(name, load(OUT / (name + ".parquet")))


def test_stable_exports():
    for k, h in read(META / "version_manifest.json")["outputs"].items():
        assert sha(k) == h


def test_books():
    for p in [
        META / "data_dictionary.xlsx",
        REP / "coverage_report.xlsx",
        Path("research/license_audit.xlsx"),
        Path("research/source_inventory.xlsx"),
    ]:
        wb = openpyxl.load_workbook(p)
        for s in wb:
            assert s.freeze_panes == "B2" and s.auto_filter.ref == s.dimensions and s.max_row > 1
            assert all(c.data_type != "f" for row in s for c in row)
        wb.close()


def test_card_examples():
    for folder in [ROOT, PUBLIC]:
        for filename in ["README.md", "README.vi.md"]:
            sample = (
                (folder / filename)
                .read_text()
                .split(chr(96) * 3 + "python")[1]
                .split(chr(96) * 3)[0]
            )
            try:
                os.chdir(folder)
                exec(sample, {})
            finally:
                os.chdir(ROOT)
