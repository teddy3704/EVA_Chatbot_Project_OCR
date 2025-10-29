from __future__ import annotations
import unicodedata, re
from pathlib import Path
from charset_normalizer import from_bytes
from ftfy import fix_text
import config

SRC = Path(config.DATA_FILE_PATH)
BAK = SRC.with_suffix(SRC.suffix + ".bak")

REPLACERS = {
    "\u00A0": " ",
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'", "\u2019": "'",
    "\u201C": '"', "\u201D": '"',
    "\ufeff": "",
}

def normalize_vi(s: str) -> str:
    s = fix_text(s)
    for bad, good in REPLACERS.items():
        s = s.replace(bad, good)
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s.strip()) + "\n"
    return s

def fix_corpus(src: Path = SRC) -> dict:
    if not src.exists():
        return {"status":"error","error":f"Không thấy file: {src}"}
    raw = src.read_bytes()
    enc_guess = from_bytes(raw).best()
    enc = enc_guess.encoding if enc_guess else "utf-8"
    text = raw.decode(enc, errors="replace")
    fixed = normalize_vi(text)
    BAK.write_text(text, encoding="utf-8", errors="ignore")
    src.write_text(fixed, encoding="utf-8-sig")
    return {"status":"ok","encoding_detected":enc,"bytes":len(raw),"file":str(src),"backup":str(BAK)}

if __name__ == "__main__":
    print(fix_corpus())
