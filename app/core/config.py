"""
SkinSense AI - Core Configuration & Settings
"""
from pathlib import Path
from typing import List
from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    PROJECT_NAME: str = "SkinSense AI"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api"
    
    # Base paths
    ROOT_DIR: Path = Path(__file__).resolve().parent.parent.parent
    MODELS_DIR: Path = ROOT_DIR / "models"
    MODELS_V2_DIR: Path = MODELS_DIR / "skinsense_v2"
    DATA_DIR: Path = ROOT_DIR / "data"
    REPORTS_DIR: Path = ROOT_DIR / "ml" / "reports"
    
    # Security & CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*"
    ]
    JWT_SECRET_KEY: str = "skinsense-clinical-secret-key-2026-v2"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    # Upload & File Validation Constraints
    MAX_IMAGE_FILE_SIZE_BYTES: int = 8 * 1024 * 1024  # 8 MB
    ALLOWED_IMAGE_TYPES: List[str] = ["image/jpeg", "image/png", "image/webp"]
    ALLOWED_EXTENSIONS: List[str] = [".jpg", ".jpeg", ".png", ".webp"]
    MAX_IMAGE_PIXELS: int = 16_000_000  # Decompression bomb guard
    
    # Clinical Safety & Quality Gate Thresholds
    MIN_IMAGE_DIMENSION: int = 120
    MIN_LAPLACIAN_VARIANCE: float = 35.0  # Blur detection threshold
    MIN_LUMINANCE: float = 28.0           # Under-exposure threshold
    MAX_LUMINANCE: float = 235.0          # Over-exposure / specular glare threshold
    CONFIDENCE_SAFETY_THRESHOLD: float = 0.60
    TOP_MARGIN_UNCERTAIN_DELTA: float = 0.12  # If top-2 probabilities are closer than 12%, return uncertain
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    
    model_config = ConfigDict(case_sensitive=True, arbitrary_types_allowed=True)


settings = Settings()
