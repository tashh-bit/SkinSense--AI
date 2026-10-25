# SkinSense AI — Clinical Skincare Telemetry & Analysis Platform

SkinSense AI is a full-stack dermatological screening and personalized skincare guidance platform powered by deep transfer learning (`efficientnet_b0`), automated optical quality gates, and evidence-grounded clinical protocols.

---

## 🏛 System Architecture

- **Machine Learning**: PyTorch 2.5 (`SkinClassifier` with `efficientnet_b0` backbone), Test-Time Augmentation (TTA), Platt Temperature Scaling calibration, Grad-CAM saliency mapping, and ONNX/TorchScript exports.
- **Backend**: FastAPI modular architecture (`app/`), threadpool async inference, Laplacian edge blur and luminance quality gating, strict magic-byte validation, EXIF privacy stripping, and dynamic routine synthesis.
- **Frontend**: React 18, TypeScript, TailwindCSS / Vanilla CSS, Lucide icons, Framer Motion.

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10+ (Python 3.12 recommended)
- Node.js 18+ & npm
- Docker (optional)

### 2. Backend Setup & Run

```bash
# Activate virtual environment
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies (if not already installed)
pip install -r requirements.txt

# Start the FastAPI server (runs on http://localhost:8000)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API documentation will be accessible at:
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

### 3. Frontend Setup & Run

```bash
# In the project root:
npm install

# Start Vite development server (runs on http://localhost:5173)
npm run dev
```

The frontend will automatically proxy `/api` requests to `http://localhost:8000`.

---

## 🧪 Running the Backend Test Suite

Run the automated pytest suite covering optical quality gates, preprocessing parity, security validation, and endpoint contracts:

```bash
python -m pytest tests/test_backend.py -v
```

---

## 🐳 Running with Docker

Run the containerized backend:

```bash
# Build and start container
docker compose up --build -d

# Inspect health status
curl http://localhost:8000/api/health
```

---

## 📡 Key API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/analyze` | Single dermal image clinical inference & skincare routine synthesis |
| `POST` | `/api/analyze-multi` | Multi-image capture averaging mode (3 frames) |
| `GET` | `/api/health` | Service health status and loaded model details |
| `GET` | `/api/ready` | Readiness probe for Kubernetes / cloud orchestrators |
| `GET` | `/api/model-info` | Real champion model benchmark accuracy, F1, and per-class metrics |
| `GET` | `/api/classes` | Supported dermatological class hierarchy |

---

## ⚠️ Medical Disclaimer

*SkinSense AI is an informational screening aid powered by computer vision and deep learning. It does NOT constitute a clinical medical diagnosis or prescription. Always consult a board-certified dermatologist for persistent, suspicious, or painful skin conditions.*
