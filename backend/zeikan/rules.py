"""Proposed completion profiles for the two maritime cases in the exercise, not a filing engine."""

import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, localcontext

from sqlalchemy import select

from zeikan.contracts import Header, ItemRead
from zeikan.domain import fingerprint
from zeikan.hs import lookup
from zeikan.models import Resolution, Source

COMMON = (
    "as_of",
    "customs_office",
    "exporter",
    "exporter_address",
    "exporter_country",
    "importer",
    "importer_address",
    "importer_country",
    "invoice_kind",
    "invoice_number",
    "invoice_date",
    "incoterm",
    "currency",
    "total_amount",
    "warehouse_code",
    "port_of_loading",
    "vessel",
    "total_packages",
    "package_unit",
    "gross_weight",
    "weight_unit",
)
PROFILES = {
    "IMPORT": (*COMMON, "importer_code", "bl_number", "port_of_discharge", "eta"),
    "EXPORT": (*COMMON, "exporter_code", "final_place", "etd"),
}
LINE_REQUIRED = (
    "description",
    "quantity",
    "unit",
    "unit_price",
    "amount",
    "country_of_origin",
    "hs_code",
)
FIELD_KINDS = {
    "INVOICE": {
        "invoice_number",
        "invoice_date",
        "exporter",
        "importer",
        "country_of_origin",
        "currency",
        "total_amount",
        "incoterm",
        "payment_method",
        "invoice_kind",
    },
    "PACKING_LIST": {
        "invoice_number",
        "total_packages",
        "gross_weight",
        "net_weight",
        "container_number",
        "package_unit",
        "weight_unit",
    },
    "BILL_OF_LADING": {
        "bl_number",
        "container_number",
        "vessel",
        "voyage",
        "port_of_loading",
        "port_of_discharge",
        "eta",
        "etd",
        "gross_weight",
        "total_packages",
        "shipper",
        "consignee",
    },
    "BOOKING": {
        "booking_number",
        "vessel",
        "voyage",
        "port_of_loading",
        "port_of_discharge",
        "container_number",
        "etd",
        "eta",
    },
    "ARRIVAL_NOTICE": {
        "eta",
        "port_of_loading",
        "port_of_discharge",
        "consignee",
        "vessel",
        "voyage",
        "bl_number",
        "container_number",
    },
    "EDO": {"bl_number", "container_number", "port_of_discharge", "consignee", "vessel"},
    "CONTAINER_DETAIL": {"container_number"},
    # Container gross mass includes tare and is never mapped to cargo gross weight.
    "VGM": {"container_number", "booking_number", "shipper"},
    "SI": {
        "vessel",
        "voyage",
        "container_number",
        "port_of_loading",
        "port_of_discharge",
        "shipper",
        "consignee",
    },
}
NUMBERS = {
    "total_packages",
    "total_amount",
    "gross_weight",
    "net_weight",
    "unit_price",
    "quantity",
    "amount",
}


def normalized(key, value):
    if value is None:
        return None
    if key in NUMBERS:
        try:
            decimal = Decimal(str(value))
            if decimal.is_finite() and abs(decimal.adjusted()) < 60:
                return (
                    format(decimal, "f").rstrip("0").rstrip(".")
                    if decimal.as_tuple().exponent < 0
                    else format(decimal, "f")
                )
        except InvalidOperation:
            pass
    return " ".join(unicodedata.normalize("NFKC", str(value)).upper().split())


def refs(doc, field):
    return {
        "document_id": str(doc.id),
        "locator": field.get("locator", doc.locator),
        "raw": field.get("raw"),
        "value": field.get("value"),
        "confidence": field.get("confidence"),
    }


def header_sources(documents, invoice_id):
    choices = defaultdict(list)
    for doc in documents:
        if doc.kind == "INVOICE" and doc.id != invoice_id:
            continue
        for key, field in doc.evidence.get("fields", {}).items():
            if key in FIELD_KINDS.get(doc.kind, ()) and field.get("value") not in ("", None):
                choices[key].append(refs(doc, field))
    return choices


