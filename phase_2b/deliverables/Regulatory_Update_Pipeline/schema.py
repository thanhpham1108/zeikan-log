"""One metadata model for Parquet, PostgreSQL reference, DBML and QA."""

from regbase import *
import pyarrow as pa
from dataclasses import dataclass

TYPES = {
    "s": ("text", pa.string()),
    "i": ("integer", pa.int32()),
    "l": ("bigint", pa.int64()),
    "d": ("date", pa.date32()),
    "t": ("timestamptz", pa.timestamp("us", tz="UTC")),
    "j": ("jsonb", pa.string()),
    "b": ("boolean", pa.bool_()),
}
SCHEMA_VERSION = "1.0.0"


@dataclass(frozen=True)
class Column:
    name: str
    typ: str
    optional: bool
    target: str


@dataclass
class Entity:
    name: str
    note: str
    group: str
    cols: dict
    pk: str
    unique: list
    indexes: list

    def arrow(self):
        return pa.schema(
            [
                pa.field(
                    f.name,
                    TYPES[f.typ][1],
                    nullable=f.optional,
                    metadata={b"postgres": TYPES[f.typ][0].encode()},
                )
                for f in self.cols.values()
            ],
            metadata={
                b"schema": SCHEMA_VERSION.encode(),
                b"table": self.name.encode(),
                b"description_vi": self.note.encode(),
            },
        )


TABLES = {}


def t(name, note, spec, unique="", idx=""):
    cols = {}
    for part in spec.split():
        col, _, ref = part.partition(">")
        col, _, typ = col.partition(":")
        optional = col.endswith("?")
        col = col.rstrip("?")
        if col in cols or not re.fullmatch("[a-z][a-z0-9_]*", col):
            raise ValueError(col)
        cols[col] = Column(col, typ or "s", optional, ref)
    parse = lambda s: [x.split(",") for x in s.split()]
    table = Entity(name, note, group, cols, next(iter(cols)), parse(unique), parse(idx))
    TABLES[name] = table


