"""Internal lexical retrieval experiment. Run without arguments to regenerate diagnostics."""

import argparse
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from common import OUT, REP, csvw, load, read, write
from search_index import FlatBM25, Index, tokens

FIXTURE = Path(__file__).with_name("retrieval_queries.json")
LANGUAGES = ("vi", "en")


def samples(lines):
    """Retain the original longest-title sample and add a disjoint, reproducible sample."""
    chapters = defaultdict(list)
    frequencies = {lang: Counter(r["description_" + lang] for r in lines) for lang in LANGUAGES}
    for r in lines:
        chapters[r["chapter_code"]].append(r)
    selected = []
    for data in chapters.values():
        longest = max(data, key=lambda r: len(r["description_vi"]))
        selected.append(("longest", longest))
        pool = [
            r
            for r in data
            if r is not longest
            and all(
                frequencies[lang][r["description_" + lang]] == 1
                and len(tokens(r["description_" + lang])) >= 2
                for lang in LANGUAGES
            )
        ]
        if pool:
            selected.append(
                (
                    "unique",
                    min(pool, key=lambda r: hashlib.sha256(r["record_id"].encode()).digest()),
                )
            )
    return [
        dict(
            sample=group,
            language=lang,
            hs_code=r["hs_code"],
            query=r["description_" + lang],
            equal_text=frequencies[lang][r["description_" + lang]],
        )
        for group, r in selected
        for lang in LANGUAGES
    ]


def measure(index, diag, key):
    for row in diag:
        ranked = index.search(row["query"], len(index.rows))
        code = row["hs_code"]
        row[key] = ranked.index(code) + 1 if code in ranked else None


def summary(diag, group, lang, key):
    ranks = [r[key] for r in diag if r["sample"] == group and r["language"] == lang]
    n = len(ranks)
    return (
        [n]
        + [sum(bool(rank and rank <= k) for rank in ranks) / n for k in (1, 5, 10)]
        + [sum(1 / rank for rank in ranks if rank) / n]
    )


