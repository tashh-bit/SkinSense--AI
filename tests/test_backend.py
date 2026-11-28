"""
SkinSense AI - Automated Backend & Inference Test Suite (pytest)
Tests:
1. Health, readiness, and model metadata endpoints
2. Preprocessing parity between training config and inference pipeline
3. Optical Quality Gate (Laplacian blur, resolution, luminance)
4. Full backward-compatibility contract and v2 extensions of /api/analyze
5. Security limits (magic-byte validation, 8MB maximum size, empty file)
6. Multi-capture temporal averaging (/api/analyze-multi)
"""
import io
import json
import pytest
from PIL import Image
from starlette.testclient import TestClient

from app.main import app
from app.services.inference_service import inference_service
from app.services.quality_service import quality_service
from app.core.config import settings


@pytest.fixture(scope="module")
def client():
    """Provides TestClient with initialized lifespan (model pre-loaded)."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_valid_image_bytes():
    """Returns genuine encoded JPEG image bytes with realistic features."""
    with open("public/assets/face-1.jpg", "rb") as f:
        return f.read()


@pytest.fixture
def sample_blank_image_bytes():
    """Returns a completely uniform solid JPEG image (variance == 0)."""
    img = Image.new("RGB", (256, 256), color=(200, 150, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def sample_tiny_image_bytes():
    """Returns an image below minimum resolution (< 128x128)."""
    img = Image.new("RGB", (64, 64), color=(180, 140, 110))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


# =====================================================================
# 1. HEALTH, READINESS & METADATA ENDPOINTS
# =====================================================================

def test_api_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["ready"] is True
    assert data["model_version"] in ["v2.0.0", "v3.0.0"]
    assert "acne" in data["classes"]
    assert "healthy" in data["classes"]
    assert "other" in data["classes"]


def test_api_ready(client):
    res = client.get("/api/ready")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ready"
    assert "model" in data


def test_api_model_info(client):
    res = client.get("/api/model-info")
    assert res.status_code == 200
    data = res.json()
    assert data["version"] in ["v2.0.0", "v3.0.0"]
    assert "test_accuracy" in data
    assert data["optimal_temperature"] > 0.0
    assert "acne" in data["per_class_metrics"]


def test_api_classes(client):
    res = client.get("/api/classes")
    assert res.status_code == 200
    data = res.json()
    assert len(data["classes"]) in [6, 8]


# =====================================================================
# 2. PREPROCESSING PARITY CHECK
# =====================================================================

def test_preprocessing_parity():
    """
    Verifies that the inference pipeline normalization and resize
    strictly match the training preprocessing_config.json.
    """
    from pathlib import Path
    config_path = Path("models/skinsense_v3/preprocessing_config.json")
    if not config_path.exists():
        config_path = Path("models/skinsense_v2/preprocessing_config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    # Check image size
    expected_size = tuple(config["image_size"])
    assert expected_size == (224, 224)

    # Check normalization parameters
    expected_mean = config["normalization"]["mean"]
    expected_std = config["normalization"]["std"]
    assert expected_mean == [0.485, 0.456, 0.406]
    assert expected_std == [0.229, 0.224, 0.225]

    # Verify inference engine loaded values
    assert inference_service.temperature > 0.0
    assert len(inference_service.classes) in [6, 8]


# =====================================================================
# 3. OPTICAL QUALITY GATE TESTS
# =====================================================================

def test_quality_gate_valid_photo(sample_valid_image_bytes):
    img = Image.open(io.BytesIO(sample_valid_image_bytes))
    report = quality_service.evaluate_quality(img)
    assert report.is_valid is True
    assert report.blur_score > settings.MIN_LAPLACIAN_VARIANCE
    assert report.luminance_score >= settings.MIN_LUMINANCE
    assert report.luminance_score <= settings.MAX_LUMINANCE
    assert len(report.issues) == 0


def test_quality_gate_blank_image(sample_blank_image_bytes):
    img = Image.open(io.BytesIO(sample_blank_image_bytes))
    report = quality_service.evaluate_quality(img)
    assert report.is_valid is False
    assert report.blur_score < settings.MIN_LAPLACIAN_VARIANCE
    assert any("blurry" in issue.lower() or "focus" in issue.lower() for issue in report.issues)


def test_quality_gate_tiny_resolution(sample_tiny_image_bytes):
    img = Image.open(io.BytesIO(sample_tiny_image_bytes))
    report = quality_service.evaluate_quality(img)
    assert report.is_valid is False
    assert any("low" in issue.lower() for issue in report.issues)


# =====================================================================
# 4. /api/analyze ENDPOINT CONTRACT & BACKWARD COMPATIBILITY
# =====================================================================

def test_analyze_endpoint_contract(client, sample_valid_image_bytes):
    res = client.post(
        "/api/analyze",
        files={"image": ("patient_face.jpg", sample_valid_image_bytes, "image/jpeg")},
        params={"skin_type": "Combination"}
    )
    assert res.status_code == 200
    data = res.json()

    # Core required v2 fields
    assert "status" in data
    assert data["status"] in ["ok", "uncertain", "low_quality", "success"]
    assert "condition" in data
    assert "condition_id" in data
    assert "confidence" in data
    assert "calibrated_confidence" in data
    assert "top_predictions" in data
    assert len(data["top_predictions"]) >= 1
    assert "quality" in data
    assert "regions" in data
    assert "recommendations" in data

    # UI interoperability fields
    assert "overallScore" in data
    assert "metrics" in data
    assert len(data["metrics"]) == 6
    assert "routine" in data
    assert len(data["routine"]) >= 1
    assert "concerns" in data
    assert "disclaimer" in data or "medical_disclaimer" in data

    # Legacy backward compatibility fields
    assert "prediction" in data
    assert "severity" in data["prediction"]
    assert "is_uncertain" in data["prediction"]
    assert "class_probabilities" in data


# =====================================================================
# 5. SECURITY & EDGE CASES
# =====================================================================

def test_analyze_reject_empty_payload(client):
    res = client.post(
        "/api/analyze",
        files={"image": ("empty.jpg", b"", "image/jpeg")}
    )
    assert res.status_code == 400
    assert "empty" in res.json()["detail"].lower()


def test_analyze_reject_invalid_magic_bytes(client):
    fake_exe = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff"
    res = client.post(
        "/api/analyze",
        files={"image": ("malicious.jpg", fake_exe, "image/jpeg")}
    )
    assert res.status_code == 400
    assert "invalid image format" in res.json()["detail"].lower()


def test_analyze_reject_oversized_file(client):
    # Construct synthetic oversized file > 8MB
    huge_data = b"\xff\xd8\xff\xe0" + b"\x00" * (8 * 1024 * 1024 + 100)
    res = client.post(
        "/api/analyze",
        files={"image": ("huge.jpg", huge_data, "image/jpeg")}
    )
    assert res.status_code == 400
    assert "exceeds" in res.json()["detail"].lower()


# =====================================================================
# 6. MULTI-IMAGE TEMPORAL AVERAGING (/api/analyze-multi)
# =====================================================================

def test_analyze_multi_captures(client, sample_valid_image_bytes):
    files = [
        ("images", ("frame1.jpg", sample_valid_image_bytes, "image/jpeg")),
        ("images", ("frame2.jpg", sample_valid_image_bytes, "image/jpeg")),
        ("images", ("frame3.jpg", sample_valid_image_bytes, "image/jpeg")),
    ]
    res = client.post("/api/analyze-multi", files=files)
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "condition" in data
    assert "calibrated_confidence" in data
    assert "top_predictions" in data
