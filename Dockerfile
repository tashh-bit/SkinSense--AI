# SkinSense AI - Production Backend Container (Render Free 512 MB / Docker)
FROM python:3.12-slim

# Set environment variables (PORT=7860 default; Render overrides PORT automatically)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    INFERENCE_BACKEND=onnx \
    PORT=7860

# Install minimal OS dependencies for OpenCV headless and healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 skinsense
WORKDIR /app

# Install lightweight Python runtime dependencies (uses cv2.dnn ONNX inference, ~129 MB peak RAM)
COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt

# Copy application source code and production v3 ONNX model + configs
COPY app/ ./app/
COPY ml/config.py ./ml/config.py
COPY ml/__init__.py ./ml/__init__.py
COPY models/skinsense_v3/model.onnx ./models/skinsense_v3/model.onnx
COPY models/skinsense_v3/class_names.json ./models/skinsense_v3/class_names.json
COPY models/skinsense_v3/temperature_scaling.json ./models/skinsense_v3/temperature_scaling.json
COPY models/skinsense_v3/preprocessing_config.json ./models/skinsense_v3/preprocessing_config.json

# Ensure writable data directory and ownership
RUN mkdir -p /app/data && chown -R skinsense:skinsense /app
USER skinsense

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:${PORT}/api/health || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
