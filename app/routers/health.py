"""
SkinSense AI - Health, Readiness, and Model Telemetry Endpoints
Provides system health, model readiness, version metadata, and clinical benchmarks.
"""
import json
from pathlib import Path
from typing import Dict, Any
from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.services.inference_service import inference_service
from app.schemas.analysis import HealthResponse, ModelInfoResponse
from ml.config import CLASSES, CLASS_DISPLAY_NAMES, METADATA_DIR, MODELS_V2_DIR

router = APIRouter(prefix="", tags=["System Telemetry"])


@router.get("/api/health", response_model=Dict[str, Any])
def health_check():
    """System health check and active neural inference model status."""
    return {
        "status": "healthy" if inference_service.is_ready else "initializing",
        "ready": inference_service.is_ready,
        "model_version": inference_service.model_version,
        "model_architecture": inference_service.architecture,
        "device": str(inference_service.device),
        "classes": inference_service.classes,
        "confidence_threshold": settings.CONFIDENCE_SAFETY_THRESHOLD
    }


@router.get("/api/ready")
def readiness_check():
    """Readiness probe ensuring the neural model weights are resident in RAM."""
    if not inference_service.is_ready or inference_service.model is None:
        raise HTTPException(status_code=503, detail="Inference engine is warming up or model weights are loading.")
    return {"status": "ready", "model": inference_service.architecture}


@router.get("/api/model-info")
def get_model_info():
    """Returns active model version, test set metrics, calibration parameters, and git commit."""
    metrics_file = MODELS_V2_DIR / "metrics.json"
    temp_file = MODELS_V2_DIR / "temperature_scaling.json"
    git_file = MODELS_V2_DIR / "git_commit.txt"

    metrics = {}
    if metrics_file.exists():
        with open(metrics_file, "r", encoding="utf-8") as f:
            metrics = json.load(f)

    temp_data = {}
    if temp_file.exists():
        with open(temp_file, "r", encoding="utf-8") as f:
            temp_data = json.load(f)

    git_hash = "unknown"
    if git_file.exists():
        with open(git_file, "r", encoding="utf-8") as f:
            git_hash = f.read().strip()

    return {
        "version": metrics.get("model_version", inference_service.model_version),
        "architecture": metrics.get("champion_backbone", inference_service.architecture),
        "classes": inference_service.classes,
        "class_display_names": CLASS_DISPLAY_NAMES,
        "git_commit": git_hash,
        "test_accuracy": round(metrics.get("test_accuracy", 0.0) * 100.0, 2),
        "test_macro_f1": round(metrics.get("test_macro_f1", 0.0) * 100.0, 2),
        "test_macro_precision": round(metrics.get("test_macro_precision", 0.0) * 100.0, 2),
        "test_macro_recall": round(metrics.get("test_macro_recall", 0.0) * 100.0, 2),
        "test_calibrated_ece": round(temp_data.get("test_post_ece", 0.0) * 100.0, 2),
        "optimal_temperature": round(temp_data.get("optimal_temperature", inference_service.temperature), 3),
        "per_class_metrics": metrics.get("per_class_metrics", {}),
        "trained_at": metrics.get("trained_at")
    }


@router.get("/api/classes")
def get_classes():
    """Returns all supported clinical condition classifications."""
    manifest_path = METADATA_DIR / "dataset_manifest.json"
    manifest_data = {}
    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f).get("classes", {})

    return {
        "classes": inference_service.classes,
        "class_details": manifest_data
    }
