import shutil
from email.message import EmailMessage
from io import BytesIO

import openpyxl
import pymupdf
import pytest
from zeikan.extraction import extract


def test_workbook_uses_each_sheet_content_and_preserves_coordinates():
    book = openpyxl.Workbook()
    invoice = book.active
    invoice.title = "March (1)"
    invoice.append(["Example Export Co.\n100 Sample Street"])
    invoice.append(["COMMERCIAL INVOICE"])
    invoice.append(["Invoice No.: TEST-123", None, "Date:", "Mar. 5, 2025"])
    invoice.append(["For account & risk of M/S.: Example Import LLC"])
    invoice.append(
        ["Item No.", "Description", "HS Code", "Quantity", "Unit", "Unit Price", "Amount"]
    )
    invoice.append(
        ["0007", "Machine bracket", "7326.90.99", "1,200", "PCS", "USD 2.50", "USD 3,000.00"]
    )
    invoice.append([None, "Component for bracket", None, 35, "PCS"])
    invoice.append(["TOTAL GOODS VALUE:", None, None, 1200, "PCS", None, "USD 3,000.00"])
    packing = book.create_sheet("March (2)")
    packing.append(["PACKING / WEIGHT LIST"])
    packing.append(["Invoice No.: TEST-123"])
    packing.append(["Item No.", "Description", "Quantity (CTNS)", "Quantity (PCS)", "N.W.", "G.W."])
    packing.append([7, "Machine bracket", 4, 1200, "13.25 kg", "17.50 kg"])
    packing.append(["TOTAL:", None, 4, 1200, "13.25 kg", "17.50 kg"])
    other = book.create_sheet("Support")
    other.append(["Serial", "Allocation", "Owner"])
    other.append([1, 2, "Fictional contact"])
    stream = BytesIO()
    book.save(stream)

    result = extract("records.xlsx", stream.getvalue())
    first, second, third = result["documents"]
    assert [doc["kind"] for doc in (first, second, third)] == ["INVOICE", "PACKING_LIST", "UNKNOWN"]
    assert first["fields"]["invoice_number"]["value"] == "TEST-123"
    assert first["fields"]["invoice_date"]["value"] == "2025-03-05"
    assert first["fields"]["exporter"]["value"] == "Example Export Co."
    assert first["fields"]["importer"]["value"] == "Example Import LLC"
    assert first["fields"]["total_amount"]["value"] == "3000"
    assert len(first["lines"]) == 1
    assert "Component for bracket" in first["text"]
    line = first["lines"][0]
    assert line["item_number"]["value"] == "0007"
    assert line["hs_code"]["value"] == "73269099"
    assert line["quantity"] == {
        "raw": "1,200",
        "value": "1200",
        "locator": "sheet:March (1)!D6",
        "confidence": None,
    }
    assert second["fields"]["total_packages"]["value"] == "4"
    assert second["fields"]["gross_weight"]["value"] == "17.5"
    assert second["lines"][0]["quantity"]["value"] == "1200"


def test_email_returns_document_attachments_and_ignores_inline_image():
    email = EmailMessage()
    email["Subject"] = "Shipping Instructions"
    email.set_content("Container No.: TEST1234567")
    email.add_attachment(
        b"fictional",
        maintype="image",
        subtype="png",
        filename="logo.png",
        disposition="inline",
        cid="<logo>",
    )
    email.add_attachment(
        b"payload", maintype="application", subtype="pdf", filename="../sample.pdf"
    )

    result = extract("letter.eml", email.as_bytes())

    assert result["attachments"] == [{"name": "sample.pdf", "data": b"payload"}]
    assert result["documents"][0]["kind"] == "SI"
    assert result["documents"][0]["fields"]["container_number"]["value"] == "TEST1234567"


def _invoice_pdf():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((200, 60), "COMMERCIAL INVOICE")
    page.insert_text((40, 80), "Invoice No.: DEMO-6")
    page.insert_text((280, 80), "Date: 2025-03-12")
    page.insert_text((40, 102), "Exporter: Example Export Co.")
    page.insert_text((40, 124), "Buyer: Example Import LLC")
    for x, heading, value in (
        (40, "Item No.", "1"),
        (110, "Description", "Machine bracket"),
        (258, "Quantity", "30 PCS"),
        (356, "Unit Price", "USD 2.50"),
        (470, "Amount", "USD 75.00"),
    ):
        page.insert_text((x, 160), heading)
        page.insert_text((x, 186), value)
    page.insert_text((40, 210), "TOTAL:")
    page.insert_text((470, 210), "USD 75.00")
    return doc


