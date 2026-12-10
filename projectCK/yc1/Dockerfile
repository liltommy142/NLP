FROM python:3.12-slim
WORKDIR /app
COPY yc1/requirements.txt yc1/requirements.txt
RUN pip install --no-cache-dir -r yc1/requirements.txt
COPY yc1/scripts/streamlit_app.py yc1/scripts/yc1_clean_labels.py yc1/scripts/yc1_ocr.py yc1/scripts/yc1_verify_jsonl.py yc1/scripts/
COPY reference/詩情畫意筆墨結緣.txt reference/
EXPOSE 8501
CMD ["python", "-m", "streamlit", "run", "yc1/scripts/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
