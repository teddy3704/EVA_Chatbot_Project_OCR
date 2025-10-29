# tools/diemchuan_from_csv.py
from __future__ import annotations
import csv, json, argparse
from pathlib import Path

def load_csv(path: str) -> list[dict]:
    items = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            items.append({k: (row.get(k, "") or "").strip() for k in reader.fieldnames})
    return items

def to_qa_records(rows: list[dict]) -> list[dict]:
    """
    Chuyển từng dòng CSV thành 1 'mẩu tri thức' (question-answer) rõ ràng,
    để RAG trả lời tốt khi hỏi: điểm chuẩn ngành X? phương thức Y?
    """
    recs = []
    for r in rows:
        ma = r.get("ma_nganh","")
        ten = r.get("ten_nganh","")
        hb  = r.get("diem_hoc_ba","")
        tn  = r.get("diem_tot_nghiep","")
        nl  = r.get("diem_dgnl","")
        ct  = r.get("chi_tieu","")
        gh  = r.get("ghi_chu","")

        # 1 record tổng hợp
        q1 = f"Điểm chuẩn 2025 ngành {ten or ma} là bao nhiêu?"
        ans_parts = []
        if hb: ans_parts.append(f"Học bạ: {hb}")
        if tn: ans_parts.append(f"Tốt nghiệp THPT: {tn}")
        if nl: ans_parts.append(f"Đánh giá năng lực: {nl}")
        if ct: ans_parts.append(f"Chỉ tiêu: {ct}")
        if gh: ans_parts.append(f"Ghi chú: {gh}")
        a1 = f"Ngành {ten or ma} – " + "; ".join(ans_parts) if ans_parts else f"Ngành {ten or ma}: chưa có số liệu."

        recs.append({
            "source": "Điểm chuẩn 2025 (CSV)",
            "major_code": ma,
            "major_name": ten,
            "question": q1,
            "answer": a1
        })

        # 3 record chi tiết theo từng phương thức (giúp retrieval bám sát câu hỏi hẹp)
        if hb:
            recs.append({
                "source": "Điểm chuẩn 2025 (CSV)",
                "major_code": ma,
                "major_name": ten,
                "question": f"Điểm chuẩn 2025 ngành {ten or ma} theo học bạ là bao nhiêu?",
                "answer": f"Ngành {ten or ma} – học bạ: {hb}" + (f". Ghi chú: {gh}" if gh else "")
            })
        if tn:
            recs.append({
                "source": "Điểm chuẩn 2025 (CSV)",
                "major_code": ma,
                "major_name": ten,
                "question": f"Điểm chuẩn 2025 ngành {ten or ma} theo điểm thi tốt nghiệp THPT?",
                "answer": f"Ngành {ten or ma} – tốt nghiệp THPT: {tn}" + (f". Ghi chú: {gh}" if gh else "")
            })
        if nl:
            recs.append({
                "source": "Điểm chuẩn 2025 (CSV)",
                "major_code": ma,
                "major_name": ten,
                "question": f"Điểm chuẩn 2025 ngành {ten or ma} theo Đánh giá năng lực?",
                "answer": f"Ngành {ten or ma} – ĐGNL: {nl}" + (f". Ghi chú: {gh}" if gh else "")
            })
    return recs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=str, default="data/diem_chuan_2025_template.csv", help="Đường dẫn CSV đã điền")
    ap.add_argument("--out", type=str, default="data/01_diem_chuan_trung_tuyen_2025.json", help="File JSON đầu ra")
    args = ap.parse_args()

    rows = load_csv(args.csv)
    recs = to_qa_records(rows)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(recs, f, ensure_ascii=False, indent=2)
    print(json.dumps({"status":"ok", "items": len(recs), "out": str(out)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
