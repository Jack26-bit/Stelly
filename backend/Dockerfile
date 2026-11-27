# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STELLY_ROOT=/app \
    STELLY_DB_PATH=/data/stelly.db \
    HF_HOME=/tmp/stelly-hf

# ffmpeg is required to turn the browser's webm/opus MediaRecorder audio into
# 16 kHz mono WAV. build-essential is needed by webrtcvad. curl powers the
# compose healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg build-essential libsndfile1 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch keeps the image small. Install it before resemblyzer so pip
# does not pull the default CUDA build from PyPI.
RUN pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch==2.2.2

COPY backend/requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

COPY backend/app /app/app
COPY updates /app/updates
COPY samples /app/samples
COPY scripts /app/scripts

RUN mkdir -p /data

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=8 \
    CMD curl -fsS http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
