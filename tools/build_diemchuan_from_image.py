# tools/build_diemchuan_from_image.py
# -*- coding: utf-8 -*-

from __future__ import annotations
import os
from pathlib import Path
import re
import sys
import json
import argparse

import cv2 as cv
import numpy as np
import pandas as pd
from PIL import Image
import pytesseract

# ==== TESSERACT – ép chỉ đường dẫn tại runtime (khỏi lệ thuộc PATH) ====
# Sửa đúng 2 dòng dưới theo máy bạn nếu khác:
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA_DIR  = str(Path(__file__).resolve().parents[1] / "tessdata")

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
os.environ["TESSDATA_PREFIX"] = TESSDATA_DIR

# Kiểm tra nhanh (nếu lỗi thì dừng hẳn, in rõ lý do)
try:
    _ver = pytesseract.get_tesseract_version()
    _langs = pytesseract.get_languages(config="")
except Exception as e:
    print("[FATAL] Tesseract không chạy được. Kiểm tra TESSERACT_CMD/TESSDATA_DIR.")
    print("  TESSERACT_CMD =", TESSERACT_CMD)
    print("  TESSDATA_DIR  =", TESSDATA_DIR)
    raise

# ==== OCR helper ====
def ocr_cell(gray: np.ndarray, x: int, y: int, w: int, h: int, psm=6) -> str:
    crop = gray[y:y+h, x:x+w]
    # tiền xử lý nhẹ: threshold cho sắc nét, tránh noise
    crop = cv.threshold(crop, 0, 255, cv.THRESH_BINARY + cv.THRESH_OTSU)[1]
    cfg = f'--psm {psm} -l vie+eng'
    txt = pytesseract.image_to_string(crop, config=cfg)
    txt = txt.strip()
    # normalize 1 số ký hiệu số thập phân
    txt = txt.replace(',', '.')
    return re.sub(r'\s+', ' ', txt)

# ==== Tách hàng/ô đơn giản dựa theo poster (ổn định layout) ====
def detect_rows(gray: np.ndarray) -> list[tuple[int,int,int,int]]:
    # Poster có lưới rõ: ta dùng morphological để gom các dòng ngang
    bw = cv.threshold(gray, 0, 255, cv.THRESH_BINARY_INV + cv.THRESH_OTSU)[1]
    kernel = cv.getStructuringElement(cv.MORPH_RECT, (gray.shape[1]//60, 3))
    horiz = cv.morphologyEx(bw, cv.MORPH_OPEN, kernel, iterations=1)
    # Tìm contour và lọc theo chiều cao hợp lý
    cnts, _ = cv.findContours(horiz, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    boxes = [cv.boundingRect(c) for c in cnts]
    boxes = sorted(boxes, key=lambda b: b[1])  # sort theo Y
    # nới cao mỗi ô để chứa text (thay vì chỉ đúng đường kẻ)
    rows = []
    for x,y,w,h in boxes:
        if h < 8:  # đường kẻ mảnh
            y0 = max(0, y-14)
            h0 = min(gray.shape[0]-y0, h+28)
            rows.append((0, y0, gray.shape[1], h0))
    # loại trùng gần nhau
    merged = []
    for r in rows:
        if not merged or r[1] - merged[-1][1] > 12:
            merged.append(r)
    return merged

def fixed_columns(img_w: int) -> list[tuple[int,int]]:
    """
    Cột chuẩn hóa theo tỷ lệ x của poster DLU 2025
    (Bạn có thể tinh chỉnh nếu poster khác chút ít).
    """
    # các tỷ lệ (trái->phải) ước lượng: TT | Mã | Tên ngành | THPT | Học bạ | ĐGNL | ĐGTD
    ratios = [0.03, 0.09, 0.19, 0.70, 0.78, 0.86, 0.94, 0.99]
    xs = [int(r*img_w) for r in ratios]
    cols = [(xs[i], xs[i+1]-xs[i]) for i in range(len(xs)-1)]
    # Trả về danh sách (x, w), y & h sẽ lấy theo từng hàng
    return cols

def parse_rows(rows, gray: np.ndarray) -> pd.DataFrame:
    h, w = gray.shape[:2]
    cols = fixed_columns(w)
    header = ["tt","ma_nganh","ten_nganh",
              "diem_thpt","diem_hocba","diem_dgnl","diem_dgtd"]
    out = []
    for (x0, y, W, H) in rows:
        # Bỏ vùng header (chữ to, nhiều dòng) theo heuristic
        if y < h*0.15: 
            continue
        cells = []
        for (cx, cw) in cols:
            txt = ocr_cell(gray, cx, y, cw, H, psm=6)
            cells.append(txt)
        # bỏ hàng rỗng
        if any(cells):
            # Chuẩn hóa số
            def fixnum(s):
                s = s.strip()
                m = re.search(r'\d+(\.\d+)?', s)
                return float(m.group()) if m else None
            row = {
                "tt": cells[0],
                "ma_nganh": cells[1],
                "ten_nganh": cells[2],
                "diem_thpt": fixnum(cells[3]),
                "diem_hocba": fixnum(cells[4]),
                "diem_dgnl": fixnum(cells[5]),
                "diem_dgtd": fixnum(cells[6]),
            }
            out.append(row)
    df = pd.DataFrame(out, columns=header)
    # lọc các dòng tt không hợp lệ
    df = df[df["ma_nganh"].notna() & df["ma_nganh"].astype(str).str.contains(r"\d")]
    return df

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image_path", type=str, help="Poster ảnh (JPG/PNG)")
    ap.add_argument("--csv", default="data/diem_chuan_2025.csv")
    ap.add_argument("--json", default="data/diem_chuan_2025.json")
    args = ap.parse_args()

    img_path = Path(args.image_path)
    if not img_path.exists():
        print(f"File not found: {img_path}")
        sys.exit(1)

    # đọc ảnh
    img = cv.imread(str(img_path))
    if img is None:
        print("Không đọc được ảnh. Kiểm tra định dạng/đường dẫn.")
        sys.exit(2)
    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)

    rows = detect_rows(gray)
    if not rows:
        print("Không bắt được dòng nào — cần tinh chỉnh morph.")
    df = parse_rows(rows, gray)

    # lưu
    csv_path = Path(args.csv)
    json_path = Path(args.json)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(csv_path, index=False, encoding="utf-8")
    df.to_json(json_path, force_ascii=False, orient="records", indent=2)

    print({
        "status": "ok",
        "rows": int(df.shape[0]),
        "csv": str(csv_path).replace("\\","/"),
        "json": str(json_path).replace("\\","/"),
    })

if __name__ == "__main__":
    main()
