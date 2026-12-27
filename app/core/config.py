"""
SkinSense AI - Core Configuration & Settings
"""
import os
from pathlib import Path
from typing import List
from pydantic import BaseModel, ConfigDict

# Base paths
ROOT_DIR = Path(__file__).resolve().parent.parent.parent


def _load_env_file(env_path: Path):
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


_load_env_file(ROOT_DIR / ".env")


def _build_cors_origins() -> List[str]:
    origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    frontend_url = os.environ.get("FRONTEND_URL", "").strip().rstrip("/")
    if frontend_url and frontend_url not in origins:
        origins.append(frontend_url)
    extra = os.environ.get("CORS_ORIGINS", "")
    for item in extra.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


class Settings(BaseModel):
    PROJECT_NAME: str = "SkinSense AI"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api"
    
    # Base paths
    ROOT_DIR: Path = ROOT_DIR
    MODELS_DIR: Path = ROOT_DIR / "models"
    MODELS_V2_DIR: Path = MODELS_DIR / "skinsense_v2"
    DATA_DIR: Path = ROOT_DIR / "data"
    REPORTS_DIR: Path = ROOT_DIR / "ml" / "reports"
    
    # OAuth Credentials
    GOOGLE_CLIENT_ID: str = os.environ.get("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.environ.get("GOOGLE_CLIENT_SECRET", "")
    
    # Security & CORS
    CORS_ORIGINS: List[str] = _build_cors_origins()
    JWT_SECRET_KEY: str = os.environ.get("JWT_SECRET") or os.environ.get("JWT_SECRET_KEY") or "skinsense-clinical-secret-key-2026-v2"
    DATABASE_URL: str = os.environ.get("DATABASE_URL", "")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    # Upload & File Validation Constraints
    MAX_IMAGE_FILE_SIZE_BYTES: int = 8 * 1024 * 1024  # 8 MB
    ALLOWED_IMAGE_TYPES: List[str] = ["image/jpeg", "image/png", "image/webp"]
    ALLOWED_EXTENSIONS: List[str] = [".jpg", ".jpeg", ".png", ".webp"]
    MAX_IMAGE_PIXELS: int = 16_000_000  # Decompression bomb guard
    
    # Clinical Safety & Quality Gate Thresholds (calibrated on 640px normalized evaluation frame)
    MIN_IMAGE_DIMENSION: int = 120
    MIN_LAPLACIAN_VARIANCE: float = 5.0   # Blur detection threshold on 640px standardized image (preserves soft camera selfies and smooth skin)
    MIN_LUMINANCE: float = 20.0           # Under-exposure threshold
    MAX_LUMINANCE: float = 245.0          # Over-exposure / specular glare threshold
    MIN_CONTRAST: float = 4.0             # Minimum standard deviation of luminance (contrast)
    MAX_ASPECT_RATIO: float = 4.0         # Guard against ribbon/banner image crops
    CONFIDENCE_SAFETY_THRESHOLD: float = 0.20  # Minimum confidence threshold (random baseline is 12.5% for 8 classes)
    TOP_MARGIN_UNCERTAIN_DELTA: float = 0.03   # Flag mixed/overlapping features when top-2 are within 3%
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    
    model_config = ConfigDict(case_sensitive=True, arbitrary_types_allowed=True)


settings = Settings()
