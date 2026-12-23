# ==============================================================================
# Bài 07: Multi-Stage Dockerfile tối ưu dung lượng cho Python trên Debian Bookworm
# Build: docker build -t debian-flask-app:1.0.0 .
# Run  : docker run -d --name flask-lab -p 5000:5000 debian-flask-app:1.0.0
# ==============================================================================

# --- Stage 1: Builder (tạo wheels, không giữ lại công cụ build ở image cuối) ---
FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip wheel --no-cache-dir --wheel-dir /build/wheels -r requirements.txt

# --- Stage 2: Runtime (gọn nhẹ, chạy bằng user non-root) ---
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000

# Tạo user thường (non-root) để tăng bảo mật container
RUN groupadd --system appgroup && \
    useradd --system --gid appgroup --create-home appuser

# Cài dependencies từ wheels đã build ở Stage 1
COPY --from=builder /build/wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

COPY --chown=appuser:appgroup app.py .

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
