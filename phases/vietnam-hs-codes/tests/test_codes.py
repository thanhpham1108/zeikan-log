from common import *
from check_updates import check


def test_source_bytes():
    assert all(r["state"] == "unchanged" for r in check())


def test_reference(lines):
    assert (
        len({r["record_id"] for r in lines}) == len(lines) == read(META / "reference.json")["lines"]
    )
    assert all(
        r["hs_code_formatted"].replace(".", "") == r["hs_code"]
        and re.fullmatch("[0-9]{8}", r["hs_code"])
        for r in lines
    )


def test_pdf_occurrences(lines):
    evidence = read(INT / "pdf_index.json")
    assert {k: sum(hit[3] >= 750 for hit in a) for k, a in evidence.items()} == {
        r["hs_code"]: 1 for r in lines
    }


def test_unit(lines):
    assert [(r["hs_code"], r["unit"], r["unit_basis"]) for r in lines if r["unit_vi"] is None] == [
        ("53012100", "kg", "EN")
    ]


def test_dates(lines):
    assert all(
        r["effective_from"] == date(2022, 12, 30) and r["effective_to"] is None for r in lines
    )