def test_pdf_text_table_has_page_lineage():
    pdf = _invoice_pdf()
    payload = pdf.tobytes()
    pdf.close()

    result = extract("data.pdf", payload)
    document = result["documents"][0]
    assert document["method"] == "pdf_text"
    assert document["kind"] == "INVOICE"
    assert document["fields"]["invoice_number"]["value"] == "DEMO-6"
    assert document["fields"]["total_amount"]["value"] == "75"
    assert document["lines"][0]["description"]["value"] == "Machine bracket"
    assert document["lines"][0]["quantity"]["value"] == "30"
    assert document["lines"][0]["amount"]["locator"].startswith("page:1:row:")


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is unavailable")
def test_image_uses_real_ocr_and_reports_word_confidence():
    pdf = _invoice_pdf()
    payload = pdf[0].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
    pdf.close()

    result = extract("image.png", payload)
    document = result["documents"][0]
    evidence = document["fields"]["invoice_number"]
    assert document["method"] == "ocr"
    assert document["kind"] == "INVOICE"
    assert evidence["value"] == "DEMO-6"
    assert 0 < evidence["confidence"] <= 1


def test_bad_file_has_localized_error_without_evidence():
    with pytest.raises(ValueError, match="Không đọc được nội dung tệp đã tải lên"):
        extract("corrupt.pdf", b"secret filename details")


def test_document_names_cannot_classify_unrelated_source_content():
    document = extract("invoice.txt", b"An unrelated message about a meeting.")["documents"][0]
    assert document["kind"] == "UNKNOWN"
    assert document["classification"]["reason"]
    assert document["classification"]["supporting_fields"] == []

    book = openpyxl.Workbook()
    book.active.title = "PACKING LIST"
    book.active.append(["Attendee", "Attendance"])
    book.active.append(["Example Guest", "Yes"])
    stream = BytesIO()
    book.save(stream)
    assert extract("packing-list.xlsx", stream.getvalue())["documents"][0]["kind"] == "UNKNOWN"

    email = EmailMessage()
    email["Subject"] = "Meeting Notes"
    email.set_content("An unrelated note about a meeting.")
    assert extract("SI.msg.eml", email.as_bytes())["documents"][0]["kind"] == "EMAIL"


def test_invoice_classification_has_content_evidence_and_languages():
    body = "HÓA ĐƠN THƯƠNG MẠI\nInvoice No.: TEST-2\nDescription\tQuantity\tAmount\nỐc vít\t2\t10"
    document = extract("scan.txt", body.encode())["documents"][0]
    assert document["kind"] == "INVOICE"
    assert "document_title" in document["classification"]["supporting_fields"]
    assert {"vi", "en"} <= set(document["languages"])


@pytest.mark.parametrize("has_title", [True, False])
def test_pdf_splits_different_invoice_identifiers_and_groups_continuations(has_title):
    document = pymupdf.open()
    for index, number in enumerate(("ONE", "ONE", None, "TWO"), 1):
        page = document.new_page()
        if has_title and number:
            page.insert_text((200, 60), "COMMERCIAL INVOICE")
        if number:
            page.insert_text((40, 80), f"Invoice No.: {number}")
            page.insert_text((40, 102), "Exporter: Fictional Export Company")
            page.insert_text((40, 124), "Buyer: Fictional Import Company")
        page.insert_text(
            (40, 140), "This document contains fictional merchandise and sample test material only."
        )
        page.insert_text(
            (40, 152), "This paragraph provides enough native text to exercise the PDF text layer."
        )
        columns = (
            (40, "Description", f"Test merchandise {index}"),
            (255, "Quantity", "3"),
            (355, "Unit Price", "10"),
            (470, "Amount", "30"),
        )
        for x, label, value in columns:
            if number:
                page.insert_text((x, 165), label)
            page.insert_text((x, 192), value)
    result = extract("document.pdf", document.tobytes())
    document.close()

    assert [doc["fields"]["invoice_number"]["value"] for doc in result["documents"]] == [
        "ONE",
        "TWO",
    ]
    assert [doc["locator"] for doc in result["documents"]] == ["page:1–page:3", "page:4"]
    assert [len(doc["lines"]) for doc in result["documents"]] == [3, 1]


