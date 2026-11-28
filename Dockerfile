# SkinSense AI - Production Backend Container (Hugging Face Spaces / Docker)
FROM python:3.12-slim

# Set environment variables (PORT=7860 is default for Hugging Face Spaces)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

# Install minimal OS dependencies for OpenCV headless and healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 1000 matches Hugging Face Spaces runtime)
RUN useradd -m -u 1000 skinsense
WORKDIR /app

# Install Python runtime dependencies (CPU-only PyTorch index)
COPY requirements-prod.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-prod.txt

# Copy application source code and production v3 model
COPY app/ ./app/
COPY models/skinsense_v3/ ./models/skinsense_v3/
COPY models/skinsense_v2/ ./models/skinsense_v2/
COPY ml/ ./ml/

# Ensure writable data directory and ownership
RUN mkdir -p /app/data && chown -R skinsense:skinsense /app
USER skinsense

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:${PORT}/api/health || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
