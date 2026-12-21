"""Synthetic public-appendix layouts only. No document from a customer."""

import pytest
import openpyxl
from parsers.material import parse_file


@pytest.mark.parametrize(
    "kind,text,code",
    [
        ("csv", '\ufeff"Mã HS","Tên hàng"\r\n"01012100","Dòng một,\ndòng hai"\r\n', "01012100"),
        ("xml", '<root xmlns="urn:fixture"><hs>01012100</hs><label>Tên hàng</label></root>', "01012100"),
        ("json", '[{"hs":"01012100","label":"Tên hàng"},{"extra":null}]', "01012100"),
        ("html", "<h2>Phụ lục I</h2><table><tr><td>01012100</td><td>Tên hàng</td></tr></table>", "01012100"),
    ],
)
def test_portable_text_inputs(tmp_path, kind, text, code):
    path = tmp_path / ("source." + kind)
    path.write_text(text, encoding="utf8")
    data = parse_file(path, kind)
    assert data and any(code in r["raw"] for r in data)
    assert len(set(x["loc"] for x in data)) == len(data)
    assert "Tên hàng" in " ".join(x["raw"] for x in data)
    if kind == "csv":
        assert len(data) == 2 and data[1]["cells"] == [code, "Dòng một,\ndòng hai"]


@pytest.mark.parametrize("raw,fmt", [("01012100", "General"), (1012100, "00000000")])
def test_merged_leading_zero_in_context(tmp_path, raw, fmt):
    w = openpyxl.Workbook()
    ws = w.active
    ws.title = "Nhóm một"
    ws.append(["Mã số", "Phạm vi"])
    ws.append([raw, "Hàng A"])
    ws.append([None, "Hàng B"])
    ws["A2"].number_format = fmt
    ws.merge_cells("A2:A3")
    w.create_sheet("Nhóm hai").append(["01012900", "Hàng C"])
    p = tmp_path / "fixture.xlsx"
    w.save(p)
    w.close()
    records = parse_file(p, "xlsx")
    assert len(records) == 4 and records[-1]["loc"] == "Nhóm hai!1"
    assert records[1]["cells"][0] == "01012100"
    assert records[2]["cells"][0] == ""
    assert records[2]["context"] == ["01012100", "Hàng B"]


def test_empty_and_unsupported(tmp_path):
    p = tmp_path / "records.csv"
    p.write_text(",,\r\n", encoding="utf8")
    assert not parse_file(p, "csv")
    with pytest.raises(ValueError, match="Unsupported format"):
        parse_file(p, "unsupported")
