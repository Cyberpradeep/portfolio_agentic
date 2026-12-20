FROM python:3.11-slim

# System dependencies for audio processing (RNNoise/soxr/PyAV/PortAudio) & ARM64 builds
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    pkg-config \
    libsndfile1 \
    portaudio19-dev \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend and frontend assets
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY app-config.json .
COPY run.py .

WORKDIR /app/backend

ENV PYTHONSAFEPATH=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend
ENV PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT}/health || exit 1

# Keep --workers 1 so in-memory SessionManager & ConnectionRegistry remain unified across WS, SSE, and HTTP
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${X_ZOHO_CATALYST_LISTEN_PORT:-${PORT:-8000}} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
