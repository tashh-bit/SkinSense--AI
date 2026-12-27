# SkinSense AI — Smart Dermatology Screening & Skincare Guidance Platform

SkinSense AI is a full-stack web and mobile application that screens facial skin images for common dermatological concerns, applies optical quality gates and confidence calibration, and provides personalized skincare routines plus nearby dermatologist discovery.

**Live Application**: [https://skin-sense-ai-webh.vercel.app](https://skin-sense-ai-webh.vercel.app)

> **Medical Disclaimer**: SkinSense AI is an informational screening tool powered by computer vision and deep learning. It is **not** a medical diagnosis and does not replace professional dermatological evaluation. Always consult a qualified dermatologist for persistent, worsening, or concerning skin conditions.

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide Icons, Leaflet / OpenStreetMap
- **Mobile**: Capacitor 8 (Android APK build via GitHub Actions)
- **Backend**: FastAPI (Python 3.12), Uvicorn, Pydantic
- **Machine Learning**: EfficientNet-B0 (`SkinClassifier`), ONNX Runtime (production inference), PyTorch 2.5 (training & Grad-CAM), Platt Temperature Scaling, Laplacian blur & luminance quality gates
- **Auth & Database**: Neon PostgreSQL (`psycopg`), JWT session auth, Google OAuth 2.0
- **Hosting**: Vercel (frontend) & Render Docker Free Tier (backend)

---

## Folder Structure

```text
skinsenseAI/
├── app/                  # FastAPI backend (routes, auth, DB, ONNX/PyTorch inference, quality gates)
├── ml/                   # Dataset cleaning, v3 training pipeline, evaluation & calibration scripts
├── models/               # Trained model artifacts (ONNX & PyTorch checkpoints, metrics.json)
├── src/                  # React + TypeScript frontend (pages, components, API client)
├── public/               # Static assets
├── tests/                # Backend & scoring pytest suite
├── scripts/              # Utility scripts
├── android/              # Capacitor Android project
├── ios/                  # Capacitor iOS project
├── Dockerfile            # Production Docker image (ONNX Runtime backend)
├── vercel.json           # Vercel SPA routing config
├── requirements.txt      # Full Python dependencies (training + backend)
├── requirements-prod.txt # Lightweight production dependencies (ONNX Runtime)
└── .env.example          # Environment variable template
```

---

## Running Locally

### Prerequisites
- Python 3.10+ (3.12 recommended)
- Node.js 18+ and npm

### 1. Environment Setup
Copy `.env.example` to `.env` and fill in your local values (database URL, JWT secret, optional Google OAuth credentials).

### 2. Backend (FastAPI)
```bash
# Activate virtual environment
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
API docs are available at `http://localhost:8000/docs`.

### 3. Frontend (React + Vite)
```bash
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api` requests to `http://localhost:8000`.

### 4. Tests
```bash
python -m pytest tests/ -v
```
