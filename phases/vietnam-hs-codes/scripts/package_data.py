"""Build local data cards, isolated metadata catalogue and version fingerprints."""

from common import *
import yaml

PUBLIC = Path("huggingface_release")
FIELDS = {
    "source_id": ("Local file key", "Mã tệp nội bộ"),
    "url": ("Government attachment URL", "Địa chỉ tệp công khai"),
    "published": ("Gazette date if known", "Ngày đăng Công báo nếu biết"),
    "role": ("Role in source verification", "Vai trò đối chứng"),
    "sha256": ("SHA-256 of file bytes", "SHA-256 trên tệp nguồn"),
}


def front(public, tables):
    cfg = [
        dict(
            config_name=k,
            data_files=[
                dict(
                    split="reference",
                    path=("data/" if public else "data/processed/") + k + ".parquet",
                )
            ],
        )
        for k in tables
    ]
    head = dict(
        pretty_name="Vietnam HS Codes"
        + (" — source catalogue only" if public else " — internal reference"),
        language=["vi", "en"],
        license="unknown",
        tags=["customs", "vietnam", "reference-data"],
        configs=cfg,
    )
    return "---\n" + yaml.safe_dump(head, allow_unicode=True, sort_keys=False) + "---\n"


def publish():
    (PUBLIC / "data").mkdir(parents=True, exist_ok=True)
    rows = []
    for r in load(OUT / "sources.parquet"):
        if r["role"] == "CONTROL_ONLY":
            continue
        assert re.fullmatch("GAZ-[0-9]{5}|TT72", r["source_id"])
        assert re.fullmatch(
            r"https://(?:congbaocdn|datafiles)\.chinhphu\.vn/[a-zA-Z0-9./_-]+", r["url"]
        )
        assert r["role"] in ["EFFECTIVE_DATE", "ANNEX_TEXT", "PDF_EVIDENCE"]
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        rows.append({k: r[k] for k in FIELDS})
    save(PUBLIC / "data/sources.parquet", rows)
    write(
        PUBLIC / "metadata/catalogue.json",
        dict(
            version=RELEASE,
            as_of=ASOF,
            fields=FIELDS,
            rows=len(rows),
            sha256=sha(PUBLIC / "data/sources.parquet"),
        ),
    )
    for lang, vi in [("README.md", False), ("README.vi.md", True)]:
        body = (Path("templates") / ("catalogue." + lang)).read_text("utf8")
        card = (
            front(True, ["sources"])
            + body
            + "\n"
            + "\n".join("- `" + k + "` — " + v[int(vi)] for k, v in FIELDS.items())
            + "\n"
        )
        (PUBLIC / lang).write_text(card, "utf8")
    (PUBLIC / "CHANGELOG.md").write_text(
        "# 1.0.0\n\nInitial offline candidate. Government attachment identifiers and verification metadata only. No tariff records.\n",
        "utf8",
    )


def run():
    schema = read(META / "schema.json")
    for path, vi in [("README.md", False), ("README.vi.md", True)]:
        s = front(False, schema) + (Path("templates") / path).read_text("utf8")
        s += "\n" + Path("templates/examples.md").read_text("utf8")
        s += (
            "\n## "
            + ("Từ điển trường" if vi else "Feature dictionary · Vietnamese definitions")
            + "\n"
        )
        for table, fields in schema.items():
            s += (
                "\n### "
                + table
                + "\n\n| Field | Type | Nullable | Definition · derivation | Constraints |\n|---|---|---|---|---|\n"
            )
            for f in fields:
                s += "| `{field}` | {type} | {nullable} | {description} · {derivation} | {constraints} |\n".format(
                    **f
                )
        Path(path).write_text(s, "utf8")
    publish()
    files = {
        str(p): sha(p)
        for base in [OUT, Path("exports")]
        for p in sorted(base.rglob("*"))
        if p.suffix in (".csv", ".jsonl", ".parquet")
    }
    write(
        META / "version_manifest.json",
        dict(
            dataset_release=RELEASE,
            pipeline="1.0.0",
            retrieval_experiment=dict(
                version="1.1.0",
                inputs={
                    str(script): sha(script)
                    for script in [
                        Path("scripts/search_index.py"),
                        Path("scripts/retrieval.py"),
                        Path("scripts/retrieval_queries.json"),
                    ]
                },
            ),
            nomenclature=VER,
            hs="HS 2022",
            ahtn="AHTN 2022",
            effective_from=FROM.isoformat(),
            effective_to=None,
            as_of=ASOF,
            translation="Official bilingual Annex I " + VER,
            source_versions={
                r["id"]: dict(version=r["version"], sha256=r["sha256"]) for r in sources()
            },
            dependencies=Path("requirements.lock").read_text().splitlines(),
            python=sys.version.split()[0],
            seed=None,
            outputs=files,
        ),
    )


if __name__ == "__main__":
    run()
