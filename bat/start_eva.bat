@echo off
setlocal
title EVA Chatbot - Da Lat University

REM === ĐƯỜNG DẪN DỰ ÁN ===
cd /d C:\Users\ACER\Downloads\EVA_Chatbot_Project_OCR\EVA_Chatbot_Project_OCR

REM === KÍCH HOẠT VENV ===
call venv\Scripts\activate.bat

REM === (TUỲ CHỌN) GHI ĐÈ API LM STUDIO NẾU CẦN ===
REM set EVA_LM_API=http://127.0.0.1:1234/v1/chat/completions

REM === KIỂM TRA FILE INDEX CÓ SẴN CHƯA ===
if not exist vector_store\index.faiss (
  echo [INFO] Chua co vector_store, dang build...
  python -c "import config; from core.rag_core import RAGCore; rag=RAGCore(cfg=config); print(rag.build_vector_store())"
)

REM === CHẠY SERVER BẰNG WAITRESS ===
REM Cổng: 5000  -> mở http://127.0.0.1:5000
python -m waitress --host=127.0.0.1 --port=5000 app:app

endlocal
