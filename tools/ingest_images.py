# tools/ingest_images.py
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, Any, List

import pytesseract
from PIL import Image

import config as cfg
from tools.tess import ensure_tesseract
ensure_tesseract()

# Nếu bạn có hàm build đặc thù cho bảng điểm chuẩn, import ở đây:
# (giữ đúng tên file/hàm bạn đã có)
try:
    from tools.build_diemchuan_from_image import build_one as build_from_image
except Exception:
    build_from_image = None


def ocr_image_generic(img_path: Path) -> Dict[str, Any]:
    """OCR ảnh chung (khi không có builder đặc thù)."""
    im = Image.open(img_path)
    if im.mode != "RGB":
        im = im.convert("RGB")
    text = pytesseract.image_to_string(im, lang=cfg.OCR_LANGS, config="--psm 6")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return {
        "status": "ok",
        "file": img_path.name,
        "rows": len(lines),
        "text": text
    }


def ingest_one(img: str | Path) -> Dict[str, Any]:
    """Ingest 1 ảnh -> OCR hoặc build theo logic đặc thù (nếu có)."""
    st = time.time()
    p = Path(img)
    try:
        if build_from_image is not None:
            res = build_from_image(str(p))
            # đảm bảo có time
            res["elapsed"] = round(time.time() - st, 2)
            res.setdefault("file", p.name)
            res.setdefault("status", "ok")
            return res
        else:
            res = ocr_image_generic(p)
            res["elapsed"] = round(time.time() - st, 2)
            return res
    except Exception as e:
        return {
            "status": "error",
            "file": p.name,
            "error": repr(e),
            "elapsed": round(time.time() - st, 2),
        }


def ingest_all() -> Dict[str, Any]:
    st = time.time()
    dir_ = Path("data/images")
    imgs = sorted([*dir_.glob("*.png"), *dir_.glob("*.jpg"), *dir_.glob("*.jpeg")])

    ok, rows = 0, 0
    errors: List[str] = []
    for p in imgs:
        res = ingest_one(p)
        if res["status"] == "ok":
            ok += 1
            rows += res.get("rows", 0)
        else:
            errors.append(f"{p.name}: {res.get('error')}")

    return {
        "status": "ok" if not errors else ("partial" if ok else "error"),
        "dir": str(dir_),
        "files": len(imgs),
        "ok": ok,
        "rows": rows,
        "elapsed": round(time.time() - st, 2),
        "errors": errors,
    }


# ------------- CLI -------------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--one", type=str, help="Đường dẫn 1 file ảnh để ingest")
    args = p.parse_args()

    if args.one:
        print(json.dumps(ingest_one(args.one), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(ingest_all(), ensure_ascii=False, indent=2))
