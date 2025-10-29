# tools/tess.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import pathlib
import pytesseract
import config as cfg


def ensure_tesseract() -> None:
    """
    Cấu hình đường dẫn Tesseract exe + thư mục tessdata cho pytesseract.
    Gọi hàm này TRƯỚC khi dùng pytesseract.image_to_string(...).
    """
    pytesseract.pytesseract.tesseract_cmd = cfg.TESSERACT_CMD
    os.environ["TESSDATA_PREFIX"] = cfg.TESSDATA_PREFIX


def check_ready(verbose: bool = True) -> None:
    """
    In thông tin kiểm tra nhanh Tesseract (tùy chọn).
    """
    ensure_tesseract()
    if verbose:
        exe = pathlib.Path(cfg.TESSERACT_CMD)
        print("Exe exists:", exe.exists(), "-", exe)
        try:
            print("Version:", pytesseract.get_tesseract_version())
        except Exception as e:
            print("Version: ERROR ->", e)
        try:
            print("Langs:", pytesseract.get_languages(config=""))
        except Exception as e:
            print("Langs: ERROR ->", e)
