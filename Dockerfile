# SkinSense AI - Production Backend Container
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

# Install minimal OS dependencies for OpenCV headless and networking
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r skinsense && useradd -r -g skinsense -d /app -s /sbin/nologin skinsense

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code and models
COPY app/ ./app/
COPY models/skinsense_v3/ ./models/skinsense_v3/
COPY models/skinsense_v2/ ./models/skinsense_v2/
COPY ml/ ./ml/

# Set ownership
RUN chown -R skinsense:skinsense /app

# Switch to non-root user
USER skinsense

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
