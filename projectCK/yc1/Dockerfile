FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/ scripts/
COPY .streamlit/config.toml .streamlit/config.toml
COPY reference/詩情畫意筆墨結緣.txt reference/
EXPOSE 8501
CMD ["python", "-m", "streamlit", "run", "scripts/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
