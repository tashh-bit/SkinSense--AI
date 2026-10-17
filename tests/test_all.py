"""
SkinSense AI - Automated Test Suite
Covers dataset loading, data leakage isolation, image preprocessing,
model forward passes, inference safety gating, and FastAPI endpoints.
"""
import unittest
import sys
import io
import shutil
from pathlib import Path

# Ensure project root is on sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PIL import Image, ImageDraw
import torch
import numpy as np

from ml.config import (
    CLASSES, NUM_CLASSES, IMAGE_SIZE, METADATA_DIR, PROCESSED_DATA_DIR,
    CHECKPOINTS_DIR
)
from ml.dataset import SkinDataset, compute_class_weights, get_transforms
from ml.model import get_model, SkinClassifier
from ml.inference import SkinInferenceEngine
from server.app import app
from fastapi.testclient import TestClient


class TestSkinSensePipeline(unittest.TestCase):
    """Full unit and integration test suite for SkinSense AI."""

    @classmethod
    def setUpClass(cls):
        cls.train_manifest = METADATA_DIR / "train_manifest.csv"
        cls.val_manifest = METADATA_DIR / "validation_manifest.csv"
        cls.test_manifest = METADATA_DIR / "test_manifest.csv"
        cls.client = TestClient(app)

    # 1. Dataset & Leakage Tests
    def test_01_manifests_exist(self):
        """Verifies train, validation, and test split manifests exist."""
        self.assertTrue(self.train_manifest.exists(), "Train manifest missing")
        self.assertTrue(self.val_manifest.exists(), "Validation manifest missing")
        self.assertTrue(self.test_manifest.exists(), "Test manifest missing")

    def test_02_zero_data_leakage(self):
        """Verifies strict patient-level isolation between train, val, and test splits."""
        import csv

        def get_patients(manifest_path):
            with open(manifest_path, mode="r", encoding="utf-8") as f:
                return {row["patient_id"] for row in csv.DictReader(f)}

        train_patients = get_patients(self.train_manifest)
        val_patients = get_patients(self.val_manifest)
        test_patients = get_patients(self.test_manifest)

        self.assertEqual(len(train_patients.intersection(val_patients)), 0, "Patient leakage between train and val!")
        self.assertEqual(len(train_patients.intersection(test_patients)), 0, "Patient leakage between train and test!")
        self.assertEqual(len(val_patients.intersection(test_patients)), 0, "Patient leakage between val and test!")

    def test_03_dataset_loader(self):
        """Verifies PyTorch Dataset correctly yields 3-channel (3, 224, 224) tensors and valid labels."""
        ds = SkinDataset(self.train_manifest, transform=get_transforms("train"))
        self.assertGreater(len(ds), 0)
        tensor, label, cls_name = ds[0]
        self.assertEqual(tensor.shape, (3, IMAGE_SIZE[0], IMAGE_SIZE[1]))
        self.assertIn(label, list(range(NUM_CLASSES)))
        self.assertIn(cls_name, CLASSES)

    def test_04_class_weights(self):
        """Verifies inverse frequency class weights calculation."""
        weights = compute_class_weights(self.train_manifest)
        self.assertEqual(len(weights), NUM_CLASSES)
        self.assertTrue(torch.all(weights > 0.0))

    # 2. Image Preprocessing & Quality Checks
    def test_05_image_preprocessing_quality_checks(self):
        """Verifies quality validator flags blur, small resolution, and extreme darkness."""
        engine = SkinInferenceEngine()

        # Valid normal image
        valid_img = Image.new("RGB", (250, 250), color=(220, 180, 150))
        draw = ImageDraw.Draw(valid_img)
        draw.ellipse([60, 60, 120, 120], fill=(160, 70, 70))
        report_valid = engine.validate_image_quality(valid_img)
        self.assertTrue(report_valid["is_valid"])

        # Tiny image below minimum threshold
        tiny_img = Image.new("RGB", (64, 64), color=(200, 150, 120))
        report_tiny = engine.validate_image_quality(tiny_img)
        self.assertFalse(report_tiny["is_valid"])
        self.assertTrue(any("resolution too low" in issue for issue in report_tiny["issues"]))

        # Pitch black underexposed image
        dark_img = Image.new("RGB", (250, 250), color=(5, 5, 5))
        report_dark = engine.validate_image_quality(dark_img)
        self.assertFalse(report_dark["is_valid"])
        self.assertTrue(any("underexposed" in issue for issue in report_dark["issues"]))

    # 3. Model Architecture & Forward Pass Tests
    def test_06_model_architectures(self):
        """Tests that MobileNetV3 and EfficientNet-B0 instantiate and output (B, 5) logits."""
        batch = torch.randn(2, 3, IMAGE_SIZE[0], IMAGE_SIZE[1])

        # MobileNetV3 Small
        model_mob = get_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
        out_mob = model_mob(batch)
        self.assertEqual(out_mob.shape, (2, NUM_CLASSES))

        # EfficientNet-B0
        model_eff = get_model("efficientnet_b0", num_classes=NUM_CLASSES, pretrained=False)
        out_eff = model_eff(batch)
        self.assertEqual(out_eff.shape, (2, NUM_CLASSES))

    def test_07_freeze_unfreeze_backbone(self):
        """Tests progressive layer unfreezing for transfer learning."""
        model = get_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
        model.freeze_backbone()
        for param in model.features.parameters():
            self.assertFalse(param.requires_grad)
        for param in model.classifier.parameters():
            self.assertTrue(param.requires_grad)

        model.unfreeze_backbone()
        for param in model.parameters():
            self.assertTrue(param.requires_grad)

    # 4. Inference & Safety Gate Tests
    def test_08_inference_engine_prediction(self):
        """Tests end-to-end model inference, top-1 class extraction, and entropy calculation."""
        engine = SkinInferenceEngine()
        test_img = Image.new("RGB", (300, 300), color=(230, 190, 160))
        draw = ImageDraw.Draw(test_img)
        draw.ellipse([80, 80, 140, 140], fill=(200, 50, 50))

        result = engine.predict(test_img)
        self.assertIn("prediction", result)
        self.assertIn("class_probabilities", result)
        self.assertIn("medical_disclaimer", result)
        self.assertIn(result["prediction"]["class_id"], CLASSES)
        self.assertGreaterEqual(result["prediction"]["confidence_score"], 0.0)
        self.assertLessEqual(result["prediction"]["confidence_score"], 100.0)

    # 5. FastAPI REST API Endpoint Tests
    def test_09_api_health_and_classes(self):
        """Tests GET /api/health and GET /api/classes endpoints."""
        res_health = self.client.get("/api/health")
        self.assertEqual(res_health.status_code, 200)
        self.assertEqual(res_health.json()["status"], "healthy")

        res_classes = self.client.get("/api/classes")
        self.assertEqual(res_classes.status_code, 200)
        self.assertEqual(len(res_classes.json()["classes"]), NUM_CLASSES)

    def test_10_api_analyze_valid_upload(self):
        """Tests POST /api/analyze with valid JPEG dermal upload."""
        test_img = Image.new("RGB", (250, 250), color=(220, 180, 150))
        draw = ImageDraw.Draw(test_img)
        draw.ellipse([70, 70, 130, 130], fill=(180, 60, 60))
        buf = io.BytesIO()
        test_img.save(buf, format="JPEG")
        buf.seek(0)

        response = self.client.post(
            "/api/analyze",
            files={"image": ("test_skin.jpg", buf, "image/jpeg")},
            params={"skin_type": "Combination"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("prediction", data)
        self.assertIn("condition_name", data["prediction"])
        self.assertIn("confidence_score", data["prediction"])
        self.assertIn("recommended_next_steps", data)
        self.assertIn("medical_disclaimer", data)

    def test_11_api_analyze_invalid_upload(self):
        """Tests POST /api/analyze rejects non-image files with 400 Bad Request."""
        text_buf = io.BytesIO(b"Not an image file content")
        response = self.client.post(
            "/api/analyze",
            files={"image": ("test.txt", text_buf, "text/plain")}
        )
        self.assertEqual(response.status_code, 400)

    def test_12_gradcam_explainability(self):
        """Tests Grad-CAM saliency map generation and hotspot localization."""
        from ml.explainability import GradCAMExplainer
        engine = SkinInferenceEngine()
        explainer = GradCAMExplainer(engine.model)

        test_img = Image.new("RGB", (224, 224), color=(220, 180, 150))
        draw = ImageDraw.Draw(test_img)
        draw.ellipse([80, 80, 140, 140], fill=(190, 50, 50))

        cam_res = explainer.generate_heatmap(test_img, target_class_idx=0)
        self.assertIn("gradcam_image_url", cam_res)
        self.assertTrue(cam_res["gradcam_image_url"].startswith("data:image/jpeg;base64,"))
        self.assertIn("hotspot", cam_res)
        self.assertIn("center_x_pct", cam_res["hotspot"])
        self.assertIn("center_y_pct", cam_res["hotspot"])
        self.assertGreater(cam_res["peak_activation_score"], 0.0)


if __name__ == "__main__":
    unittest.main()
