# syntax=docker/dockerfile:1.7
# Image chinh thuc cua Playwright: da co san Chromium + moi thu vien he thong
FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

COPY code/crawler.py code/login.py code/yc2_progress.py code/yc2_filter.py code/yc2_browser.py ./

# Trang thai + ket qua ghi ra /data (mount volume de song sot qua cac lan restart)
ENV OUTPUT_DIR=/data/photos \
    YC2_JSONL_ONLY=1 \
    YC2_COOKIES_FILE=/data/cookies.json \
    TARGET_POSTS=0 \
    HEADLESS=1 \
    YC2_REQUIRE_COMPLETE=1 \
    MAX_DUPES_STOP=300 \
    PYTHONPATH=/app${PYTHONPATH:+:${PYTHONPATH}}

USER pwuser
CMD ["python", "-u", "crawler.py"]
