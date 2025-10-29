# scraper/scraper.py
import os
import time
import warnings
import requests
from bs4 import BeautifulSoup

import config

warnings.filterwarnings("ignore")

USER_AGENT  = getattr(config, "USER_AGENT", "EVA-Scraper/1.1 (+offline; edu)")
HEADERS     = {"User-Agent": USER_AGENT}
START_URL   = getattr(config, "SCRAPER_START_URL", "https://tuyensinh.dlu.edu.vn/")
TIMEOUT     = getattr(config, "REQUEST_TIMEOUT", 25)
CRAWL_DELAY = getattr(config, "CRAWL_DELAY", 0.7)
MAX_PAGES   = getattr(config, "MAX_PAGES", 30)
OUT_TXT     = getattr(config, "DATA_FILE_PATH", "data/DLU_TUYENSINH_DATA.txt")

def _ensure_dirs():
    os.makedirs(os.path.dirname(OUT_TXT), exist_ok=True)

def _clean_text(s: str) -> str:
    s = " ".join(s.split())
    return s.strip()

def run_scraper() -> str:
    """
    Cào nhanh dạng HTML (an toàn). Nếu muốn nâng cấp OCR PDF/Ảnh
    thì bổ sung sau; ở đây mình ưu tiên hoạt động ổn định.
    """
    _ensure_dirs()
    seen = set()
    todo = [START_URL]
    texts = []
    pages = 0

    session = requests.Session()
    session.headers.update(HEADERS)

    while todo and pages < MAX_PAGES:
        url = todo.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            r = session.get(url, timeout=TIMEOUT, verify=True)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            # gom text chính
            main = soup.find("main") or soup.find("body") or soup
            txt = _clean_text(main.get_text(separator=" "))
            if len(txt) > 200:
                texts.append(f"# URL: {url}\n{txt}\n")
            # duyệt link nội bộ
            for a in soup.select("a[href]"):
                href = a["href"].strip()
                if href.startswith("/"):
                    href = START_URL.rstrip("/") + href
                if href.startswith(START_URL) and ("#" not in href):
                    if href not in seen:
                        todo.append(href)
            pages += 1
            time.sleep(CRAWL_DELAY)
        except Exception:
            continue

    # nếu rỗng, fallback nội dung mẫu để bot còn trả lời
    if not texts and os.path.exists(OUT_TXT):
        return OUT_TXT
    if not texts:
        texts = [(
            "Hotline: 02633 555 000\n"
            "Email: tuyensinhdlu@dlu.edu.vn\n"
            "Website: https://tuyensinh.dlu.edu.vn\n"
            "Địa chỉ: 01 Phù Đổng Thiên Vương, P.8, TP. Đà Lạt, Lâm Đồng.\n"
            "Ghi chú: Đây là dữ liệu mẫu khi không thể cào trang."
        )]

    with open(OUT_TXT, "w", encoding="utf-8") as f:
        f.write("\n\n".join(texts))
    return OUT_TXT
