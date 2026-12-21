"""Retrieval invariants and contrasting query examples, not legally verified tariff labels."""

import csv
import unicodedata
from collections import Counter, defaultdict

import pytest
from common import META, REP, read, sha
from retrieval import FIXTURE, samples
from search_index import Index, words


@pytest.fixture(scope="module")
def index(lines):
    return Index(lines)


def test_all_code_prefixes(index, lines):
    expected = defaultdict(list)
    for row in lines:
        code = row["hs_code"]
        assert index.search(row["hs_code_formatted"]) == [code]
        for size in (2, 4, 6, 8):
            expected[code[:size]].append(code)
    for key, values in expected.items():
        assert index.search(key, len(lines)) == values
    assert index.search("01.01") == expected["0101"]
    assert index.search("0101.21") == expected["010121"]
    assert index.search("0101", prefix="010121") == expected["010121"]
    assert index.search("01", prefix="85") == []


def test_invalid_or_generic(index):
    for q in (
        "",
        " ",
        "...",
        "010121000",
        "0101.21.0",
        "77",
        "98",
        "!@#",
        "Other",
        "loai khac",
        "Bộ phận",
    ):
        assert not index.search(q)
    with pytest.raises(ValueError):
        index.search("áo", prefix="01ab")
    with pytest.raises(ValueError):
        index.search("bar", limit=0)
    assert index.search("Loại khác", prefix="0101") == ["01012900", "01013090", "01019000"]
    assert all(c.startswith("61") for c in index.search("áo sơ mi", prefix="61"))


def test_spelling_and_units(index):
    for q in ("Ắc quy khởi động 12V", "ẮC QUI KHỞI ĐỘNG 12 V", "ac quy khoi dong 12 v"):
        assert words(q) == ["ac", "qui", "khoi", "dong", "12", "v"]
        assert index.search(q) == index.search(unicodedata.normalize("NFD", q))
    assert index.search("ắc quy khởi động 12V") == index.search("ac qui khoi dong 12 V")
    assert "khoi" not in index.expand("Ắc quy để xe")
    assert index.search("Mật ong tự nhiên", 1) == index.search("natural honey", 1)
    assert index.search("Ngựa sống", 2) != index.search("Lừa sống", 2)


def test_contrastive_retrieval(index):
    # Assert the visible wording of returned branches rather than deciding the
    # national code, capacity, height band, origin or legal requirements.
    def path(q):
        return index.rows[index.search(q, 1)[0]]["full_description_vi"].casefold()

    assert "khởi động" in path("ắc quy axit chì khởi động 12V")
    assert "phế thải" in path("phế liệu ắc quy axit chì")
    assert "giá đỡ" in path("giá đỡ bình ắc quy")
    assert "nhân tạo" in path("mật ong nhân tạo")
    assert "nhân tạo" not in path("mật ong tự nhiên")
    assert "dệt kim" in path("áo sơ mi nam cotton dệt kim")
    assert not index.search("xyzunknown 65")
    # The only explicit "chargers" leaf refers to power above 100 kVA.
    # Its bare name does not justify a match for a 65 W USB-C query.
    assert not index.search("USB-C charger 65W")
    assert "charger" in index.rows[index.search("battery chargers", 1)[0]]["description_en"].lower()
    assert "khởi động" in path("Ắc qui axit chì dùng để khởi động 12 V")
    assert "khởi động" in path("ắc quy khởi động axit chì 12 V")


def test_probes_are_unlabelled_and_replayable(index):
    rows = read(REP / "synthetic_queries.json")
    assert len(rows) == len({r["id"] for r in rows}) == len({r["query"] for r in rows}) == 21
    paired = [r for r in rows if "pair" in r]
    assert Counter(r["pair"] for r in paired) == {str(k): 2 for k in range(1, 5)}
    assert all(r["review_vi"] for r in paired)
    for raw, r in zip(read(FIXTURE), rows, strict=True):
        assert raw.items() <= r.items() and r["gold"] is None
        assert r["top5"] == index.search(r["query"], 5)
        assert r["top3"] == r["top5"][:3]
        assert r["baseline_top3"] == r["baseline_top5"][:3]
        assert all(c in index.rows for c in r["top5"] + r["baseline_top5"])


def test_diagnostic_separation(lines):
    rows = samples(lines)
    sets = {k: {r["hs_code"] for r in rows if r["sample"] == k} for k in ("longest", "unique")}
    assert sets["longest"].isdisjoint(sets["unique"])
    active = {r["chapter_code"] for r in lines}
    assert all(
        {k[:2] for k in codes} == active and len(codes) == len(active) for codes in sets.values()
    )
    assert all(r["equal_text"] == 1 for r in rows if r["sample"] == "unique")
    with (REP / "self_retrieval.csv").open(encoding="utf8", newline="") as f:
        for r, saved in zip(rows, csv.DictReader(f), strict=True):
            assert all(str(val) == saved[key] for key, val in r.items())
            assert all(
                not saved[key] or 1 <= int(saved[key]) <= len(lines)
                for key in ("baseline_rank", "rank")
            )


def test_retrieval_metadata_and_offline_code_lookup(lines):
    current = read(META / "version_manifest.json")["retrieval_experiment"]
    assert current["version"] == "1.1.0"
    assert all(sha(p) == expected for p, expected in current["inputs"].items())
    local = Index(lines)
    assert local.search("0101.21.00") == ["01012100"]
    assert not hasattr(local, "post")
    assert not any("query" in r or "search_terms" in r for r in lines)
