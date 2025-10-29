from __future__ import annotations
import os
import re
import unicodedata
from typing import Dict, List, Optional

import pandas as pd

# Đường dẫn CSV (UTF-8 / UTF-8-SIG)
CSV_PATH = os.getenv("DIEMCHUAN_CSV", "data/diem_chuan_2025.csv")


# ---------------------------
# Helper
# ---------------------------
def _normalize(s: str) -> str:
    """Bỏ dấu + thường hoá + loại ký tự thừa để so khớp."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _load_raw_csv(path: str) -> pd.DataFrame:
    """
    Đọc CSV với khả năng chịu BOM.
    Chấp nhận cột: stt, ma_nganh, ten_nganh, diem_thpt, diem_hocba, diem_dgnl
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"CSV not found: {path}")

    # thử utf-8-sig trước để tránh BOM
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="utf-8")

    # Chuẩn hoá tên cột
    rename_map = {
        "ma nganh": "ma_nganh",
        "ten nganh": "ten_nganh",
        "diem thpt": "diem_thpt",
        "diem_hoc_ba": "diem_hocba",
        "diem hoc ba": "diem_hocba",
        "diem hocba": "diem_hocba",
        "diem_dgnl": "diem_dgnl",
        "dgnl": "diem_dgnl",
        "chi_tieu": "chi_tieu",
        "diem_tot_nghiep": "diem_thpt",
        "diem_dgnl_qg": "diem_dgnl",
    }
    new_cols = {}
    for c in df.columns:
        c_norm = _normalize(str(c)).replace(" ", "_")
        new_cols[c] = rename_map.get(c_norm, c_norm)
    df = df.rename(columns=new_cols)

    # ép kiểu số cho các cột điểm
    for col in ["diem_thpt", "diem_hocba", "diem_dgnl", "chi_tieu"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Nếu không có diem_dgnl nhưng có chi_tieu, và giá trị toàn >= 500 (đúng pattern bạn cho),
    # ta xem như cột chi_tieu chính là diem_dgnl.
    if "diem_dgnl" not in df.columns and "chi_tieu" in df.columns:
        non_na = df["chi_tieu"].dropna()
        if len(non_na) > 0 and (non_na.ge(500).mean() > 0.7):
            df["diem_dgnl"] = df["chi_tieu"]
    return df


def load_csv() -> pd.DataFrame:
    df = _load_raw_csv(CSV_PATH)

    # Bổ sung cột chuẩn hoá tên ngành để tìm kiếm
    if "ten_nganh" not in df.columns:
        raise ValueError("CSV cần có cột 'ten_nganh'.")

    df["ten_nganh_norm"] = df["ten_nganh"].astype(str).map(_normalize)

    # Một số alias thường gặp
    alias = {
        "cntt": "cong nghe thong tin",
        "cong nghe tt": "cong nghe thong tin",
        "it": "cong nghe thong tin",
        "ketoan": "ke toan",
        "qtkd": "quan tri kinh doanh",
        "luat hinh su": "luat hinh su va to tung hinh su",
        "hoa duoc": "hoa duoc",
        "toan tin": "toan hoc toan tin hoc",
    }
    df["_alias"] = df["ten_nganh_norm"].map(lambda s: [s])
    # không cần lưu alias trong df, ta sẽ dùng ở bước tìm kiếm

    return df


# ---------------------------
# API công khai
# ---------------------------
def list_available_majors() -> List[str]:
    df = load_csv()
    return df["ten_nganh"].astype(str).tolist()


def _best_match(df: pd.DataFrame, q_norm: str) -> Optional[pd.Series]:
    """
    Tìm ngành theo chiến lược:
    - Thử chứa nguyên văn (substring) trên cột ten_nganh_norm
    - Nếu không có, thử alias phổ biến
    - Nếu vẫn không, split q_norm thành n-gram (2~5 từ) rồi tìm chuỗi dài nhất khớp
    """
    if not q_norm:
        return None

    # 1) khớp trực tiếp
    hits = df[df["ten_nganh_norm"].str.contains(q_norm, na=False)]
    if len(hits) == 1:
        return hits.iloc[0]
    elif len(hits) > 1:
        # Lấy ngành có tên dài nhất (thường đặc trưng hơn)
        hits = hits.assign(_len=hits["ten_nganh_norm"].str.len())
        return hits.sort_values("_len", ascending=False).iloc[0]

    # 2) alias đơn giản
    alias_map = {
        "cntt": "cong nghe thong tin",
        "cong nghe tt": "cong nghe thong tin",
        "it": "cong nghe thong tin",
        "ketoan": "ke toan",
        "qtkd": "quan tri kinh doanh",
        "hoa duoc": "hoa duoc",
        "toan tin": "toan hoc toan tin hoc",
        "luat hinh su": "luat hinh su va to tung hinh su",
    }
    for key, repl in alias_map.items():
        if key in q_norm:
            hits = df[df["ten_nganh_norm"].str.contains(repl, na=False)]
            if len(hits):
                hits = hits.assign(_len=hits["ten_nganh_norm"].str.len())
                return hits.sort_values("_len", ascending=False).iloc[0]

    # 3) n-gram lùi dần
    parts = q_norm.split()
    for n in range(min(5, len(parts)), 1, -1):
        for i in range(0, len(parts) - n + 1):
            sub = " ".join(parts[i : i + n])
            hits = df[df["ten_nganh_norm"].str.contains(sub, na=False)]
            if len(hits) == 1:
                return hits.iloc[0]
            elif len(hits) > 1:
                hits = hits.assign(_len=hits["ten_nganh_norm"].str.len())
                return hits.sort_values("_len", ascending=False).iloc[0]

    return None


def find_major_row(query: str) -> Optional[Dict]:
    """
    Nhận câu hỏi tiếng Việt, tìm ngành phù hợp nhất trong CSV.
    Trả về dict gồm: stt, ma_nganh, ten_nganh, diem_thpt, diem_hocba, diem_dgnl, ten_nganh_norm
    """
    df = load_csv()

    # Bóc bớt cụm “điểm chuẩn”, “điểm xét tuyển”,… để còn lại tên ngành
    q = str(query or "")
    q_norm = _normalize(q)
    for t in [
        "diem chuan",
        "diem xet tuyen",
        "nganh",
        "nganh hoc",
        "nganh nay",
        "diem",
    ]:
        q_norm = q_norm.replace(t, " ")
    q_norm = re.sub(r"\s+", " ", q_norm).strip()

    # Nếu sau khi bóc không còn gì, dùng toàn câu
    if not q_norm:
        q_norm = _normalize(q)

    hit = _best_match(df, q_norm)
    if hit is None:
        return None

    cols = ["stt", "ma_nganh", "ten_nganh", "diem_thpt", "diem_hocba", "diem_dgnl", "ten_nganh_norm"]
    out = {}
    for c in cols:
        if c in hit:
            val = hit[c]
            # ép float -> số/float đẹp
            if pd.notna(val):
                if isinstance(val, float) and float(val).is_integer():
                    val = int(val)
            else:
                val = None
            out[c] = val
    return out
