# syntax=docker/dockerfile:1.7
# Image chinh thuc cua Playwright: da co san Chromium + moi thu vien he thong
FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

COPY crawler.py login.py semi_voting.py ./
COPY ocr_api ./ocr_api
COPY train ./train
COPY util ./util

# Trang thai + ket qua ghi ra /data (mount volume de song sot qua cac lan restart)
ENV OUTPUT_DIR=/data \
    TARGET_POSTS=0 \
    HEADLESS=1 \
    MAX_DUPES_STOP=300 \
    PYTHONPATH=/app${PYTHONPATH:+:${PYTHONPATH}}

CMD ["python", "-u", "crawler.py"]