group = "Registry"
t(
    "regulatory_authorities",
    "Cơ quan tại thời điểm ban hành hoặc chủ thể quản lý nguồn. Chức năng hiện hành cần rà soát riêng.",
    "authority_id authority_name_vi",
)
t(
    "regulatory_sources",
    "Nguồn tra cứu, tình trạng truy cập và giới hạn quyền sử dụng.",
    """source_id source_name_vi authority_id>regulatory_authorities url authority_class scope_vi formats strategy_vi api_status authentication frequency_vi automated_access redistribution commercial_use rate_limit_vi completeness_vi reliability_vi history_vi integration access_method checked_at:t availability http_status?:i observations_vi? signals? access_evidence_json?:j""",
    "url",
    "authority_id",
)
t(
    "regulatory_domains",
    "Lĩnh vực độc lập để rà soát theo chiều giao dịch.",
    "domain_id domain_name_vi scope_vi",
)
t(
    "domain_authorities",
    "Cơ quan cần đối chiếu trong từng lĩnh vực.",
    "link_id domain_id>regulatory_domains authority_id>regulatory_authorities",
    "domain_id,authority_id",
)
t(
    "hs_reference",
    "Khóa nối Phase 2A. Mô tả và toàn bộ phân cấp được đọc tại nguồn chuẩn.",
    "record_id hs_code nomenclature_version node_id section_id chapter_code heading_code subheading_code effective_from:d effective_to?:d source_id",
    "nomenclature_version,hs_code nomenclature_version,node_id",
    "chapter_code heading_code subheading_code",
)
t(
    "phase1_attributes",
    "Khóa từ điển Phase 1 và trường đích dùng để phân tích tác động.",
    "attribute_id table_name column_name business_name_vi",
    "table_name,column_name",
)
group = "Law"
t(
    "legal_documents",
    "Định danh văn bản trong phạm vi cơ quan, số ký hiệu và năm.",
    "document_id document_number issuing_authority_id>regulatory_authorities document_type legal_character",
    "document_number,issuing_authority_id",
)
t(
    "legal_document_versions",
    "Bản quan sát gồm siêu dữ liệu và tệp gốc. Ngày công báo và ngày hiệu lực có ý nghĩa riêng.",
    """document_version_id document_id>legal_documents source_id>regulatory_sources title_vi source_url signed_on?:d published_on?:d reported_start?:d effective_from?:d effective_to?:d temporal_status temporal_note_vi publication_details_json:j metadata_hash raw_page_hash snapshot_hash normalized_hash known_from:t known_to?:t checked_at:t parser_version acquisition_status rights_class verification_status""",
    "document_id,snapshot_hash",
    "source_id,checked_at effective_from,effective_to",
)
t(
    "source_assets",
    "Tệp theo từng phần của văn bản, nhận diện bằng SHA-256 và số thứ tự.",
    "asset_id document_version_id>legal_document_versions ordinal:i file_name direct_url resolved_url file_type file_bytes:l sha256 http_status:i http_etag? last_modified? retrieved_at:t checked_at:t is_primary:b source_pages?:i ocr_pages:i scan_gaps:i",
    "document_version_id,ordinal",
    "sha256",
)
t(
    "document_domains",
    "Một phiên bản văn bản có thể điều chỉnh nhiều lĩnh vực.",
    "link_id document_version_id>legal_document_versions domain_id>regulatory_domains",
    "document_version_id,domain_id",
    "domain_id",
)
t(
    "legal_provisions",
    "Một nút cấu trúc theo bản đọc. Ngày mặc định, nguồn và quyền qua khóa phiên bản văn bản và tệp.",
    """provision_version_id provision_id document_version_id>legal_document_versions asset_id>source_assets parent_version_id?>legal_provisions ordinal:i provision_type article_number? clause_number? point_number? subpoint_number? appendix_number? chapter_number? section_number? table_number? row_number?:i heading_vi? original_text_vi normalized_text_vi source_page?:i source_location domain_id>regulatory_domains context_json?:j signals? content_hash extraction_method verification_status""",
    "document_version_id,ordinal document_version_id,source_location",
    "provision_id parent_version_id document_version_id,article_number,clause_number document_version_id,appendix_number domain_id",
)
t(
    "legal_relationships",
    "Quan hệ liên văn bản có địa chỉ chứng cứ. REFERENCES chỉ đánh dấu dẫn chiếu.",
    """relationship_id source_version_id>legal_document_versions evidence_id>legal_provisions target_document_id>legal_documents target_provision_version_id?>legal_provisions relationship_type relationship_level scope_vi effective_from?:d effective_to?:d verification_status""",
    "source_version_id,evidence_id,target_document_id,relationship_type",
    "target_document_id,relationship_type",
)
t(
    "legal_time_markers",
    "Căn cứ thời gian và chuyển tiếp theo đoạn. Không tự suy ngày cụ thể khi chưa có bằng chứng.",
    "marker_id provision_version_id>legal_provisions marker_type effective_from?:d effective_to?:d scope_vi verification_status",
    "provision_version_id,marker_type",
)
group = "Scope"
t(
    "scope_expressions",
    "Mệnh đề gốc và điều kiện khai triển theo phiên bản danh mục, kể cả dòng không thể nối mã.",
    """scope_id group_code provision_version_id>legal_provisions original_expression_vi original_code? expression_type expression_json:j referenced_nomenclature target_nomenclature alignment_status expansion_basis candidate_count:i review_note_vi verification_status""",
    "group_code,provision_version_id",
    "expression_type",
)
t(
    "hs_code_crosswalks",
    "Quan hệ giữa mã nguồn và đích. Mỗi dòng là một cạnh, cho phép tách hoặc gộp. Để trống đích khi thiếu bằng chứng.",
    "crosswalk_id scope_id>scope_expressions source_version source_code target_version record_id?>hs_reference correspondence_type evidence_url? verification_status notes_vi",
    "scope_id,source_code,record_id",
    "source_version,source_code",
)
t(
    "chemical_identifiers",
    "Mã CAS theo dòng phụ lục. Dùng để định danh ứng viên và tra nhóm quản lý, không tự gán mã HS.",
    "chemical_id provision_version_id>legal_provisions cas_number checksum_valid:b list_name_vi? verification_status",
    "provision_version_id,cas_number",
    "cas_number",
)
group = "Rules"
t(
    "regulatory_rules",
    "Một phiên bản yêu cầu nghiệp vụ theo căn cứ tại thời điểm biết.",
    """rule_version_id rule_id rule_code rule_name_vi domain_id>regulatory_domains authority_id>regulatory_authorities trade_direction commodity_scope requirement_type action_vi business_stage effective_from?:d effective_to?:d temporal_status known_from:t known_to?:t rule_hash verification_status""",
    "rule_id,rule_hash",
    "domain_id,trade_direction,effective_from rule_code",
)
t(
    "rule_sources",
    "Cầu nối nhiều căn cứ cho nhiều quy tắc.",
    "link_id rule_version_id>regulatory_rules provision_version_id>legal_provisions evidence_role",
    "rule_version_id,provision_version_id,evidence_role",
    "provision_version_id",
)
t(
    "rule_conditions",
    "Cây JSON có kiểm tra lược đồ. Không chạy mã trong nội dung.",
    "condition_id rule_version_id>regulatory_rules condition_role schema_version condition_json:j fields_json:j",
    "rule_version_id,condition_role,condition_id",
)
t(
    "rule_attribute_links",
    "Quan hệ phụ thuộc tới dữ kiện khai báo. Dùng để phân tích ảnh hưởng, không tự điền trường.",
    "link_id rule_version_id>regulatory_rules attribute_id>phase1_attributes reason_vi",
    "rule_version_id,attribute_id",
    "attribute_id",
)
t(
    "rule_scopes",
    "Nối quy tắc với từng mệnh đề phụ lục, gồm cả phạm vi chưa có mã.",
    "link_id rule_version_id>regulatory_rules scope_id>scope_expressions",
    "rule_version_id,scope_id",
    "scope_id",
)
t(
    "rule_hs_mappings",
    "Một ứng viên theo quy tắc, dòng nguồn và mã Phase 2A. Hai dòng khác căn cứ có thể cùng mã.",
    "mapping_id rule_version_id>regulatory_rules scope_id>scope_expressions record_id>hs_reference mapping_type effective_from?:d effective_to?:d last_verified?:t verification_status",
    "rule_version_id,scope_id,record_id",
    "record_id,effective_from scope_id",
)
t(
    "rule_exceptions",
    "Ngoại lệ trong phạm vi một quy tắc cụ thể.",
    "exception_id rule_version_id>regulatory_rules condition_id>rule_conditions provision_version_id>legal_provisions description_vi verification_status",
    "rule_version_id,condition_id,provision_version_id",
)
t("document_types", "Loại chứng từ nghiệp vụ.", "type_code name_vi")
t(
    "document_requirements",
    "Mối liên hệ giữa yêu cầu và chứng từ, có điều kiện, phạm vi, thời điểm và lựa chọn thay thế.",
    """requirement_id rule_version_id>regulatory_rules type_code>document_types provision_version_id>legal_provisions condition_id?>rule_conditions requirement_role document_scope issuer_vi alternative_vi? electronic_vi timing_vi validity_vi verification_status""",
    "rule_version_id,type_code,provision_version_id",
    "type_code",
)
group = "Operations"
t(
    "regulatory_change_events",
    "Sự kiện được quan sát. Ngày thay đổi pháp lý tách khỏi thời gian phát hiện.",
    """change_event_id document_id>legal_documents previous_version_id?>legal_document_versions new_version_id>legal_document_versions target_document_id?>legal_documents change_type old_reference? new_reference affected_provisions_json:j effective_from?:d detected_at:t interpretation_status review_priority evidence_url""",
    idx="document_id,detected_at target_document_id",
)
t(
    "regulatory_update_impacts",
    "Đối tượng chịu tác động hoặc cần đánh giá lại, có thể trỏ qua một tập quy tắc.",
    "impact_id change_event_id>regulatory_change_events entity_type entity_id previous_state proposed_state severity action_vi effective_from?:d verification_status",
    "change_event_id,entity_type,entity_id",
    "entity_type,entity_id",
)
t(
    "source_sync_history",
    "Quan sát đồng bộ theo nguồn, kể cả thất bại.",
    "sync_id source_id>regulatory_sources attempted_at:t completed_at?:t mode status requests:i documents:i failures:i details_vi?",
    "",
    "source_id,attempted_at",
)
t(
    "verification_records",
    "Kiểm tra kỹ thuật và duyệt nghiệp vụ được ghi thành sự kiện độc lập.",
    "verification_id entity_type entity_id check_type check_result method_vi evidence_reference reviewed_at:t reviewer verification_scope",
    "",
    "entity_type,entity_id",
)
t(
    "review_queue",
    "Câu hỏi cần xác nhận và các nhóm công việc có thể tiếp tục.",
    """issue_id priority record_id?>hs_reference document_id?>legal_documents domain_id?>regulatory_domains rule_version_id?>regulatory_rules conflict_type problem_vi ambiguity_vi impact_vi interpretations_vi resolution_vi question_vi supporting_url? status""",
    idx="priority,status",
)
t(
    "hs_regulatory_coverage",
    "Kết quả nghiên cứu theo từng mã, lĩnh vực, chiều và mốc. Không có ứng viên vẫn cần kiểm tra.",
    """coverage_id record_id>hs_reference domain_id>regulatory_domains trade_direction reference_date:d research_status candidate_count:i applicable_count:i candidate_rules_json:j applicable_rules_json:j unresolved_conditions_json:j last_research_on?:d verification_status gap_vi""",
    "record_id,domain_id,trade_direction,reference_date",
    "domain_id,trade_direction,research_status",
)

