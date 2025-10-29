# -*- coding: utf-8 -*-
from pathlib import Path

# ====== LM Studio ======
# Chạy LM Studio server ở cổng 1234 (OpenAI-compatible)
LM_STUDIO_API_URL = "http://127.0.0.1:1234/v1/chat/completions"
LM_MODEL = "llama-3.2-3b-instruct"  # tên model trong LM Studio

# ====== Đường dẫn dữ liệu ======
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CSV_DIEMCHUAN = DATA_DIR / "diem_chuan_2025.csv"

# ====== Thông tin tĩnh của trường (sửa ở đây nếu cần) ======
DLU_ADDRESS = "01 Phù Đổng Thiên Vương, Đà Lạt, Lâm Đồng"
DLU_HOTLINE = "0263 3822 111"              # bạn có thể sửa đúng số của trường
DLU_WEBSITE = "https://tuyensinh.dlu.edu.vn/"

# ====== Học phí ======
TUITION_PER_CREDIT = 525_000
SEMESTER_CREDITS_MIN = 19
SEMESTER_CREDITS_MAX = 21

# ====== Tiện ích ======
def vnd(x: int) -> str:
    return f"{x:,}".replace(",", ".") + " VND"
