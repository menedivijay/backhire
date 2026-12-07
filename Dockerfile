# Hire backend (FastAPI). Works on Oracle Cloud's free Arm (aarch64) servers and on x86 PCs.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UPLOAD_DIR=/app/uploads

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

# Run as a normal user, not root
RUN useradd --create-home hire && mkdir -p /app/uploads/resumes && chown -R hire:hire /app
USER hire

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

# One process keeps live (WebSocket) updates simple and correct on a single server.
# --proxy-headers: trust Caddy's X-Forwarded-For so rate limits see the real phone IP.
# PORT is set by hosts such as Render; defaults to 8000 (docker-compose / Caddy).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