def _workbook_bytes(rows):
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def test_country_of_origin_table_keeps_unpriced_items_at_line_scope():
    payload = _workbook_bytes(
        [
            ["Commercial Invoice"],
            ["Description", "Quantity", "HS Code", "Country of Origin"],
            ["AAA", 2, 61091010, "VN"],
            ["BBB", 1, None, "US"],
        ]
    )
    doc = extract("evidence.xlsx", payload)["documents"][0]
    assert "country_of_origin" not in doc["fields"]
    assert [line["country_of_origin"]["value"] for line in doc["lines"]] == ["VN", "US"]


@pytest.mark.parametrize("header_origin", [None, "VN"])
def test_invoice_item_descriptions_do_not_set_header_origin(header_origin):
    rows = [["Commercial Invoice"]]
    if header_origin:
        rows.append([f"Country of Origin: {header_origin}"])
    rows.extend(
        [
            ["Description", "Quantity", "Unit Price", "Amount"],
            ["Made in Japan ceramic mug", 3, 10, 30],
            ["Made in China fork", 2, 4, 8],
        ]
    )
    doc = extract("evidence.xlsx", _workbook_bytes(rows))["documents"][0]
    assert doc["fields"].get("country_of_origin", {}).get("value") == header_origin
    assert [line["description"]["value"] for line in doc["lines"]] == [
        "Made in Japan ceramic mug",
        "Made in China fork",
    ]


def test_subtotals_do_not_end_invoice_and_final_total_wins():
    payload = _workbook_bytes(
        [
            ["Commercial Invoice"],
            ["Description", "Quantity", "Unit Price", "Amount"],
            ["Item sample", 2, 10, 20],
            ["Subtotal", None, None, 20],
            ["Other sample", 1, 15, 15],
            ["Grand Total", None, None, 35],
        ]
    )

    doc = extract("evidence.xlsx", payload)["documents"][0]
    assert [item["description"]["value"] for item in doc["lines"]] == [
        "Item sample",
        "Other sample",
    ]
    assert doc["fields"]["total_amount"]["value"] == "35"


def test_capacity_warning_keeps_total_below_truncated_line_items():
    payload = _workbook_bytes(
        [
            ["Commercial Invoice"],
            ["Description", "Quantity", "Unit Price", "Amount"],
            *[[f"Sample item {i}", 1, 10, 10] for i in range(1, 302)],
            ["Grand Total", None, None, 3010],
        ]
    )

    result = extract("evidence.xlsx", payload)
    doc = result["documents"][0]
    assert len(doc["lines"]) == 300
    assert doc["fields"]["total_amount"]["value"] == "3010"
    assert "Một phần nội dung vượt giới hạn trích xuất." in result["warnings"]


def test_structured_bom_maps_product_material_norm_and_weight_with_lineage():
    payload = _workbook_bytes(
        [
            ["Mã SP HQ", "Mã NVL", "DM", "TLHH"],
            ["PRODUCT-1", "MATERIAL-2", "1.250", "0.84 kg"],
        ]
    )
    doc = extract("technical.xlsx", payload)["documents"][0]
    assert doc["kind"] == "BOM"
    line = doc["lines"][0]
    assert line["product_code"]["value"] == "PRODUCT-1"
    assert line["material_code"]["locator"] == "sheet:Sheet!B2"
    assert line["consumption_norm"]["value"] == "1.25"
    assert line["material_weight"]["value"] == "0.84"


def test_bom_form_maps_shared_product_code_and_multilingual_materials():
    payload = _workbook_bytes(
        [
            ["BẢNG ĐĂNG KÝ ĐỊNH MỨC TỪNG MÃ HÀNG"],
            ["Mã hàng", "PRODUCT-1"],
            ["STT", "原料名稱", "原料編號", "單位", "Định mức sử dụng", "Tỷ lệ hao hụt"],
            [1, "布料", "MAT-1", "kg", "0.5", "4%"],
        ]
    )
    doc = extract("support.xlsx", payload)["documents"][0]
    assert doc["kind"] == "BOM"
    assert doc["fields"]["product_code"]["locator"] == "sheet:Sheet!B2"
    line = doc["lines"][0]
    assert line["product_code"] == doc["fields"]["product_code"]
    assert line["material_code"]["value"] == "MAT-1"
    assert line["material_unit"]["value"] == "kg"
    assert line["loss_rate"]["raw"] == "4%"


