# tools/ingest_pdfs.py
# -*- coding: utf-8 -*-
from __future__ import annotations

# Giới hạn ảnh PDF render để tránh crash vì ảnh khổng lồ
from PIL import Image
Image.MAX_IMAGE_PIXELS = 50_000_000  # 50MP

import time
import json
import warnings
from pathlib import Path
from typing import Dict, Any, List

# PDF -> images (cần poppler)
from pdf2image import convert_from_path

# OCR
import pytesseract

# Fallback đọc text có sẵn trong PDF (nếu có)
from pdfminer.high_level import extract_text

# Cấu hình riêng
import config as cfg

# <<< THÊM 2 DÒNG NÀY >>>
from tools.tess import ensure_tesseract
ensure_tesseract()
# <<<

# Giảm log lặt vặt
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)


def _ocr_image(im: Image.Image, psm: int = 6) -> str:
    """OCR một ảnh PIL Image bằng Tesseract."""
    txt = pytesseract.image_to_string(
        im,
        lang=cfg.OCR_LANGS,
        config=f"--psm {psm}"
    )
    return txt or ""


def _ocr_pdf(pdf_path: Path) -> str:
    """OCR toàn bộ PDF (trả về text)"""
    pages: List[Image.Image] = convert_from_path(
        str(pdf_path),
        dpi=getattr(cfg, "PDF_OCR_DPI", 150),
        poppler_path=getattr(cfg, "POPLER_BIN", None) or getattr(cfg, "POPLER_BIN", None) or getattr(cfg, "POPLER_BIN", None)  # phòng case viết POPPLER_BIN/POPLER_BIN
            or getattr(cfg, "POPPER_BIN", None)
            or getattr(cfg, "POPLER_BIN", None)
            or getattr(cfg, "POPLER_BIN", None)
    )
    # convert_from_path của bản Windows là tham số `poppler_path=...`
    # ở các bản cũ có thể là `poppler_path` hoặc `poppler_path` (đã chuẩn là poppler_path)

    chunks: List[str] = []
    for im in pages:
        # ép RGB để tránh lỗi
        if im.mode != "RGB":
            im = im.convert("RGB")
        chunks.append(_ocr_image(im, psm=6))
    return "\n".join(chunks)


def extract_with_ocr(pdf_path: Path, force_ocr: bool = False) -> str:
    """
    - Nếu force_ocr=False: thử dùng pdfminer đọc text sẵn có trong PDF.
      Nếu text đủ dài (>= PDF_TEXT_MIN_CHARS), dùng luôn.
      Ngược lại fallback qua OCR.
    - Nếu force_ocr=True: bỏ qua pdfminer, dùng OCR luôn.
    """
    if not force_ocr:
        try:
            raw = extract_text(str(pdf_path)) or ""
            if len(raw.strip()) >= getattr(cfg, "PDF_TEXT_MIN_CHARS", 1000):
                return raw
        except Exception:
            pass  # fallback OCR

    # OCR
    return _ocr_pdf(pdf_path)


def _summarize(text: str) -> Dict[str, Any]:
    """Tạo metadata đơn giản cho text PDF."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return {
        "rows": len(lines)
    }


def ingest_one(pdf: str | Path, force_ocr_only: bool = False) -> Dict[str, Any]:
    """Ingest 1 PDF -> trả về JSON nhỏ báo cáo."""
    st = time.time()
    pdf_path = Path(pdf)

    try:
        text = extract_with_ocr(pdf_path, force_ocr=force_ocr_only)
        meta = _summarize(text)
        return {
            "status": "ok",
            "file": pdf_path.name,
            **meta,
            "elapsed": round(time.time() - st, 2),
        }
    except Exception as e:
        return {
            "status": "error",
            "file": pdf_path.name,
            "error": repr(e),
            "elapsed": round(time.time() - st, 2),
        }


def ingest_all() -> Dict[str, Any]:
    """Ingest toàn bộ PDF trong data/pdfs"""
    st = time.time()
    dir_ = Path("data/pdfs")
    pdfs = sorted([p for p in dir_.glob("*.pdf")])

    ok, rows = 0, 0
    errors: List[str] = []
    for p in pdfs:
        res = ingest_one(p)
        if res["status"] == "ok":
            ok += 1
            rows += res.get("rows", 0)
        else:
            errors.append(f"{p.name}: {res.get('error')}")

    return {
        "status": "ok" if not errors else ("partial" if ok else "error"),
        "dir": str(dir_),
        "files": len(pdfs),
        "ok": ok,
        "rows": rows,
        "elapsed": round(time.time() - st, 2),
        "errors": errors,
    }


# ------------- CLI -------------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--one", type=str, help="Đường dẫn 1 file PDF để ingest")
    p.add_argument("--ocr-only", action="store_true", help="Bắt buộc OCR, bỏ qua text sẵn trong PDF")
    args = p.parse_args()

    if args.one:
        res = ingest_one(args.one, force_ocr_only=args.ocr_only)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        res = ingest_all()
        print(json.dumps(res, ensure_ascii=False, indent=2))