def header_data(obj):
    return Header.model_validate(obj, from_attributes=True).model_dump(mode="json")


def line_data(obj):
    return ItemRead.model_validate(obj, from_attributes=True).model_dump(mode="json")


def check(db, job, draft, lines, documents):
    # NUMERIC(30,10) values can exceed the default 28-digit Decimal context.
    with localcontext() as ctx:
        ctx.prec = 80
        return _check(db, job, draft, lines, documents)


def _check(db, job, draft, lines, documents):
    notes = []
    answers = {
        r.fingerprint: r.reason
        for r in db.scalars(select(Resolution).where(Resolution.draft_id == draft.id))
    }
    header = header_data(draft)

    def emit(field, status, msg, *, sources=(), resolve=False, context=None):
        code = fingerprint([draft.invoice_id, field, status, msg, sources, context])
        answer = answers.get(code) if resolve else None
        notes.append(
            dict(
                field=field,
                status=status,
                message=msg,
                blocking=(status != "MATCH" and not answer),
                resolvable=resolve,
                fingerprint=code,
                sources=list(sources),
                resolution=answer,
            )
        )

    for row in db.execute(
        select(Source.id, Source.state, Source.warnings).where(
            Source.job_id == job.id, ~Source.ignored
        )
    ):
        if row.state != "READY":
            emit(
                "files/" + str(row.id),
                "REVIEW",
                "Thay hoặc loại tệp lỗi." if row.state == "FAILED" else "Tệp đang được xử lý.",
            )
        elif row.warnings:
            emit("files/" + str(row.id), "REVIEW", " ".join(row.warnings), resolve=True)
    if not draft.invoice_id:
        emit("invoice_id", "MISSING", "Xác nhận một hóa đơn thương mại.")
    for doc in documents:
        if doc.kind == "INVOICE" and draft.invoice_id and doc.id != draft.invoice_id:
            emit(
                "documents/" + str(doc.id),
                "REVIEW",
                "Có hóa đơn hoặc bản sửa khác. Xác định phiên bản dùng hoặc tách hồ sơ.",
            )
        if doc.kind == "UNKNOWN":
            emit(
                "documents/" + str(doc.id),
                "REVIEW",
                "Cần phân loại hoặc loại tài liệu chưa nhận diện.",
            )
    required = list(PROFILES[job.direction])
    if header.get("bl_number"):
        required.append("bill_kind")
    for flag, key in (
        ("container_required", "container_number"),
        ("permit_required", "permit_reference"),
        ("origin_proof_required", "origin_proof"),
    ):
        if header[flag] is True:
            required.append(key)
        if header[flag] is None:
            emit("header/" + flag, "REVIEW", "Xác nhận điều kiện áp dụng.")
    for key in required:
        if header[key] is None:
            emit("header/" + key, "MISSING", "Bổ sung trường bắt buộc cho hồ sơ đường biển.")
    if (
        draft.net_weight is not None
        and draft.gross_weight is not None
        and draft.net_weight > draft.gross_weight
    ):
        emit("header/net_weight", "MISMATCH", "Trọng lượng tịnh vượt trọng lượng cả bì.")
    if draft.total_packages is not None and (
        draft.total_packages < 1 or draft.total_packages != int(draft.total_packages)
    ):
        emit("header/total_packages", "MISMATCH", "Số kiện phải là số nguyên dương.")
    if draft.etd and draft.eta and draft.etd > draft.eta:
        emit("header/eta", "MISMATCH", "Ngày đến trước ngày đi.")
    choices = header_sources(documents, draft.invoice_id)
    usable = {str(d.id): d.kind for d in documents}
    for key, ref in draft.provenance.items():
        if ref.get("origin") == "document" and key not in FIELD_KINDS.get(
            usable.get(ref.get("document_id")), ()
        ):
            emit(
                "header/" + key,
                "REVIEW",
                "Nguồn đã bị loại hoặc đổi loại. Xác nhận lại giá trị hoặc làm mới dữ liệu từ hóa đơn.",
            )
    for key, sources in choices.items():
        selected = header.get(key)
        if selected is None and key in required:
            continue
        values = {normalized(key, s["value"]) for s in sources}
        if selected is not None:
            values.add(normalized(key, selected))
        if len(values) > 1:
            emit(
                "header/" + key,
                "MISMATCH",
                "Giá trị khác nhau giữa các nguồn hoặc bản nháp.",
                sources=sources,
                resolve=True,
                context=selected,
            )
        elif len(sources) > 1:
            emit("header/" + key, "MATCH", "Các nguồn khớp nhau.", sources=sources)
    if not lines:
        emit("lines", "MISSING", "Cần ít nhất một dòng hàng.")
    if lines and draft.total_amount is not None and all(line.amount is not None for line in lines):
        total = sum(line.amount for line in lines)
        equal = total == draft.total_amount
        emit(
            "header/total_amount",
            "MATCH" if equal else "MISMATCH",
            "Tổng dòng khớp hóa đơn."
            if equal
            else "Tổng dòng khác trị giá hóa đơn. Kiểm tra giảm giá, phụ phí và làm tròn.",
            resolve=not equal,
            context=[
                str(total),
                str(draft.total_amount),
                draft.currency,
                [(str(row.id), str(row.amount), row.item_number, row.description) for row in lines],
            ],
        )
    packing = defaultdict(list)
    rows = {}
    used = defaultdict(list)
    for doc in documents:
        if doc.kind != "PACKING_LIST":
            continue
        if not doc.evidence.get("lines"):
            emit(
                f"documents/{doc.id}/packing",
                "REVIEW",
                "Chưa đọc được dòng hàng trên phiếu đóng gói.",
                sources=[{"document_id": str(doc.id), "locator": doc.locator}],
                resolve=True,
            )
        for idx, item in enumerate(doc.evidence.get("lines", [])):
            rows[doc.id, idx] = (doc, item)
            for key in ("item_number", "description"):
                match = normalized(key, item.get(key, {}).get("value"))
                if match:
                    packing[key, match].append((doc, idx, item))
    freq = Counter(
        (key, normalized(key, getattr(line, key)))
        for key in ("item_number", "description")
        for line in lines
    )
    for line in lines:
        prefix = "lines/" + str(line.id) + "/"
        item = line_data(line)
        for key in LINE_REQUIRED:
            if item[key] is None:
                emit(prefix + key, "MISSING", "Thiếu thông tin dòng hàng.")
        if line.hs_code:
            if not lookup(line.hs_code):
                emit(prefix + "hs_code", "REVIEW", "Chưa tìm thấy trong danh mục HS cục bộ.")
            elif not line.provenance.get("hs_code", {}).get("decision_id"):
                emit(prefix + "hs_code", "REVIEW", "Mã trích xuất cần người lập xác nhận.")
        if line.quantity is not None and line.quantity <= 0:
            emit(prefix + "quantity", "MISMATCH", "Số lượng phải dương.")
        if (line.quantity2 is None) != (line.unit2 is None):
            emit(prefix + "quantity2", "MISSING", "Điền đồng thời lượng và đơn vị thứ hai.")
        if line.quantity2 is not None and line.quantity2 <= 0:
            emit(prefix + "quantity2", "MISMATCH", "Lượng thứ hai phải dương.")
        if (line.net_weight is not None or line.gross_weight is not None) and not line.weight_unit:
            emit(prefix + "weight_unit", "MISSING", "Cần đơn vị trọng lượng của dòng.")
        if (
            line.net_weight is not None
            and line.gross_weight is not None
            and line.net_weight > line.gross_weight
        ):
            emit(prefix + "net_weight", "MISMATCH", "Trọng lượng tịnh vượt trọng lượng cả bì.")
        if line.price_basis is not None and line.price_basis <= 0:
            emit(prefix + "price_basis", "MISMATCH", "Hệ số tính giá phải dương.")
        elif None not in (line.unit_price, line.quantity, line.amount):
            amount = line.quantity * line.unit_price / (line.price_basis or Decimal(1))
            if amount != line.amount:
                emit(
                    prefix + "amount",
                    "MISMATCH",
                    "Thành tiền khác lượng nhân đơn giá theo hệ số.",
                    resolve=True,
                    context=item,
                )
        if not packing:
            continue
        matched = []
        for key in ("item_number", "description"):
            tag = (key, normalized(key, item.get(key)))
            if tag[1] and packing.get(tag):
                if freq[tag] == 1:
                    matched = packing[tag]
                break
        if len(matched) != 1:
            emit(
                prefix + "packing",
                "REVIEW",
                "Không ghép duy nhất được dòng đóng gói. Không tự cộng các dòng.",
                resolve=True,
                context=[
                    item,
                    [(str(d.id), i) for d, i, _ in matched],
                    [str(d.id) for d in documents if d.kind == "PACKING_LIST"],
                ],
            )
            continue
        doc, idx, pk = matched[0]
        used[doc.id, idx].append(str(line.id))
        same_unit = bool(
            item.get("unit")
            and normalized("unit", item["unit"])
            == normalized("unit", pk.get("unit", {}).get("value"))
        )
        for key in (
            "item_number",
            "quantity",
            "unit",
            "description",
            "country_of_origin",
            "gross_weight",
            "net_weight",
        ):
            if key not in pk or not item.get(key):
                continue
            origin = refs(doc, pk[key])
            if key == "quantity" and not same_unit:
                emit(
                    prefix + key,
                    "REVIEW",
                    "Chưa có đơn vị tương thích để so sánh lượng.",
                    sources=[origin],
                    resolve=True,
                    context=[item, pk.get("unit")],
                )
                continue
            if key in ("gross_weight", "net_weight") and (
                not item.get("weight_unit")
                or normalized("weight_unit", item["weight_unit"])
                != normalized("weight_unit", pk.get("weight_unit", {}).get("value"))
            ):
                emit(
                    prefix + key,
                    "REVIEW",
                    "Xác nhận đơn vị trọng lượng trước khi đối chiếu.",
                    sources=[origin],
                    resolve=True,
                    context=item,
                )
                continue
            equal = normalized(key, item[key]) == normalized(key, origin["value"])
            emit(
                prefix + key,
                "MATCH" if equal else "MISMATCH",
                "Khớp phiếu đóng gói." if equal else "Khác phiếu đóng gói.",
                sources=[origin],
                resolve=not equal,
                context=item,
            )
    # Preserve every original packing row, including extras that have no invoice
    # match and rows pointed to by two independent identifiers.
    discrepancies = defaultdict(list)
    for (doc_id, idx), (doc, pk) in rows.items():
        ids = used[doc_id, idx]
        if len(ids) == 1:
            continue
        sample = pk.get("item_number") or pk.get("description") or pk.get("quantity") or {}
        discrepancies[doc_id, bool(ids)].append(
            {
                **refs(doc, sample),
                "row": idx + 1,
                "line_ids": ids,
                "quantity": pk.get("quantity", {}).get("value"),
                "unit": pk.get("unit", {}).get("value"),
            }
        )
    for (doc_id, reused), sources in discrepancies.items():
        group = "reused" if reused else "unmatched"
        text = (
            "Dòng đóng gói đang ghép với nhiều dòng khai."
            if reused
            else "Có dòng đóng gói chưa ghép được với dòng khai."
        )
        emit(
            f"documents/{doc_id}/packing/{group}",
            "REVIEW",
            text,
            sources=sources,
            resolve=True,
            context=[
                (str(row.id), row.item_number, row.description, row.quantity, row.unit)
                for row in lines
            ],
        )
    return notes
