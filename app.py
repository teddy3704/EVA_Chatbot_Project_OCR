from __future__ import annotations
import os
import json
import time
import traceback
from typing import Generator, Optional

from flask import Flask, request, jsonify, Response, render_template
import requests

# CSV lookup
from core.diemchuan_lookup import (
    find_major_row,
    list_available_majors,
)

# =========================
# Cấu hình mặc định
# =========================
LM_STUDIO_API_URL = os.getenv(
    "LM_STUDIO_API_URL", "http://127.0.0.1:1234/v1/chat/completions"
)
LM_MODEL = os.getenv("LM_MODEL", "llama-3.2-3b-instruct")

# Thông tin nhà trường (rule cứng – theo yêu cầu của bạn)
HOTLINE = "02633 822 246"
ADDRESS = "01 Phù Đổng Thiên Vương,phường Lâm Viên, Đà Lạt, Lâm Đồng"
WEBSITE = "https://tuyensinh.dlu.edu.vn/"
TUITION_PER_CREDIT = 470_000  # VND
TUITION_CREDITS_MIN = 18
TUITION_CREDITS_MAX = 22

# =========================
# Flask app
# =========================
app = Flask(__name__)


# -------------------------
# Trang giao diện
# -------------------------
@app.route("/")
def index():
    return render_template("index.html")


# -------------------------
# Health check cho UI
# -------------------------
@app.route("/healthz")
def healthz():
    return jsonify(
        {
            "lm": LM_MODEL,
            "api": LM_STUDIO_API_URL,
            "ok": True,
        }
    )


# -------------------------
# Logic trả lời theo rule cứng
# -------------------------
def _normalize(s: str) -> str:
    import re
    import unicodedata

    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def answer_from_rules(q: str) -> Optional[str]:
    nq = _normalize(q)
    if "hotline" in nq or "điện thoại" in q.lower():
        return HOTLINE
    if "website" in nq or "trang web" in nq or "web" in nq:
        return WEBSITE
    if "địa chỉ" in nq or "dia chi" in nq or "address" in nq:
        return ADDRESS
    if "học phí" in nq or "hoc phi" in nq or "học phi" in nq:
        lo = TUITION_CREDITS_MIN * TUITION_PER_CREDIT
        hi = TUITION_CREDITS_MAX * TUITION_PER_CREDIT
        return (
            f"Học phí dự kiến mỗi học kỳ: {TUITION_CREDITS_MIN}-{TUITION_CREDITS_MAX} tín chỉ, "
            f"1 tín chỉ = {TUITION_PER_CREDIT:,.0f} VND → khoảng {lo:,.0f} – {hi:,.0f} VND/kỳ."
        )
    return None


# -------------------------
# Logic trả lời theo CSV
# -------------------------
def answer_from_csv(q: str) -> Optional[str]:
    """
    Nếu câu hỏi có chứa 'điểm chuẩn/điểm xét tuyển' + tên ngành → tìm trong CSV
    """
    nq = _normalize(q)
    if ("diem chuan" not in nq) and ("diem xet tuyen" not in nq) and ("điểm chuẩn" not in q):
        # vẫn cố tìm nếu khớp ngành trực tiếp
        pass

    row = find_major_row(q)
    if not row:
        return None

    def fmt(x):
        # đẹp số thập phân nếu là float
        try:
            if x is None:
                return "—"
            if isinstance(x, (int,)):
                return str(x)
            v = float(x)
            if v.is_integer():
                return f"{int(v)}"
            return f"{v:.2f}"
        except Exception:
            return str(x)

    ten = row.get("ten_nganh") or row.get("ten_nganh_norm") or "ngành"
    thpt = row.get("diem_thpt")
    hb = row.get("diem_hocba")
    dgnl = row.get("diem_dgnl")

    parts = [f"**{ten}** — điểm dự kiến 2025:"]
    if thpt is not None:
        parts.append(f"- THPT: {fmt(thpt)}")
    if hb is not None:
        parts.append(f"- Học bạ: {fmt(hb)}")
    if dgnl is not None:
        parts.append(f"- ĐGNL: {fmt(dgnl)}")

    return "\n".join(parts)


# -------------------------
# Gọi LM Studio (stream)
# -------------------------
def lmstudio_stream(prompt: str) -> Generator[bytes, None, None]:
    """
    Forward stream từ LM Studio -> client (bytes).
    """
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": LM_MODEL,
        "messages": [
            {"role": "system", "content": "Bạn là trợ lý tuyển sinh của Đại học Đà Lạt (DLU)."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "stream": True,
    }

    with requests.post(
        LM_STUDIO_API_URL, headers=headers, data=json.dumps(payload), stream=True, timeout=60
    ) as r:
        r.raise_for_status()
        # LM Studio trả SSE: "data: {...}\n\n"
        buffer = ""
        for chunk in r.iter_content(chunk_size=None):
            if not chunk:
                continue
            try:
                text = chunk.decode("utf-8", errors="ignore")
            except Exception:
                continue

            buffer += text
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    obj = json.loads(data)
                    delta = (
                        obj.get("choices", [{}])[0]
                        .get("delta", {})
                        .get("content", "")
                    )
                    if delta:
                        yield delta.encode("utf-8")
                except Exception:
                    # bỏ qua dòng lỗi parse
                    continue


def lmstudio_once(prompt: str) -> str:
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": LM_MODEL,
        "messages": [
            {"role": "system", "content": "Bạn là trợ lý tuyển sinh của Đại học Đà Lạt (DLU)."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "stream": False,
    }
    r = requests.post(LM_STUDIO_API_URL, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    j = r.json()
    return j["choices"][0]["message"]["content"]


# -------------------------
# Endpoint hỏi/stream
# -------------------------
@app.route("/ask_stream", methods=["POST"])
def ask_stream():
    try:
        data = request.get_json(force=True)
        q = (data or {}).get("q", "").strip()
        stream = bool((data or {}).get("stream", True))
        if not q:
            return jsonify({"answer": "Bạn hãy nhập câu hỏi nhé."})

        # 1) Rule cứng (hotline/website/địa chỉ/học phí)
        rule_ans = answer_from_rules(q)
        if rule_ans:
            if stream:
                def g():
                    yield rule_ans.encode("utf-8")
                return Response(g(), mimetype="text/plain; charset=utf-8")
            return jsonify({"answer": rule_ans})

        # 2) CSV điểm chuẩn
        csv_ans = answer_from_csv(q)
        if csv_ans:
            if stream:
                def g2():
                    yield csv_ans.encode("utf-8")
                return Response(g2(), mimetype="text/plain; charset=utf-8")
            return jsonify({"answer": csv_ans})

        # 3) LM Studio
        if stream:
            return Response(lmstudio_stream(q), mimetype="text/plain; charset=utf-8")
        else:
            txt = lmstudio_once(q)
            return jsonify({"answer": txt})
    except requests.HTTPError as http_err:
        return jsonify({"answer": f"Lỗi máy chủ LM: {http_err}"}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"answer": f"Lỗi máy chủ. {e}"}), 500


# -------------------------
# (Tùy chọn) Build FAISS cho RAG nếu dự án của bạn có core.rag_core
# -------------------------
@app.route("/build-faiss", methods=["POST", "GET"])
def build_faiss():
    try:
        # Import chậm, để không bắt buộc phải có module này
        from core.rag_core import RAGCore
        import config  # nếu bạn có file config.py

        rag = RAGCore(cfg=config)
        result = rag.build_vector_store()
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 400


# -------------------------
# Main
# -------------------------
if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    app.run(host=host, port=port, debug=False, threaded=True)
