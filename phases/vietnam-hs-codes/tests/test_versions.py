from compare_versions import compare
from common import *
import pytest


def test_compare(tmp_path):
    for j, target in enumerate([tmp_path / "a", tmp_path / "b"]):
        target.mkdir()
        payload = dict(
            effective_from=date(2022, 1, 1 + j),
            effective_to=None,
            unit_vi="kg" if j else "g",
            unit_en="kg",
            description_vi=["a", "b"][j],
            description_en="x",
            parent_node_id=["v1:AA", "v2:BB"][j],
        )
        arr = [
            dict(
                **payload,
                unit="kg",
                hs_code=k,
                hierarchy_node_ids=["v:AA"],
                hierarchy_path_vi=["a"],
                hierarchy_path_en=["b"],
            )
            for k in (["1", "2", "3"] if j else ["1", "4", "5"])
        ]
        save(target / "hs_codes.parquet", arr)
        save(target / "hierarchy.parquet", [dict(**payload, node_id="v:AA")])
        save(
            target / "notes.parquet",
            [
                dict(
                    **payload,
                    node_id="v:AA",
                    note_number=k,
                    note_type="chapter_notes",
                    block_sha256=str(j),
                )
                for k in range(1, 2 + j)
            ],
        )
    a, b = tmp_path / "a", tmp_path / "b"
    links = [
        dict(operation=op, old_code=k, new_code=v, evidence="verified synthetic fixture")
        for op, k, v in [
            ("split", "4", "2"),
            ("split", "4", "3"),
            ("merge", "4", "2"),
            ("merge", "5", "2"),
            ("rename", "1", "1"),
        ]
    ]
    kinds = {x["kind"] for x in compare(a, b, links)}
    assert {
        "verified_split",
        "verified_merge",
        "verified_rename",
        "code_added",
        "code_removed",
        "code_description_vi_modified",
        "code_parent_node_id_modified",
        "code_unit_vi_modified",
        "code_effective_from_modified",
        "note_added",
        "note_block_sha256_modified",
    } <= kinds
    assert not any(x["kind"].startswith("verified_") for x in compare(a, b))
    with pytest.raises(ValueError):
        compare(a, b, links[:1])
    with pytest.raises(ValueError):
        compare(a, b, [dict(links[-1], evidence="")])


def test_identity():
    assert not compare(OUT, OUT)


def test_pinned_table_survives_drift(tmp_path, monkeypatch):
    import common

    monkeypatch.setattr(common, "OUT", tmp_path)
    monkeypatch.setattr(common, "META", tmp_path)
    path = tmp_path / "test.parquet"
    common.save(path, [{"code": "001"}])
    digest = sha(path)
    write(tmp_path / "version_manifest.json", dict(outputs={str(path): digest}))
    with pytest.raises(ValueError):
        common.save(path, [{"code": "002"}])
    assert sha(path) == digest and load(path)[0]["code"] == "001"