def report(lines, diag, rows):
    n = len(diag)
    line_count = f"{len(lines):,}".replace(",", ".")

    def scores(key):
        ranks = [entry[key] for entry in diag]
        return " | ".join(
            [f"{sum(bool(rank and rank <= k) for rank in ranks)}/{n}" for k in (1, 5, 10)]
            + [f"{sum(1 / r for r in ranks if r) / n:.4f}"]
        )

    output = [
        "# Tìm kiếm tại chỗ · thử nghiệm 1.1",
        "",
        f"Tra cứu được cả {line_count} mã tám số ở dạng liền và dạng có dấu chấm. Tiền tố 480429 trả hai dòng cùng cha. Tìm kiếm chỉ lập danh sách ứng viên đọc lại.",
        "",
        f"Trên {n} lần tìm lại nhãn lá có sẵn, mỗi lần có một bản ghi nguồn làm đích. Không gộp các câu tổng hợp vào phép đo này.",
        "",
        "| Phương pháp | Đúng dòng ở vị trí 1 | Trong 5 dòng đầu | Trong 10 dòng đầu | MRR |",
        "|---|---:|---:|---:|---:|",
        f"| BM25 ban đầu | {scores('baseline_rank')} |",
        f"| Theo nút | {scores('rank')} |",
        "",
        "## Bốn cặp câu tổng hợp không có nhãn",
        "",
        "Mỗi cặp gồm câu có dấu và câu không dấu cùng chủ đề. Nội dung hai câu có thể khác nhau. Giữ nguyên cả tám câu gốc và để gold trống. Đã tham khảo nhóm này khi điều chỉnh tìm kiếm. Cần chuyên gia gán nhãn độc lập trước khi đo độ chính xác phân loại.",
        "",
        "| ID | Câu đưa vào | BM25 ban đầu · 5 mã | Theo nút · 5 mã |",
        "|---|---|---|---|",
    ]

    def result(r):
        return f"| {r['id']} | {r['query']} | {', '.join(r['baseline_top5']) or '∅'} | {', '.join(r['top5']) or '∅'} |"

    paired = [r for r in rows if "pair" in r]
    output += [result(r) for r in paired]
    output += [
        "",
        "### Thông tin cần đối chiếu trước khi thu hẹp phạm vi",
        "",
        "| ID | Chủ đề | Điểm cần làm rõ trong ví dụ |",
        "|---|---|---|",
    ]
    output += [f"| {r['id']} | {r['topic']} | {r['review_vi']} |" for r in paired]
    output += [
        "",
        "Đọc lại trong [Phụ lục I của Thông tư 31](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) theo mã tệp ở [hồ sơ nguồn](../metadata/source_manifest.json). Các điểm dưới đây là quan sát trên nhánh danh mục, chưa tạo quy tắc pháp lý hoặc câu trả lời chuẩn.",
        "",
        "- GAZ-41003 tr. 4 phân biệt ngựa thuần chủng để nhân giống với nhánh còn lại. Trật tự của hai ứng viên không giải quyết được điều kiện giống.",
        "- GAZ-41003 tr. 76 và GAZ-41006 tr. 69 cho thấy cả mô tả mật tự nhiên lẫn mô tả mật nhân tạo có thể chứa cụm 'mật ong tự nhiên'.",
        "- GAZ-41047 tr. 2 có các mốc về điện áp, 200 Ah và chiều cao không kể đầu cực, tay cầm. Không suy ra chiều cao theo định nghĩa này từ chuỗi kích thước. Đối chiếu thêm tr. 91 nếu là phế liệu và GAZ-41050 tr. 90 nếu là giá đỡ.",
        "- GAZ-41027 tr. 35 và 65 có hai nhánh áo sơ mi bằng bông. Cả hai nhánh có thể xuất hiện ở năm kết quả đầu. Chưa đủ dữ kiện để ưu tiên một trong hai. Quy cách đóng gói mật và độ dài tay áo là chi tiết mô tả, chưa chứng minh là tiêu chí bắt buộc của các nhánh này.",
        "",
        "## Các tình huống còn lại",
        "",
        "| ID | Câu đưa vào | BM25 ban đầu · 5 mã | Theo nút · 5 mã |",
        "|---|---|---|---|",
        *[result(r) for r in rows if "pair" not in r],
        "",
        "## Đo khả năng tìm lại bản ghi",
        "",
        "Mỗi mẫu dùng riêng nhãn lá từng ngôn ngữ, đích là dòng đã trích. Nhóm dài nhất lấy nhãn Việt dài nhất mỗi chương, hòa chọn dòng đầu như lần đo gốc. Nhóm duy nhất loại dòng đã chọn, chỉ lấy nhãn có ít nhất hai từ và chỉ xuất hiện một lần ở từng cột Việt và Anh. Mỗi chương đủ điều kiện lấy một dòng theo SHA-256 nhỏ nhất của record_id. Cả hai phương pháp dùng chung truy vấn và đích. Nếu không có kết quả, đóng góp vào mỗi chỉ số bằng 0.",
        "",
        "| Mẫu | Cột | Phương pháp | Số câu | Top 1 | Recall@5 | Recall@10 | MRR |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for group, desc in (("longest", "Dài nhất"), ("unique", "Duy nhất")):
        for lang in LANGUAGES:
            for field, name in (("baseline_rank", "BM25 ban đầu"), ("rank", "Theo nút")):
                n, *metrics = summary(diag, group, lang, field)
                output.append(
                    f"| {desc} | {lang} | {name} | {n} | "
                    + " | ".join(f"{v:.3f}" for v in metrics)
                    + " |"
                )
    output += [
        "",
        "Nhãn dài hoặc duy nhất dễ truy hồi hơn tên thương mại. Nhãn trùng có thể cho nhiều đích hợp lý. Không dùng các chỉ số trên để đánh giá độ chính xác khai báo. Xem [thứ hạng từng câu](self_retrieval.csv) và [bộ truy vấn tổng hợp](synthetic_queries.json).",
        "",
        "## Cách xếp hạng và giới hạn",
        "",
        "1. BM25 ban đầu tính trên hai đường dẫn nối liền (k1=1,2, b=0,75). Bản theo nút chấm từng nhãn riêng, giảm ảnh hưởng của tên phần, chương và các cụm lặp. Giữ lần khớp mạnh nhất của từng cụm 1–3 từ trên đường dẫn. Dùng hệ số bão hòa 0,4, chuẩn độ dài 10 từ và b=0,2. Ưu tiên phần đầu tên hàng, nhãn ngắn khớp đầu truy vấn và các dòng có đủ từ khóa ở các cấp khác nhau. Đồng điểm sắp theo mã, không suy ra xác suất.",
        "2. Chỉ bản dùng tra cứu bỏ dấu và chuẩn hóa ắc quy/ắc qui, 12V/12 V, một số cách viết thông dụng như áo thun, PVC và số nhiều tiếng Anh. Với bình ắc quy, de xe có thể được thử theo nghĩa khởi động, cần xác nhận nếu không dấu. Xem trường search_terms trong tệp JSON. Không chèn từ vào dữ liệu chuẩn, không ánh xạ sẵn câu hỏi sang mã.",
        "3. Nhãn chung 'loại khác' cần tiền tố để duyệt. Cụm phủ định như unbleached hoặc mô tả 'Other' vẫn có thể làm hai câu về giấy kraft trả thứ hạng như nhau. Truy vấn nhiều từ kèm số cần ít nhất hai từ khớp đủ mạnh. Ví dụ USB-C charger 65W được để trống vì riêng từ chargers chỉ dẫn đến dòng nêu trên 100 kVA. Bộ tìm kiếm chưa kiểm tra tương thích các ngưỡng kỹ thuật. Kết quả dựa trên từ vựng song ngữ, chưa thử mô hình vector hoặc hybrid.",
        "",
        "## Chạy tại thư mục dự án",
        "",
        "~~~sh",
        'python scripts/retrieval.py "ắc quy khởi động axit chì 12V"',
        'python scripts/retrieval.py --prefix 0101 "loại khác"',
        'python scripts/retrieval.py --baseline "mật ong tự nhiên"',
        "python scripts/retrieval.py --language en 0101.21.00",
        "~~~",
    ]
    (REP / "retrieval_readiness.md").write_text("\n".join(output) + "\n", encoding="utf8")


def evaluate(lines):
    rows = read(FIXTURE)
    diag = samples(lines)
    flat = FlatBM25(lines)
    for row in rows:
        row["baseline_top5"] = flat.search(row["query"], 5)
        row["baseline_top3"] = row["baseline_top5"][:3]
    measure(flat, diag, "baseline_rank")
    del flat
    index = Index(lines)
    assert all(
        index.search(r[field]) == [r["hs_code"]]
        for r in lines
        for field in ("hs_code", "hs_code_formatted")
    )
    assert index.search("480429") == ["48042910", "48042990"]
    for row in rows:
        query = row["query"]
        row["top5"] = index.search(query, 5)
        row["top3"] = row["top5"][:3]
        row["search_terms"] = index.expand(query) if not query[0].isdigit() else []
    measure(index, diag, "rank")
    write(REP / "synthetic_queries.json", rows)
    csvw(REP / "self_retrieval.csv", diag)
    report(lines, diag, rows)


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("query", nargs="*")
    ap.add_argument("--language", choices=["vi", "en"], default="vi")
    ap.add_argument("--limit", type=int, default=10)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--prefix", default="")
    mode.add_argument("--baseline", action="store_true")
    args = ap.parse_args()
    lines = load(OUT / "hs_codes.parquet")
    if not args.query:
        if args.prefix or args.baseline:
            ap.error("Supply a query or code with --prefix or --baseline")
        evaluate(lines)
        return
    if args.limit < 1:
        ap.error("Use a positive limit")
    index = FlatBM25(lines) if args.baseline else Index(lines)
    try:
        hits = index.search(
            " ".join(args.query), args.limit, **({} if args.baseline else {"prefix": args.prefix})
        )
    except ValueError as err:
        ap.error(str(err))
    if not hits:
        print("Không có ứng viên. Kiểm tra từ khóa hoặc bổ sung tiền tố cho nhãn chung.")
        return
    for code in hits:
        row = index.rows[code]
        print(
            code, row["full_description_" + args.language], f"[{row['pdf_id']} p.{row['pdf_page']}]"
        )


if __name__ == "__main__":
    run()