NOTES = {
    "effective_to": "Ngày chấm dứt loại trừ, chưa xác định để trống.",
    "effective_from": "Ngày bắt đầu bao gồm, không mặc nhiên là ngày ký.",
    "known_from": "Thời điểm hệ thống thu nhận bằng chứng.",
    "known_to": "Thời điểm ngừng sử dụng phiên bản trong hệ thống.",
    "record_id": "Khóa gốc Phase 2A giữ nguyên số 0 đầu.",
    "attribute_id": "Khóa ATTR của Phase 1.",
    "verification_status": "Trạng thái chứng cứ, tách xác nhận pháp lý với kiểm tra kỹ thuật.",
    "condition_json": "Biểu thức khai báo theo condition.schema.json.",
    "context_json": "Tiêu đề, ô gộp, trích dẫn và đường dẫn thông tin bổ trợ.",
    "original_text_vi": "Bản đọc của tệp nguồn, có thể chứa lỗi OCR hoặc mất bố cục.",
    "source_location": "Địa chỉ trong bản gốc. Số đầu là chỉ mục tệp từ 1.",
    "candidate_count": "Số ứng viên trong phạm vi của dòng, chưa phê duyệt.",
    "last_verified": "Chỉ điền khi có bản ghi thẩm định áp dụng.",
    "checked_at": "Lần kiểm tra kỹ thuật gần nhất, không chứng nhận hiệu lực.",
}
NOTES.update(
    dict(s.split("\t", 1) for s in (CFG / "schema_fields_vi.tsv").read_text(encoding="utf8").splitlines()[1:])
)
if set(NOTES) != {c for m in TABLES.values() for c in m.cols}:
    raise ValueError("Missing or obsolete field definition")