def test_repeated_bom_tables_keep_their_section_product_and_lineage():
    payload = _workbook_bytes(
        [
            ["Mã hàng", "P1"],
            ["Mã NVL", "DM"],
            ["A", 1],
            ["Mã hàng", "P2"],
            ["Mã NVL", "DM"],
            ["B", 2],
        ]
    )
    doc = extract("technical.xlsx", payload)["documents"][0]
    assert doc["kind"] == "BOM"
    assert "product_code" not in doc["fields"]
    assert [
        (
            item["material_code"]["value"],
            item["product_code"]["value"],
            item["product_code"]["locator"],
        )
        for item in doc["lines"]
    ] == [("A", "P1", "sheet:Sheet!B1"), ("B", "P2", "sheet:Sheet!B4")]


@pytest.mark.parametrize("empty_label", ["", "Booking Number:\n", "Booking Number:\t"])
@pytest.mark.parametrize("booking_field", ["", "Booking Number: BOOK-2"])
def test_booking_title_and_empty_label_do_not_capture_following_field(empty_label, booking_field):
    body = f"BOOKING CONFIRMATION\n{empty_label}Vessel: Test\n{booking_field}"
    doc = extract("transport.txt", body.encode())["documents"][0]
    assert doc["kind"] == "BOOKING"
    assert doc["fields"]["vessel"]["value"] == "Test"
    if booking_field:
        assert doc["fields"]["booking_number"]["value"] == "BOOK-2"
    else:
        assert "booking_number" not in doc["fields"]


def test_arrival_and_booking_map_bilingual_transport_fields():
    arrival = extract(
        "transport.txt",
        (
            "ARRIVAL NOTICE\n/ Consignee: Example Receiver\nHouse B/L: HBL-222\n"
            "Tên tàu / VSL: Example Vessel\nChuyến / Voy: 73A\n"
            "Ngày tàu vào / ETA: Mar. 5, 2025\nCảng đến / Discharge Port: Example Port"
        ).encode(),
    )["documents"][0]
    values = {key: item["value"] for key, item in arrival["fields"].items()}
    assert values["consignee"] == "Example Receiver"
    assert values["bl_number"] == "HBL-222"
    assert values["vessel"] == "Example Vessel"
    assert values["voyage"] == "73A"
    assert values["eta"] == "2025-03-05"
    assert values["port_of_discharge"] == "Example Port"
    booking = extract(
        "transport.txt",
        (
            b"BOOKING CONFIRMATION\nBooking Confirmation: BOOK-7\n"
            b"Vessel/Voyage: Example Vessel / 29K\nSailing Date:\t2025-03-08"
        ),
    )["documents"][0]
    assert booking["fields"]["booking_number"]["value"] == "BOOK-7"
    assert booking["fields"]["vessel"]["value"] == "Example Vessel"
    assert booking["fields"]["voyage"]["value"] == "29K"
    assert booking["fields"]["etd"]["value"] == "2025-03-08"


@pytest.mark.parametrize("vgm", [True, False])
def test_vgm_is_distinct_from_cargo_gross_weight(vgm):
    body = "VERIFIED GROSS MASS\nContainer No.: TEST1234567\nCargo Gross Weight: 1400 kg"
    if vgm:
        body += "\nVerified Gross Mass: 3000 kg"
    fields = extract("shipment.txt", body.encode())["documents"][0]["fields"]
    assert fields["gross_weight"]["value"] == "1400"
    if vgm:
        assert fields["verified_gross_mass"]["value"] == "3000"
    else:
        assert "verified_gross_mass" not in fields


@pytest.mark.parametrize("second_currency", ["USD", "EUR"])
def test_currency_uses_explicit_priced_fields_and_requires_unambiguity(second_currency):
    payload = _workbook_bytes(
        [
            ["Commercial Invoice"],
            ["Description", "Quantity", "Unit Price", "Amount"],
            ["Fictional bracket", 3, "USD 20.50", "USD 61.50"],
            ["Fictional hinge", 1, f"{second_currency} 1", f"{second_currency} 1"],
            ["Total", None, None, "USD 62.50"],
        ]
    )
    fields = extract("invoice.xlsx", payload)["documents"][0]["fields"]
    if second_currency == "USD":
        assert fields["currency"] == {
            "raw": "USD",
            "value": "USD",
            "locator": "sheet:Sheet!D5",
            "confidence": None,
        }
    else:
        assert "currency" not in fields
