"""Classify each source and map labeled values and positional tables."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from ._sources import MAX_CELL_TEXT, MAX_TEXT, Cell, Source, note_limit

MAX_LINES = 300
TITLES = {
    "INVOICE": r"(?:commercial |pro forma |tax |export )?invoice|hoa don(?: thuong mai)?",
    "PACKING_LIST": r"(?:container )?packing(?:[ /&-]+(?:and )?weight)? list|phieu dong goi|bang ke dong goi",
    "BILL_OF_LADING": r"(?:house |master |ocean |express |draft )?bill of lading|van don(?: duong bien)?|sea waybill",
    "BOOKING": r"(?:shipping )?booking(?: confirmation| acknowledgement| note| advice)?|xac nhan dat cho",
    "ARRIVAL_NOTICE": r"(?:cargo )?arrival notice|notice of arrival|thong bao hang den",
    "EDO": r"(?:electronic |e[- ]?)?delivery order|e[ -]?d[ /]?o|lenh giao hang(?: dien tu)?",
    "SI": r"shipping instructions?|s[ /]?i|huong dan lap van don",
    "VGM": r"(?:verified gross mass|vgm)(?: declaration(?: form)?| form| certificate)?|phieu xac nhan khoi luong toan bo",
    "ISF": r"(?:importer security filing|isf)(?: form)?",
    "CONTAINER_DETAIL": r"container (?:detail(?:s)?|packing detail|loading (?:details?|list))",
    "WEIGHT_TICKET": r"(?:weigh(?:ing|t)? (?:ticket|slip)|phieu (?:can|tai trong))",
    "CUSTOMS_DECLARATION": r"(?:to khai hai quan|danh sach hang hoa|danh sach container|ma vach hai quan)",
    "WAREHOUSE_RELEASE": r"phieu xuat kho|warehouse release(?: order)?",
    "PURCHASE_ORDER": r"(?:open |d365 )?purchase orders?",
    "ITEM_MASTER": r"(?:ecus )?(?:item master|master list)",
    "BOM": r"(?:bom|bill of materials|bang dang ky dinh muc(?: tung ma hang)?|bang dinh muc nguyen vat lieu|定额表|定額表)",
}
TITLE_PATTERNS = {kind: re.compile(rf"^(?:{pattern})[.:]*$") for kind, pattern in TITLES.items()}
NAME_PATTERNS = {kind: re.compile(rf"\b(?:{pattern})\b") for kind, pattern in TITLES.items()}


def fold(text: str) -> str:
    text = text.casefold().replace("đ", "d")
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


def clean(text: str) -> str:
    return " ".join(fold(text).split())


@dataclass(frozen=True)
class Classification:
    kind: str
    reason: str
    supporting_fields: tuple[str, ...] = ()
    titled: bool = False


def classify(source: Source) -> Classification:
    head = [clean(cell.text) for row in source.rows[:28] for cell in row]
    content = " | ".join(value for value in head if value)[:16000]
    if source.method == "email":
        subject = clean(source.hint)
        if re.search(r"\bshipping instructions?\b", content) or re.match(
            r"^(?:(?:fw|fwd|re):\s*)*si(?:\s|$)", subject
        ):
            return Classification(
                "SI",
                "Chỉ dẫn giao hàng xuất hiện trong tiêu đề hoặc nội dung thư.",
                ("email_subject", "email_body"),
            )
        return Classification("EMAIL", "Nội dung được đọc từ bản ghi thư điện tử.", ("email_body",))
    for row_index, row in enumerate(source.rows[:28]):
        for cell in row:
            for kind, pattern in TITLE_PATTERNS.items():
                if pattern.fullmatch(clean(cell.text)):
                    return Classification(
                        kind,
                        "Tiêu đề trong nội dung khớp loại chứng từ.",
                        ("document_title",),
                        row_index < 8,
                    )

    content_rules = (
        ("VGM", r"\b(?:verified gross mass|vgm declaration)\b", ("gross_weight",)),
        ("ARRIVAL_NOTICE", TITLES["ARRIVAL_NOTICE"], ("arrival_notice",)),
        ("EDO", r"\b(?:delivery order|lenh giao hang)\b", ("delivery_order",)),
        ("SI", r"\bshipping instructions?\b", ("shipping_instruction",)),
        ("BILL_OF_LADING", r"\b(?:bill of lading|sea waybill)\b", ("bill_of_lading",)),
        (
            "CUSTOMS_DECLARATION",
            r"\b(?:to khai hai quan|khu vuc giam sat hai quan|du dieu kien qua khu vuc)\b",
            ("customs_declaration",),
        ),
        ("ISF", r"\bimporter security filing\b", ("importer_security_filing",)),
    )
    for kind, pattern, supporting_fields in content_rules:
        if re.search(pattern, content):
            return Classification(
                kind, "Nội dung chứa thuật ngữ nghiệp vụ đặc trưng.", supporting_fields
            )

    combinations = (
        (
            "BILL_OF_LADING",
            (r"\bshipper\b", r"\bconsignee\b", r"\b(?:to order|notify party|port of discharge)\b"),
            ("exporter", "importer", "consignment_instructions"),
        ),
        (
            "ITEM_MASTER",
            (r"\b(?:ax uom|ma hq)\b", r"\b(?:part number|hs code|production code)\b"),
            ("customs_reference", "product_code"),
        ),
        (
            "PURCHASE_ORDER",
            (
                r"\b(?:purchase order|po number|purchase order number)\b",
                r"\b(?:line number|mfg part number|purchase order line)\b",
            ),
            ("purchase_order_number", "purchase_order_line"),
        ),
        (
            "BOOKING",
            (
                r"\b(?:booking confirmation|booking number|booking no|booking ref)\b",
                r"\b(?:vessel|voyage|port of loading)\b",
            ),
            ("booking_reference", "vessel_or_loading_port"),
        ),
    )
    for kind, patterns, supporting_fields in combinations:
        if all(re.search(pattern, content) for pattern in patterns):
            return Classification(
                kind, "Các trường nghiệp vụ trong nội dung khớp loại chứng từ.", supporting_fields
            )

    for row in source.rows[:45]:
        headings = _bom_columns(row)
        if "material_code" in headings and headings.keys() & {
            "consumption_norm",
            "material_weight",
        }:
            return Classification(
                "BOM",
                "Bảng ghi mã nguyên liệu và định mức hoặc trọng lượng nguyên liệu.",
                tuple(sorted(headings)),
            )

    invoice_columns = {"description", "quantity", "unit_price", "amount"}
    packing_weights = {"net_weight", "gross_weight", "total_packages"}
    for index, row in enumerate(source.rows[:45]):
        headings = {name: cell for cell in row if (name := column(cell.text))}
        if invoice_columns <= headings.keys():
            following = source.rows[index + 1 : index + 14]
            has_amounts = source.method != "spreadsheet" or any(
                any(c.x == headings["description"].x and c.text for c in record)
                and any(c.x == headings["amount"].x and numeric(c.text) is not None for c in record)
                for record in following
            )
            if has_amounts:
                return Classification(
                    "INVOICE",
                    "Bảng có các cột mô tả, số lượng, đơn giá và thành tiền.",
                    tuple(sorted(invoice_columns)),
                )
        if {"description", "quantity"} <= headings.keys() and headings.keys() & packing_weights:
            evidence = {"description", "quantity"} | (headings.keys() & packing_weights)
            return Classification(
                "PACKING_LIST",
                "Bảng hàng có cột số lượng cùng số kiện hoặc trọng lượng.",
                tuple(sorted(evidence)),
            )
    return Classification("UNKNOWN", "Nội dung chưa đủ căn cứ để xác định loại chứng từ.")


def languages(rows: list[list[Cell]]) -> list[str]:
    parts = []
    size = 0
    for row in rows:
        for cell in row:
            if size >= MAX_TEXT:
                break
            part = cell.text[: MAX_TEXT - size]
            parts.append(part)
            size += len(part) + 1
        if size >= MAX_TEXT:
            break
    text = " ".join(parts).casefold()
    normalized = clean(text)
    result = []
    if re.search(r"[ăâđêôơưàáảãạấầẩẫậắằẳẵặèéẻẽẹếềểễệìíỉĩịòóỏõọốồổỗộớờởỡợùúủũụứừửữựỳýỷỹỵ]", text):
        if re.search(
            r"\b(?:ngay|hang|luong|chung tu|cong ty|so|hoa don|khau|dia chi|cang|ma so|thong bao|khach)\b",
            normalized,
        ):
            result.append("vi")
    if len(re.findall(r"[\u3040-\u30ff]", text)) >= 3:
        result.append("ja")
    elif len(re.findall(r"[\u3400-\u9fff]", text)) >= 3:
        result.append("zh")
    if re.search(
        r"\b(?:invoice|packing|description|quantity|arrival notice|bill of lading|booking|shipper|consignee|shipping instructions?|date|gross weight|net weight|amount|sender|subject|from|shipment|the|this|that|is|please|for|and)\b",
        normalized,
    ):
        result.append("en")
    return result


LABELS = {
    "invoice_number": r"(?:commercial\s+)?(?:invoice|inv\.?)\s*(?:no\.?|number|#)|so\s*hoa\s*don",
    "invoice_date": r"(?:invoice\s+)?date|ngay\s*hoa\s*don|ngay\s*lap",
    "exporter": r"(?:exporter|shipper|seller|supplier)(?:\s*(?:/|\()\s*(?:exporter|shipper|seller|name)\)?)?(?:\s+name)?|nguoi\s*(?:xuat\s*khau|ban|gui\s*hang)",
    "importer": r"(?:importer|consignee|buyer|sold\s+to|bill\s+to|ship\s+to)(?:\s+name)?|nguoi\s*(?:nhap\s*khau|mua|nhan\s*hang)",
    "country_of_origin": r"country\s+of\s+origin|origin\s+country|c\s*/\s*o|made\s+in|xuat\s*xu",
    "currency": r"currency(?:\s+code)?|loai\s*tien(?:\s*te)?",
    "total_amount": r"(?:grand\s+total|invoice\s+total|amount\s+due|total\s+(?:amount|value|price)|tong\s*(?:tri\s*gia|tien|cong))",
    "total_packages": r"(?:total\s+)?(?:no\.?|number)\s+of\s+(?:packages|cartons|pallets)|total\s+(?:packages|cartons|pallets|ctns)|tong\s*(?:so\s*)?kien",
    "gross_weight": r"(?:total\s+)?(?:tai\s*trong|(?:cargo\s+)?gross\s+(?:w(?:ei)?ght|wt\.?|mass)|g\s*\.?\s*w\.?|trong\s*luong\s*(?:ca\s*bi|tong))",
    "net_weight": r"(?:total\s+)?(?:net\s+(?:w(?:ei)?ght|wt\.?)|n\s*\.?\s*w\.?|trong\s*luong\s*tinh)",
    "bl_number": r"(?:house\s+|master\s+)?(?:b\s*/?\s*l|hbl|mbl|bill\s+of\s+lading)\s*(?:no\.?|number|#)|so\s*(?:van\s*don|bill)",
    "container_number": r"(?:container|cntr)\s*(?:no\.?|number|#)(?:\s*/\s*(?:seal|no\.?))?|so\s*container",
    "vessel": r"(?:ocean\s+)?vessel(?:\s+name)?(?:\s*/\s*voy(?:age)?\.?)?|ten\s*tau",
    "voyage": r"voy(?:age)?\.?(?:\s*(?:no\.?|number|#))?|(?:so\s*)?chuyen(?:\s*tau)?",
    "eta": r"eta|estimated\s+(?:time|date)\s+of\s+arrival|ngay\s*den\s*du\s*kien",
    "etd": r"etd|estimated\s+(?:time|date)\s+of\s+departure|ngay\s*di\s*du\s*kien",
    "port_of_loading": r"port\s+of\s+loading|pol|cang\s*xep(?:\s*hang)?",
    "port_of_discharge": r"port\s+of\s+(?:discharge|unloading)|pod|cang\s*do(?:\s*hang)?",
    "booking_number": r"(?:booking\s*(?:confirmation|ref(?:erence)?|no\.?|number|#)|so\s*(?:booking|dat cho)|訂艙號|订舱号)",
    "verified_gross_mass": r"(?:verified\s+gross\s+mass|vgm|khoi\s*luong\s*(?:toan\s*bo\s*)?(?:da\s*)?xac\s*nhan|核实总重|核實總重)(?:\s*\(\s*kgs?\s*\))?",
    "delivery_order_number": r"(?:delivery\s+order|d/o|do)\s*(?:no\.?|number|#)|so\s*lenh\s*giao\s*hang",
    "seal_number": r"(?:carrier\s+)?seal\s*(?:no\.?|number|#)|so\s*(?:seal|niem phong)|封条号|封條號",
}
LABEL_PATTERNS = {
    name: re.compile(rf"^\s*(?:{pattern})(?=\W|$)", re.I) for name, pattern in LABELS.items()
}
CURRENCIES = re.compile(
    r"\b(?:USD|VND|EUR|JPY|CNY|RMB|HKD|KRW|GBP|AUD|CAD|CHF|SGD|THB|TWD|MYR|IDR|INR|NZD|PHP|AED|MXN|SEK|NOK|DKK)\b",
    re.I,
)
MEASURE = re.compile(
    r"\b(?:pcs?|pieces?|each|ea|sets?|pairs?|units?|pkgs?|cartons?|ctns?|pallets?|boxes?|bags?|kgs?|kilograms?|grams?|lbs?|tonnes?|cbm|thung|kien|cai|bo|chiec|tan|m[²³23])\b",
    re.I,
)
NUMBER_FIELDS = {
    "total_amount",
    "total_packages",
    "gross_weight",
    "net_weight",
    "quantity",
    "unit_price",
    "amount",
    "verified_gross_mass",
    "consumption_norm",
    "material_weight",
    "process_loss",
    "loss_rate",
}
DATE_FIELDS = {"invoice_date", "eta", "etd"}
TOTAL = re.compile(r"^(?:(?:grand|invoice)\s+)?(?:total|tong(?:\s+cong)?)(?:\b|:)", re.I)
SUBTOTAL = re.compile(r"^(?:sub[ -]?total|tam\s+tinh|cong\s+tung\s+phan)(?:\b|:)", re.I)
COMPONENT_SECTION = re.compile(
    r"\b(?:details? as below|component breakdown|contents of (?:the )?(?:set|bundle)|component list)\b",
    re.I,
)
COMPONENT_ROW = re.compile(r"^(?:components?|parts?) (?:for|of)\b", re.I)
CONTAINER = re.compile(r"\b[A-Z]{4}[ -]?\d{6}[ -]?\d\b", re.I)
TRANSPORT_KINDS = {
    "BOOKING",
    "BILL_OF_LADING",
    "ARRIVAL_NOTICE",
    "EDO",
    "VGM",
    "SI",
    "ISF",
    "CONTAINER_DETAIL",
}
TRANSPORT_ALIASES = {
    "shipper": r"(?:\d+\.\s*)?(?:ten\s+)?(?:nguoi\s+gui\s+hang|shipper|发货人|發貨人)(?:\s*[/（(]\s*(?:shipper|exporter)[）)]?)?(?:\s+name)?",
    "consignee": r"(?:/\s*)?(?:nguoi\s+nhan\s+hang|consignee|收货人|收貨人)(?:\s*[/（(]\s*consignee[）)]?)?(?:\s+name)?",
    "notify_party": r"notify\s+(?:party|name)|(?:nguoi|ben)\s+duoc\s+thong\s+bao|通知方",
    "bl_number": r"(?:(?:ss\s+ocean|ocean|house|master)\s+)?(?:b\s*/\s*l|hbl|mbl)(?:\s*(?:no\.?|number|#))?|提单号|提單號",
    "vessel": r"(?:ten\s+)?tau(?:\s*/\s*(?:vsl|vessel))?|vsl|船名",
    "voyage": r"chuyen(?:\s*/\s*voy(?:age)?\.?)?|航次",
    "port_of_loading": r"cang\s+di(?:\s*/\s*port\s+of\s+loading)?|装货港|裝貨港",
    "port_of_discharge": r"cang\s+den(?:\s*/\s*discharge\s+port)?|discharge\s+port|卸货港|卸貨港",
    "eta": r"ngay\s+tau\s+vao(?:\s*/\s*eta)?|(?:cap\s*/\s*)?date\s+of\s+arrival|预计到港|預計到港",
    "etd": r"sailing\s+date|ngay\s+tau\s+di(?:\s*/\s*etd)?|预计离港|預計離港",
    "delivery_order_number": r"so\s*/\s*(?:do|d/o)\s*no\.?",
}
TRANSPORT_PATTERNS = {
    key: re.compile(rf"^\s*(?:{pattern})(?=\W|$)") for key, pattern in TRANSPORT_ALIASES.items()
}


def _standalone_title(text: str) -> bool:
    return any(pattern.fullmatch(clean(text)) for pattern in TITLE_PATTERNS.values())


def _looks_like_field_label(text: str) -> bool:
    normalized = fold(text).strip()
    if _standalone_title(normalized):
        return True
    for pattern in (*LABEL_PATTERNS.values(), *TRANSPORT_PATTERNS.values()):
        match = pattern.match(normalized)
        if match and (
            not normalized[match.end() :].strip()
            or re.match(r"\s*[:：=]", normalized[match.end() :])
        ):
            return True
    return False


def numeric(text: str) -> str | None:
    value = CURRENCIES.sub("", text)
    value = MEASURE.sub("", value)
    value = re.sub(r"[$€£¥₫\s'’]", "", value).replace("\u2212", "-")
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    if not re.fullmatch(r"[+-]?\d[\d.,]*", value) or len(value) > 36:
        return None
    if "," in value and "." in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "," in value:
        value = (
            value.replace(",", "")
            if re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+", value)
            else value.replace(",", ".")
        )
    elif value.count(".") > 1 and re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+", value):
        value = value.replace(".", "")
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    rendered = format(number, "f")
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def date_value(text: str) -> str | None:
    folded = fold(text)
    localized = re.search(r"ngay\s*(\d{1,2})\s*thang\s*(\d{1,2})\s*nam\s*(\d{4})", folded)
    if localized:
        text = "/".join(localized.groups())
    samples = re.findall(
        r"\b(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}[-\s]+[A-Za-z]{3,9}\.?[-\s]+\d{2,4})\b",
        text,
    )
    for sample in samples:
        sample = re.sub(r"(?<=[A-Za-z])\.", "", sample).replace(",", "")
        sample = re.sub(r"(?<=[A-Za-z])-(?=\d)|(?<=\d)-(?=[A-Za-z])", " ", sample)
        if re.match(r"^\d{4}[-/.]", sample):
            sample = re.sub(r"[-/.]", "/", sample)
        elif re.match(r"^\d{1,2}[-/.]\d", sample):
            sample = re.sub(r"[-/.]", "/", sample)
        for fmt in (
            "%Y/%m/%d",
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%d/%m/%y",
            "%m/%d/%y",
            "%b %d %Y",
            "%B %d %Y",
            "%d %b %Y",
            "%d %B %Y",
            "%d %b %y",
        ):
            try:
                return datetime.strptime(sample, fmt).date().isoformat()
            except ValueError:
                continue
    return None


def field(name: str, cell: Cell, raw: str | None = None) -> dict | None:
    raw = (raw if raw is not None else cell.text).strip()[:MAX_CELL_TEXT]
    value = " ".join(raw.split())
    if not value or value in {"-", "—", "N/A", "n/a"}:
        return None
    if name in NUMBER_FIELDS:
        value = numeric(value)
    elif name in DATE_FIELDS:
        value = date_value(value)
    elif name == "container_number":
        match = CONTAINER.search(value)
        value = re.sub(r"[ -]", "", match[0]).upper() if match else None
    elif name == "currency":
        match = CURRENCIES.search(value)
        value = match[0].upper() if match else None
    elif name == "item_number" and re.fullmatch(r"\d+\.0+", value):
        value = value.split(".", 1)[0]
    elif name == "hs_code":
        value = re.sub(r"[ .-]", "", value)
        if not re.fullmatch(r"\d{6,12}", value):
            value = None
    elif name == "unit":
        if not re.fullmatch(r"[\w./²³]+", value, re.UNICODE) or len(value) > 18:
            value = None
        else:
            value = value.upper().rstrip(".")
    if value is None:
        return None
    return {"raw": raw, "value": value, "locator": cell.locator, "confidence": cell.confidence}


def column(text: str) -> str | None:
    value = re.sub(r"[.:#]+", "", clean(text))
    if value.startswith("(") and value.endswith(")"):
        value = value[1:-1].strip()
    bilingual = {
        "品名": "description",
        "品號": "item_number",
        "品号": "item_number",
        "總淨重": "net_weight",
        "总净重": "net_weight",
        "總毛重": "gross_weight",
        "总毛重": "gross_weight",
        "箱數": "total_packages",
        "箱数": "total_packages",
    }
    if value in bilingual:
        return bilingual[value]
    if re.fullmatch(r"(?:出貨|出货)?(?:數量|数量)(?:\s*(?:pcs|\([^)]*\)))?", value):
        return "quantity"
    if re.fullmatch(r"(?:ctns?|cartons?)/type", value):
        return "total_packages"
    if re.fullmatch(
        r"(?:no|item(?:\s*(?:no|number|code|id))?|part\s*(?:no|number|code)|sku|stt|ma\s*hang|so\s*tt)",
        value,
    ):
        return "item_number"
    if re.search(
        r"\b(?:description|ten\s*(?:hang|hang\s*hoa)|mo\s*ta|commodity|product name|goods\s*name)\b",
        value,
    ):
        return "description"
    if re.fullmatch(r"(?:h\s*s\s*(?:code|no)?|ma\s*hs|tariff\s*(?:code|no))", value):
        return "hs_code"
    if re.fullmatch(r"(?:country\s*(?:of\s*)?origin|origin|c/o|xuat\s*xu)", value):
        return "country_of_origin"
    if re.fullmatch(r"(?:unit\s*price|price(?: per unit)?|don\s*gia)(?:\s*\([^)]*\))?", value):
        return "unit_price"
    if re.fullmatch(
        r"(?:net\s*amount|amount|ext(?:ended)?\s*price|line\s*total|thanh\s*tien|tri\s*gia)(?:\s*\([^)]*\))?",
        value,
    ):
        return "amount"
    if re.fullmatch(
        r"(?:total\s*)?(?:n\s*w|net\s*(?:weight|wt)|trong\s*luong\s*tinh)(?:\s*\(?kgs?\)?)?", value
    ):
        return "net_weight"
    if re.fullmatch(
        r"(?:total\s*)?(?:g\s*w|gross\s*(?:weight|wt)|trong\s*luong\s*ca\s*bi)(?:\s*\(?kgs?\)?)?",
        value,
    ):
        return "gross_weight"
    if re.fullmatch(
        r"(?:(?:no|number)\s*of\s*)?(?:packages?|cartons?|ctns?|pkgs?|so\s*kien)|(?:quantity|qty)\s*\(?(?:ctns?|pkgs?|cartons?)\)?",
        value,
    ):
        return "total_packages"
    if re.fullmatch(
        r"(?:quantity|qty|q'ty|so\s*luong|sl|pcs)(?:\s*\([^)]*\))?", value
    ) or re.fullmatch(r"(?:quantity|qty)\s+pcs", value):
        return "quantity"
    if re.fullmatch(
        r"(?:unit(?: of measure)?|u\s*/?\s*o\s*/?\s*m|dvt|don\s*vi(?:\s*tinh)?)", value
    ):
        return "unit"
    return None


def _header_fields(kind: str, rows: list[list[Cell]], *, spreadsheet: bool = False) -> dict:
    fields = {}
    rows = rows[:220]
    table_rows = set()
    if kind in {"INVOICE", "PACKING_LIST"}:
        headings = []
        for row_index, row in enumerate(rows):
            candidate = _item_headings(kind, row)
            if candidate:
                headings = candidate
                table_rows.add(row_index)
            elif headings and not any(TOTAL.match(clean(cell.text)) for cell in row[:5]):
                mapped = _table_cells(row, headings, spreadsheet)
                if mapped.get("description") and any(
                    _mapped_field(name, mapped.get(name, []))
                    for name in (
                        "quantity",
                        "unit_price",
                        "amount",
                        "net_weight",
                        "gross_weight",
                        "hs_code",
                    )
                ):
                    table_rows.add(row_index)
    for row_index, row in enumerate(rows):
        if row_index in table_rows:
            continue
        for index, cell in enumerate(row):
            if _standalone_title(cell.text):
                continue
            for name, pattern in LABEL_PATTERNS.items():
                if name in fields:
                    continue
                if name == "verified_gross_mass" and kind != "VGM":
                    continue
                if name in {"invoice_date", "invoice_number"} and kind not in {
                    "INVOICE",
                    "PACKING_LIST",
                    "UNKNOWN",
                }:
                    continue
                if name in {"gross_weight", "net_weight", "total_packages"} and kind in {
                    "INVOICE",
                    "PACKING_LIST",
                }:
                    # Tables often repeat these labels immediately above per-item figures.
                    # Totals are handled by the positional table parser.
                    if len(row) > 2 and any(
                        column(c.text) in {"description", "quantity"} for c in row
                    ):
                        continue
                match = pattern.match(fold(cell.text))
                if not match:
                    continue
                label = match[0]
                remainder = cell.text[match.end() :].strip()
                delimiter = re.match(r"^[:：=]\s*", remainder)
                if (
                    label.strip() == "date"
                    and not delimiter
                    and (kind != "INVOICE" or row_index > 15)
                ):
                    continue
                if label.strip() == "made in" and row_index > 25:
                    continue
                if remainder and not delimiter and name in {"exporter", "importer", "vessel"}:
                    continue
                raw = re.sub(r"^[:：=\s]+", "", remainder)
                # Country controls the origin scope. Ignore service labels containing more qualifiers.
                if raw and (
                    _looks_like_field_label(raw)
                    or (raw.startswith(("/", "(")) and name not in NUMBER_FIELDS)
                ):
                    continue
                if raw and (
                    name in DATE_FIELDS
                    or name in NUMBER_FIELDS
                    or delimiter
                    or name
                    in {
                        "currency",
                        "container_number",
                        "country_of_origin",
                        "invoice_number",
                        "bl_number",
                    }
                ):
                    evidence = field(name, cell, raw)
                    if evidence:
                        fields[name] = evidence
                        continue
                candidates = row[index + 1 : index + 2]
                if not candidates and row_index + 1 < len(rows) and row_index + 1 not in table_rows:
                    # Workbook indices are exact columns. Native layout may be
                    # offset slightly by font alignment or OCR positioning.
                    margin = 0 if "!" in cell.locator else 5
                    candidates = [
                        candidate
                        for candidate in rows[row_index + 1]
                        if abs(candidate.x - cell.x) <= margin
                    ][:1]
                for candidate in candidates:
                    if _looks_like_field_label(candidate.text):
                        continue
                    if column(candidate.text) and name not in {"currency", "container_number"}:
                        continue
                    evidence = field(name, candidate)
                    if evidence:
                        fields[name] = evidence
                        break
    if (
        kind
        in {
            "BOOKING",
            "BILL_OF_LADING",
            "ARRIVAL_NOTICE",
            "EDO",
            "VGM",
            "SI",
            "CONTAINER_DETAIL",
            "WAREHOUSE_RELEASE",
            "CUSTOMS_DECLARATION",
        }
        and "container_number" not in fields
    ):
        for row in rows[:150]:
            evidence = next(
                (field("container_number", cell) for cell in row if CONTAINER.search(cell.text)),
                None,
            )
            if evidence:
                fields["container_number"] = evidence
                break
    if kind in {"INVOICE", "PACKING_LIST"}:
        _commercial_parties(rows, fields)
    if kind in TRANSPORT_KINDS:
        _transport_fields(kind, rows, fields)
    return fields


def _transport_fields(kind: str, rows: list[list[Cell]], fields: dict) -> None:
    # A dotted line in a form is a placeholder, so require an actual value
    # before adding a shipping field.
    for row_index, row in enumerate(rows[:110]):
        for index, cell in enumerate(row):
            if _standalone_title(cell.text):
                continue
            for name, pattern in TRANSPORT_PATTERNS.items():
                if name in fields:
                    continue
                label = pattern.match(fold(cell.text))
                if not label:
                    continue
                remainder = cell.text[label.end() :].strip()
                evidence = None
                label_with_qualifier = re.match(
                    r"^\s*(?:[/（(].*?(?:[）)]|(?=:)))?\s*[:：]\s*(.*)$", remainder
                )
                if (
                    label_with_qualifier
                    and label_with_qualifier[1]
                    and not _looks_like_field_label(label_with_qualifier[1])
                    and not re.search(r"\(\s*name\s+(?:and|&)\s+address", clean(cell.text))
                ):
                    evidence = field(name, cell, label_with_qualifier[1])
                elif (
                    remainder in {"", ":", "："}
                    and index + 1 < len(row)
                    and not _looks_like_field_label(row[index + 1].text)
                ):
                    evidence = field(name, row[index + 1])
                elif (
                    name in {"shipper", "consignee", "notify_party"}
                    and (not remainder or re.search(r"\b(?:name|address)\b", clean(remainder)))
                    and row_index + 1 < len(rows)
                ):
                    following = next(
                        (c for c in rows[row_index + 1] if abs(c.x - cell.x) <= 20), None
                    )
                    if following and not _looks_like_field_label(following.text):
                        evidence = field(name, following)
                if (
                    not evidence
                    and name in {"eta", "etd"}
                    and remainder in {"", ":", "："}
                    and row_index + 1 < len(rows)
                ):
                    for following in rows[row_index + 1]:
                        if cell.x - 15 <= following.x <= cell.right + 15 and re.match(
                            r"\s*\d", following.text
                        ):
                            evidence = field(name, following)
                            if evidence:
                                break
                if evidence and re.search(r"[\w\d]", evidence["value"]):
                    fields[name] = evidence
    for logistic_name, canonical_name in (("shipper", "exporter"), ("consignee", "importer")):
        if logistic_name in fields:
            fields.setdefault(canonical_name, fields[logistic_name])
    for row in rows[:60]:
        for index, cell in enumerate(row):
            combined = re.match(r"^vessel\s*/\s*voy(?:age)?\.?\s*:\s*", fold(cell.text))
            if not combined:
                continue
            value_cell = (
                cell
                if cell.text[combined.end() :]
                else next(iter(row[index + 1 : index + 2]), None)
            )
            if value_cell is None:
                continue
            raw = cell.text[combined.end() :] if value_cell is cell else value_cell.text
            vessel, separator, voyage = raw.rpartition("/")
            if separator and vessel.strip() and re.fullmatch(r"[\w-]*\d[\w-]*", voyage.strip()):
                fields["vessel"] = field("vessel", value_cell, vessel)
                fields.setdefault("voyage", field("voyage", value_cell, voyage))
    if kind == "VGM":
        _verified_mass_table(rows, fields)


def _verified_mass_table(rows: list[list[Cell]], fields: dict) -> None:
    if "verified_gross_mass" in fields:
        return
    for index, row in enumerate(rows[:80]):
        for label in row:
            if not re.search(r"\bverified\s+gross\s+mass\s+of\b", clean(label.text)):
                continue
            if not any(
                re.search(r"\b(?:gross\s+(?:\w+\s+){0,2}weight|container\s+no)\b", clean(cell.text))
                for nearby in rows[max(0, index - 2) : index + 4]
                for cell in nearby
            ):
                continue
            for nearby in rows[index + 1 : index + 9]:
                for candidate in nearby:
                    if label.x <= (candidate.x + candidate.right) / 2 <= label.right:
                        evidence = field("verified_gross_mass", candidate)
                        if evidence:
                            fields["verified_gross_mass"] = evidence
                            return


def _invoice_currency(rows: list[list[Cell]], fields: dict, lines: list[dict]) -> None:
    if "currency" in fields:
        return
    money = [fields["total_amount"]] if "total_amount" in fields else []
    money.extend(line[key] for line in lines for key in ("unit_price", "amount") if key in line)
    codes = {}
    for evidence in money:
        for match in CURRENCIES.finditer(evidence["raw"]):
            codes.setdefault(
                match[0].upper(), {**evidence, "raw": match[0], "value": match[0].upper()}
            )
    # Some forms place a separate currency cell beside every price.
    for row in rows:
        for index, cell in enumerate(row):
            nearby = row[max(0, index - 1) : index] + row[index + 1 : index + 2]
            if CURRENCIES.fullmatch(cell.text) and any(
                numeric(neighbor.text) is not None for neighbor in nearby
            ):
                evidence = field("currency", cell)
                if evidence:
                    codes.setdefault(evidence["value"], evidence)
    if len(codes) == 1:
        fields["currency"] = next(iter(codes.values()))


def _commercial_parties(rows: list[list[Cell]], fields: dict) -> None:
    # Some invoice forms describe the buyer as the party bearing account and risk.
    account = re.compile(
        r"^(?:for\s+)?(?:(?:the|your)\s+)?a(?:ccount|/c)\s*(?:&|and)\s*risk\s+of.*?[:：]\s*", re.I
    )
    for index, row in enumerate(rows[:12]):
        for cell in row:
            match = account.match(fold(cell.text))
            if match and "importer" not in fields:
                evidence = field("importer", cell, cell.text[match.end() :])
                if evidence:
                    fields["importer"] = evidence
        if (
            index < 4
            and "exporter" not in fields
            and any(
                TITLE_PATTERNS[k].fullmatch(clean(cell.text))
                for k in ("INVOICE", "PACKING_LIST")
                for cell in row
            )
        ):
            preceding = [c for previous in rows[:index] for c in previous]
            company = re.compile(
                r"\b(?:ltd\b|corp(?:oration)?\b|inc\b|llc\b|company\b|co\.|cong ty\b|gmbh\b|limited\b|joint stock\b)",
                re.I,
            )
            for cell in preceding:
                first_line = cell.text.splitlines()[0]
                if company.search(fold(first_line)):
                    evidence = field("exporter", cell, first_line)
                    if evidence:
                        fields["exporter"] = evidence
                        break


def _headings(row: list[Cell], *, packing: bool) -> list[tuple[str, Cell]]:
    entries = [(column(cell.text), cell) for cell in row]
    chosen = {}
    for name, cell in entries:
        if name is None:
            continue
        if name not in chosen or (
            name in {"net_weight", "gross_weight"} and clean(cell.text).startswith("total")
        ):
            chosen[name] = cell
        elif packing and name == "quantity" and "pcs" in clean(cell.text):
            if "total_packages" not in chosen:
                chosen["total_packages"] = chosen[name]
            if "(" in clean(cell.text):
                chosen[name] = cell
    if packing and "quantity" in chosen and clean(chosen["quantity"].text) == "pcs":
        # "PCS" above a merged quantity group can sit alongside unit weight
        # columns. A following explicit quantity label is more precise.
        following = next(
            (
                cell
                for name, cell in entries
                if name == "quantity" and cell.x > chosen["quantity"].x
            ),
            None,
        )
        if following:
            chosen["quantity"] = following
    return sorted(chosen.items(), key=lambda entry: entry[1].x)


def _table_cells(
    row: list[Cell], headings: list[tuple[str, Cell]], spreadsheet: bool
) -> dict[str, list[Cell]]:
    result: dict[str, list[Cell]] = {}
    if spreadsheet:
        position = {cell.x: name for name, cell in headings}
        for cell in row:
            if cell.x in position:
                name = position[cell.x]
            else:
                eligible = [(name, heading) for name, heading in headings if heading.x < cell.x]
                if not eligible:
                    continue
                name, heading = eligible[-1]
                if name == "quantity" and MEASURE.fullmatch(clean(cell.text)):
                    name = "unit"
                elif name not in {"unit_price", "amount"} or cell.x != heading.x + 1:
                    continue
            result.setdefault(name, []).append(cell)
    else:
        description = next((cell for name, cell in headings if name == "description"), None)
        item = next((cell for name, cell in headings if name == "item_number"), None)
        for cell in row:

            def distance(entry: tuple[str, Cell], cell: Cell = cell) -> float:
                name, heading = entry
                if name in NUMBER_FIELDS and re.search(r"\d", cell.text):
                    return abs(cell.right - heading.right)
                if name == "description":
                    return min(
                        abs(cell.x - heading.x),
                        abs(cell.right - heading.right),
                        abs((cell.x + cell.right - heading.x - heading.right) / 2),
                    )
                return abs(cell.x - heading.x)

            name, _ = min(headings, key=distance)
            if (
                name == "item_number"
                and item
                and description
                and cell.x >= item.right - 1
                and cell.x < description.x
            ):
                name = "description"
            result.setdefault(name, []).append(cell)
    return result


def merge_cells(cells: list[Cell]) -> Cell:
    first = cells[0]
    scores = [cell.confidence for cell in cells if cell.confidence is not None]
    return Cell(
        " ".join(cell.text for cell in cells),
        first.locator,
        first.x,
        cells[-1].right,
        min(scores) if scores else None,
    )


def _mapped_field(name: str, cells: list[Cell]) -> dict | None:
    if name in NUMBER_FIELDS:
        for cell in cells:
            candidate = field(name, cell)
            if candidate:
                return candidate
        return None
    return field(name, merge_cells(cells)) if cells else None


BOM_LABELS = {
    "product_code": r"ma\s+(?:sp|san pham)(?:\s+hq)?|product\s+(?:code|number|no)|finished\s+good\s+(?:code|number)|成品(?:編號|编号|料號|料号)",
    "material_code": r"ma\s+(?:nvl|nguyen\s+(?:vat\s+)?lieu|vat\s+tu)(?:\s+hq)?|mao\s+nguyean\s+lieau|(?:raw\s+)?material\s+(?:code|number|no)|component\s+code|原料(?:代碼|代码|編號|编号|料號|料号)",
    "material_description": r"ten\s+(?:nvl|nguyen\s+(?:vat\s+)?lieu|vat\s+tu)|tean\s+nguyean\s+lieau|material\s+(?:name|description)|原料名稱|原料名称",
    "consumption_norm": r"dm|dinh\s+muc(?:\s+su\s+dung)?|nonh\s+mouc(?:\s+sou\s+duing)?|consumption(?:\s+(?:norm|rate))?|quantity\s+per\s+(?:item|unit)|單位用量|单位用量|用量",
    "material_weight": r"tlhh|trong\s+luong\s+(?:hang\s+hoa|nvl|nguyen\s+(?:vat\s+)?lieu)|(?:material|component)\s+weight|原料重量",
    "process_loss": r"(?:dinh muc|dm)\s+tieu hao|nm\s+tieau\s+hao|process\s+loss|損耗量|损耗量",
    "loss_rate": r"ty\s+le\s+hao\s+hut|tyu\s+lea\s+hao\s+huit|(?:scrap|loss)\s+(?:rate|percent)|損耗率|损耗率",
    "material_unit": r"dvt|nvt|don vi(?: tinh)?|uom|unit(?: of measure)?|單位|单位",
    "hs_code": r"hs(?:\s+code)?|ma\s+hs|mao\s+hs|海關編碼|海关编码",
}
BOM_PATTERNS = {
    name: re.compile(rf"^(?:{pattern})(?:\s*\((?:kg|g|%)\))?[\s.:]*$")
    for name, pattern in BOM_LABELS.items()
}
BOM_PRODUCT_HEADER = re.compile(
    r"^(?:ma\s+(?:hang|sp|san pham)(?:\s+hq)?|product\s+(?:code|number|no)|成品(?:編號|编号|料號|料号))\s*[:：=]?\s*$"
)
BOM_POSITIONAL_FIELDS = {"consumption_norm", "material_weight", "process_loss", "loss_rate"}


def _bom_columns(row: list[Cell]) -> dict[str, Cell]:
    headings = {}
    for cell in row:
        for name, pattern in BOM_PATTERNS.items():
            if pattern.fullmatch(clean(cell.text)):
                headings.setdefault(name, cell)
                break
    return headings


def _bom_items(
    rows: list[list[Cell]], spreadsheet: bool, fields: dict, notices: list[str]
) -> list[dict]:
    headings = {}
    items = []
    section_product = None
    product_sections = {}
    for row in rows:
        candidate = _bom_columns(row)
        if "material_code" in candidate and candidate.keys() & BOM_POSITIONAL_FIELDS:
            headings = candidate
            continue
        product = next(
            (
                row[index + 1]
                for index, cell in enumerate(row[:-1])
                if BOM_PRODUCT_HEADER.fullmatch(clean(cell.text))
            ),
            None,
        )
        if product:
            section_product = field("product_code", product)
            if section_product:
                product_sections.setdefault(section_product["value"], section_product)
            continue
        if not headings:
            continue
        if "material_code" not in candidate and candidate.keys() & BOM_POSITIONAL_FIELDS:
            # A second heading row can name the consumption and process loss
            # columns individually under a common merged label.
            headings.update(
                {name: cell for name, cell in candidate.items() if name in BOM_POSITIONAL_FIELDS}
            )
            if all(any(c.x == header.x for header in candidate.values()) for c in row):
                continue
        mapped = _table_cells(
            row, sorted(headings.items(), key=lambda entry: entry[1].x), spreadsheet
        )
        item = {}
        for name, cells in mapped.items():
            evidence = _mapped_field(name, cells)
            if (
                name == "loss_rate"
                and not evidence
                and cells
                and cells[0].text.strip().endswith("%")
            ):
                evidence = field(name, cells[0], cells[0].text.rstrip().removesuffix("%"))
                if evidence:
                    evidence["raw"] = cells[0].text
            if evidence:
                item[name] = evidence
        if "material_code" not in item or not item.keys() & BOM_POSITIONAL_FIELDS:
            continue
        if "product_code" not in item and section_product:
            item["product_code"] = section_product
        if len(items) >= MAX_LINES:
            note_limit(notices)
            break
        items.append(item)
    if len(product_sections) == 1:
        product = next(iter(product_sections.values()))
        if all(item.get("product_code", {}).get("value") == product["value"] for item in items):
            fields["product_code"] = product
    return items


def _item_headings(kind: str, row: list[Cell]) -> list[tuple[str, Cell]]:
    headings = _headings(row, packing=kind == "PACKING_LIST")
    names = {name for name, _ in headings}
    if (
        "description" in names
        and len(names) >= 2
        and ("quantity" in names or kind == "ITEM_MASTER")
    ):
        return headings
    return []


def _line_items(
    kind: str, rows: list[list[Cell]], spreadsheet: bool, fields: dict, notices: list[str]
) -> list[dict]:
    if kind not in {"INVOICE", "PACKING_LIST", "PURCHASE_ORDER", "ITEM_MASTER"}:
        return []
    packing = kind == "PACKING_LIST"
    headings: list[tuple[str, Cell]] = []
    lines = []
    active_table = False
    bundle_components = False
    for row_index, row in enumerate(rows):
        candidate_headings = _item_headings(kind, row)
        if candidate_headings:
            headings = candidate_headings
            if packing:
                heading_keys = {name for name, _ in headings}
                nearby = rows[row_index + 1 : row_index + 2]
                detail_weights = [(column(cell.text), cell) for subrow in nearby for cell in subrow]
                for name in ("net_weight", "gross_weight"):
                    candidates = [(key, cell) for key, cell in detail_weights if key == name]
                    if candidates and name in heading_keys:
                        headings.append((f"detail_{name}", candidates[0][1]))
                headings.sort(key=lambda heading: heading[1].x)
            active_table = False
            bundle_components = False
            continue
        if not headings:
            continue
        mapped = _table_cells(row, headings, spreadsheet)
        if any(SUBTOTAL.match(clean(cell.text)) for cell in row[:5]):
            bundle_components = False
            continue
        if active_table and any(TOTAL.match(clean(cell.text)) for cell in row[:5]):
            source_fields = (
                {"amount": "total_amount"}
                if not packing
                else {
                    "total_packages": "total_packages",
                    "net_weight": "net_weight",
                    "gross_weight": "gross_weight",
                }
            )
            for line_name, header_name in source_fields.items():
                evidence = _mapped_field(line_name, mapped.get(line_name, []))
                if evidence:
                    fields[header_name] = evidence
            if packing and "total_packages" not in fields:
                quantities = mapped.get("quantity", [])
                evidence = next(
                    (
                        field("total_packages", cell)
                        for cell in quantities
                        if re.search(r"\b(?:ctns?|cartons?|pallets?|pkgs?)\b", clean(cell.text))
                    ),
                    None,
                )
                if evidence:
                    fields["total_packages"] = evidence
            bundle_components = False
            continue
        line = {}
        for name, cells in mapped.items():
            if name == "total_packages":
                continue
            canonical = name.removeprefix("detail_")
            if name == canonical and f"detail_{name}" in mapped:
                continue
            evidence = _mapped_field(canonical, cells)
            if evidence:
                line[canonical] = evidence
        if "unit" not in line:
            for cell in mapped.get("quantity", []):
                match = MEASURE.search(cell.text)
                if match:
                    evidence = field("unit", cell, match[0])
                    if evidence:
                        line["unit"] = evidence
                        break
        description = line.get("description", {}).get("value", "")
        if (
            kind == "INVOICE"
            and active_table
            and any(COMPONENT_SECTION.search(clean(cell.text)) for cell in row)
        ):
            bundle_components = True
            continue
        if (
            not description
            or TOTAL.match(clean(description))
            or SUBTOTAL.match(clean(description))
            or column(description)
        ):
            continue
        if line.keys() & {"quantity", "net_weight", "gross_weight", "amount", "hs_code"}:
            if kind == "INVOICE":
                independently_identified = line.keys() & {
                    "item_number",
                    "unit_price",
                    "amount",
                    "hs_code",
                }
                if not independently_identified and (
                    bundle_components or (active_table and COMPONENT_ROW.match(clean(description)))
                ):
                    continue
                if independently_identified:
                    bundle_components = False
            active_table = True
            if len(lines) < MAX_LINES:
                lines.append(line)
            else:
                note_limit(notices)
    return lines


def document_identifier(source: Source, kind: str) -> str | None:
    identifiers = {
        "INVOICE": "invoice_number",
        "PACKING_LIST": "invoice_number",
        "BILL_OF_LADING": "bl_number",
    }
    name = identifiers.get(kind)
    if not name:
        return None
    result = _header_fields(kind, source.rows[:15]).get(name)
    return result["value"] if result else None


def document(
    sources: list[Source], classification: Classification, locator: str, notices: list[str]
) -> dict:
    rows = [row for source in sources for row in source.rows]
    kind = classification.kind
    methods = list(dict.fromkeys(source.method for source in sources))
    spreadsheet = methods == ["spreadsheet"]
    if kind == "BOM":
        fields = {}
        lines = _bom_items(rows, spreadsheet, fields, notices)
    else:
        fields = _header_fields(kind, rows, spreadsheet=spreadsheet)
        lines = _line_items(kind, rows, spreadsheet, fields, notices)
        if kind == "INVOICE":
            _invoice_currency(rows, fields, lines)
    text_parts = []
    remaining = MAX_TEXT
    for row in rows:
        rendered = "\t".join(cell.text for cell in row)
        if len(rendered) > remaining:
            if remaining > 0:
                text_parts.append(rendered[:remaining])
            note_limit(notices)
            break
        text_parts.append(rendered)
        remaining -= len(rendered) + 1
    source_languages = languages(rows)
    return {
        "kind": kind,
        "locator": locator,
        "text": "\n".join(text_parts),
        "method": "+".join(methods),
        "fields": fields,
        "lines": lines,
        "classification": {
            "reason": classification.reason,
            "supporting_fields": list(classification.supporting_fields),
        },
        "languages": source_languages,
    }
