@echo off
setlocal
REM === ĐƯỜNG DẪN DỰ ÁN ===
cd /d C:\Users\ACER\Downloads\EVA_Chatbot_Project_OCR\EVA_Chatbot_Project_OCR

REM === KÍCH HOẠT VENV ===
call venv\Scripts\activate.bat

REM === CÀI THIẾU THƯ VIỆN (nếu cần) ===
pip install -r requirements.txt

REM === BUILD VECTOR STORE (nếu chưa có) ===
python -c "import config; from core.rag_core import RAGCore; rag=RAGCore(cfg=config); print(rag.build_vector_store())"

echo.
echo [DONE] Khoi tao xong. Bam phim bat ky de dong.
pause >nul
endlocal
