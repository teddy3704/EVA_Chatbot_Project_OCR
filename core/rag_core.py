# -*- coding: utf-8 -*-
import requests
from typing import Iterable, List, Dict
import config

_SYSTEM_PROMPT = (
    "Bạn là E.V.A, trợ lý tư vấn tuyển sinh Đại học Đà Lạt (DLU). "
    "Ưu tiên trả lời bằng tiếng Việt, gọn rõ, đúng dữ liệu CSV/FAQ của trường. "
    "Khi người dùng hỏi 'điểm chuẩn', nếu có dữ liệu cụ thể, trả lời ngắn gọn theo ngành."
)

class RAGCore:
    def __init__(self, cfg=config):
        self.cfg = cfg

    def stream_llm(self, messages: List[Dict]) -> Iterable[str]:
        """Proxy stream từ LM Studio → chỉ đẩy ra token content, không đổ JSON."""
        url = self.cfg.LM_STUDIO_API_URL
        payload = {
            "model": self.cfg.LM_MODEL,
            "temperature": 0.2,
            "stream": True,
            "messages": messages,
        }
        with requests.post(url, json=payload, stream=True, timeout=60) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                # các server OpenAI-like sẽ trả JSON với delta
                if '"content":"' in data:
                    # tách nhanh nội dung giữa "content":"...”
                    try:
                        part = data.split('"content":"', 1)[1]
                        part = part.split('"', 1)[0]
                        # khôi phục ký tự escaped cơ bản
                        part = part.replace('\\n', '\n').replace('\\t', '\t').replace('\\"', '"')
                        yield part
                    except Exception:
                        # nếu parse fail thì bỏ qua chunk này
                        continue

    def system_msg(self, content: str = _SYSTEM_PROMPT) -> Dict:
        return {"role": "system", "content": content}
