import csv
from pathlib import Path

from zeikan.hs import lookup, respond


def _codes(reply):
    return [candidate["code"] for candidate in reply["candidates"]]


def test_catalog_has_each_official_eight_digit_line_with_source_page():
    directory = Path(__file__).resolve().parents[1] / "zeikan" / "hs"
    urls = (directory / "sources.txt").read_text(encoding="utf-8").splitlines()
    with (directory / "ahtn2022.tsv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    assert len(rows) == len({row["code"] for row in rows}) == 11_414
    assert len(urls) == 18
    assert all(url.startswith("https://g7.cdnchinhphu.vn/") for url in urls)
    for row in rows:
        entry = lookup(row["code"])
        assert row["code"].isdigit() and len(row["code"]) == 8
        assert row["vietnamese"] and row["english"]
        assert entry["source"] == f"{urls[int(row['issue'])]}#page={row['page']}"
        assert int(row["page"]) >= 1


def test_exact_lookup_preserves_leading_zeros_and_parent_description():
    entry = lookup(" 0101.21.00 ")
    assert entry["code"] == "01012100"
    assert "Ngựa" in entry["description"]
    assert "nhân giống" in entry["description"]
    assert "30/12/2022" in entry["release"]
    assert lookup("1012100") is None
    assert lookup("0101") is None
    assert lookup("99999999") is None
    assert _codes(respond("Mã HS 0101.21.00 là gì?", [])) == [entry["code"]]


def test_code_in_question_requires_complete_token():
    for question in (
        "Mã HS 61091010ABC",
        "HS 6109.10.10_HQ",
        "61091010ABC",
        "HS 61091010-ABC",
        "HS 6109-10-10-v2",
        "HS 6109.10.10.ABC",
        "HS 6109.10.10/ABC",
        "HS 6109.10.10.00",
        "HS 6109-ABC",
    ):
        reply = respond(question, [])
        assert not reply["candidates"]
        assert reply["questions"]
    assert _codes(respond("Mã HS: (0101.21.00), đúng không?", [])) == ["01012100"]
    assert _codes(respond("01012100.", [])) == ["01012100"]
    assert _codes(respond("Mã HS 0101-21-00 – mô tả?", [])) == ["01012100"]
    assert _codes(respond("Mã HS 01012100… đúng không?", [])) == ["01012100"]
    assert _codes(respond("Phân nhóm 6109.10, đúng không?", [])) == ["61091010", "61091020"]


def test_prefix_uses_only_catalog_descendants():
    assert _codes(respond("6109.10", [])) == ["61091010", "61091020"]
    reply = respond("Cho xem mã nhóm 5208", [])
    assert 0 < len(reply["candidates"]) <= 6
    assert all(candidate["code"].startswith("5208") for candidate in reply["candidates"])
    assert "mã 8 số" in reply["answer"]
    assert not respond("Mã HS 99999999?", [])["candidates"]


def test_vietnamese_folding_gives_same_garment_candidates():
    accented = respond("Mã HS áo phông cotton dệt kim cho nữ?", [])
    plain = respond("Ma HS ao phong cotton det kim cho nu?", [])
    assert _codes(accented) == _codes(plain)
    assert _codes(plain)[0] == "61091020"
    assert any("Thành phần xơ" in question for question in plain["questions"])


def test_dialogue_reuses_user_product_for_short_material_followup():
    history = [
        {"role": "user", "content": "Tra mã HS áo thun"},
        {"role": "assistant", "content": "Hàng dệt kim hay dệt thoi?"},
    ]
    response = respond("100% cotton, dệt kim, dành cho nam", history)
    assert _codes(response)[0] == "61091010"
    assert all("tỷ lệ" not in question for question in response["questions"])
    assert "61091020" in _codes(respond("Cotton", history))
    changed = respond("Còn vải dệt thoi polyester thì sao?", history)
    assert _codes(changed)
    assert _codes(changed) == _codes(respond("Vải dệt thoi polyester thì sao?", []))


def test_woven_apparel_does_not_return_knitted_apparel():
    reply = respond("Áo sơ mi nam dệt thoi bằng bông", [])
    assert _codes(reply)[0].startswith("6205")
    assert all(not code.startswith("61") for code in _codes(reply))


def test_negated_material_requests_clarification_instead_of_returning_codes():
    for question in (
        "Áo thun dệt kim, không phải cotton",
        "Áo thun dệt kim, không chứa bông",
        "Áo thun dệt kim không làm bằng cotton",
        "Áo thun dệt kim không được may từ vải bông",
        "Áo thun không sản xuất bằng sợi cotton",
        "Áo phông polyester, không cotton",
        "Áo phông dệt kim, 0% cotton",
        "T-shirt without cotton",
        "T-shirt not made of cotton",
        "T-shirt not manufactured from cotton",
        "T-shirt doesn’t contain cotton",
        "T-shirt free of cotton",
        "Cotton-free T-shirt",
    ):
        reply = respond(question, [])
        assert not reply["candidates"]
        assert "thành phần" in reply["questions"][0]


def test_common_goods_and_unrecognized_queries():
    assert _codes(respond("laptop", []))[0] == "84713020"
    assert _codes(respond("Cà phê rang chưa khử caffeine", []))[0].startswith("090121")
    assert any(code.startswith("5603") for code in _codes(respond("Vải không dệt", [])))
    assert not respond("Cảm ơn nhé!", [])["candidates"]
    response = respond("Mã HS cho zzzzqqxx", [])
    assert not response["candidates"]
    assert len(response["questions"]) == 1
