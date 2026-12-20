from common import *


def test_specific(lines):
    a = {r["hs_code"]: r for r in lines}
    assert a["01012100"]["hierarchy_path_en"][-2:] == ["Horses:", "Pure-bred breeding animals"]
    assert "Clupea harengus" in a["03055400"]["description_vi"]
    assert "(SEN)" in a["39173291"]["description_vi"]
    assert "Loại khác" == a["97069000"]["description_vi"]


def test_bilingual(lines):
    for r in lines:
        for lng in ("vi", "en"):
            assert r["search_text_" + lng].endswith(" > ".join(r["hierarchy_path_" + lng]))
            assert r["description_" + lng] == r["hierarchy_path_" + lng][-1]


def test_legal_locators(tree):
    a = load(OUT / "notes.parquet")
    assert [r["note_number"] for r in a if not r["node_id"]] == list("123456")
    assert all(re.fullmatch("[0-9a-f]{64}", r["block_sha256"]) for r in a)


def test_notes_original():
    from word import main_text

    markers = read(INT / "markers.json")
    assert len([m for m in markers if m["label"].startswith("Chú giải")]) == sum(
        r["note_type"] != "general_rule" for r in load(OUT / "notes.parquet")
    )
    assert all(
        "Chương" in main_text(x["path"]) or "Mã hàng" in main_text(x["path"]) for x in docs()
    )