def indexes(table):
    out = []
    for fields in table.unique + table.indexes:
        out.append((fields, fields in table.unique))
    for field in table.cols.values():
        if field.target and not any(keys[0] == field.name for keys, _ in out):
            out.append(([field.name], False))
    return out


def dbml(*, legacy=True):
    lines = [
        "Project zeikan_regulations {",
        "  database_type: 'PostgreSQL'",
        "  Note: 'Nghiên cứu tính áp dụng theo từng phiên bản. Mọi khoảng thời gian dùng đầu đóng, cuối mở. Chỉ chuyên gia mới phê duyệt quy tắc.'",
        "}",
        "",
    ]
    refs = []
    groups = {}
    for name, m in TABLES.items():
        lines.append(f"Table {name} {{")
        groups.setdefault(m.group, []).append(name)
        for col in m.cols.values():
            typ = TYPES[col.typ][0]
            flags = []
            if col.name == m.pk:
                flags += ["pk"]
            if not col.optional:
                flags += ["not null"]
            if col.name in NOTES:
                flags.append(f"note: '{NOTES[col.name]}'")
            if col.target:
                refs.append(
                    "Ref: "
                    + name
                    + "."
                    + col.name
                    + " > "
                    + col.target
                    + "."
                    + TABLES[col.target].pk
                    + " [delete: restrict, update: restrict]"
                )
            lines.append("  " + col.name + " " + typ + (" [" + ", ".join(flags) + "]" if flags else ""))
        idx = indexes(m)
        if idx:
            lines.append("  indexes {")
            for cols, u in idx:
                if not set(cols) <= set(m.cols):
                    raise ValueError(cols)
                desc = cols[0] if len(cols) == 1 else "(" + ", ".join(cols) + ")"
                lines.append("    " + desc + (" [unique]" if u else ""))
            lines.append("  }")
        checks = []
        for a, b in [("effective_from", "effective_to"), ("known_from", "known_to")]:
            if b in m.cols:
                checks.append(f"{b} IS NULL OR {a} IS NULL OR {b} > {a}")
        if "trade_direction" in m.cols:
            checks.append(
                "trade_direction IN ('IMPORT','EXPORT'"
                + (",'BOTH'" if name == "regulatory_rules" else "")
                + ")"
            )
        if name == "hs_reference":
            checks.append("hs_code ~ '^[0-9]{8}$'")
        if name == "hs_regulatory_coverage":
            checks.append("applicable_count >= 0 AND candidate_count >= 0")
        if checks and legacy:
            lines += ["  // CHECK (" + v + ")" for v in checks]
        if checks and not legacy:
            lines.append("  checks {")
            lines += ["    `" + v + "`" for v in checks]
            lines.append("  }")
        lines.append(f"  Note: '{m.note}'")
        lines.extend(["}", ""])
    for label, tables in groups.items():
        lines += ["TableGroup " + label + " {"] + ["  " + k for k in tables] + ["}", ""]
    return "\n".join(lines + refs) + "\n"


def dictionary():
    return {
        n: {
            "description_vi": m.note,
            "primary_key": m.pk,
            "group": m.group,
            "columns": {
                c.name: dict(
                    postgresql=TYPES[c.typ][0],
                    nullable=c.optional,
                    foreign_table=c.target or None,
                    note_vi=NOTES.get(c.name),
                )
                for c in m.cols.values()
            },
            "indexes": [dict(columns=ks, unique=u) for ks, u in indexes(m)],
        }
        for n, m in TABLES.items()
    }


if __name__ == "__main__":
    import sys

    if "--native-checks" in sys.argv:
        print(dbml(legacy=False), end="")
    else:
        (BASE.parent / "Regulatory_Schema.dbml").write_text(dbml(), encoding="utf-8")
