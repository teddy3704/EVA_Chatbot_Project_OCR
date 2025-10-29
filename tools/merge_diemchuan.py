from __future__ import annotations
from pathlib import Path
import json, unicodedata

import config

def _nfc(s:str)->str:
    return unicodedata.normalize("NFC", s)

def merge_from_json() -> dict:
    j = Path("data/01_diem_chuan_trung_tuyen_2025.json")
    out = Path(config.DATA_FILE_PATH)
    if not j.exists():
        return {"status":"error","error":"Không thấy JSON điểm chuẩn 2025"}
    rows = json.loads(j.read_text(encoding="utf-8")).get("rows", [])
    if not rows:
        return {"status":"error","error":"JSON rỗng hoặc không có 'rows'"}

    block = ["### ĐIỂM CHUẨN TRÚNG TUYỂN 2025", ""]
    for r in rows:
        thpt  = "—" if r.get("diem_thpt")  is None else f"{r['diem_thpt']:.2f}"
        hocba = "—" if r.get("diem_hocba") is None else f"{r['diem_hocba']:.2f}"
        block.append(f"- {r['nganh']}: THPT {thpt} | Học bạ {hocba}")
    block.append("")
    text = "\n".join(block)

    prev = ""
    if out.exists():
        prev = out.read_text(encoding="utf-8", errors="ignore")
    out.write_text(prev + ("\n" if prev and not prev.endswith("\n") else "") + _nfc(text) + "\n", encoding="utf-8-sig")
    return {"status":"ok","appended_rows":len(rows),"file":str(out)}

if __name__ == "__main__":
    print(merge_from_json())
