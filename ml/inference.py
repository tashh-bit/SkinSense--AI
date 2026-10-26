"""
SkinSense AI - Clinical Inference Engine & Safety Gating
Handles image quality validation, blur detection, deep learning inference,
confidence thresholding, and clinical safety disclaimers.
"""
from pathlib import Path
from typing import Dict, Any, Union, Optional
import io
import math
import numpy as np
from PIL import Image, ImageFilter, ImageStat
import torch
import torchvision.transforms as T

from ml.config import (
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, CLASSES, CLASS_DISPLAY_NAMES,
    CHECKPOINTS_DIR, CONFIDENCE_THRESHOLD, DEVICE, MIN_IMAGE_DIMENSION
)
from ml.model import get_model
from ml.explainability import GradCAMExplainer


class SkinInferenceEngine:
    """
    Production-ready inference wrapper for SkinSense AI model.
    """
    def __init__(self, checkpoint_path: Optional[Path] = None):
        self.device = DEVICE
        self.classes = CLASSES

        # Look for champion v2 model first
        if checkpoint_path is None:
            v2_ckpt = Path("models/skinsense_v2/best_model.pt")
            if v2_ckpt.exists():
                checkpoint_path = v2_ckpt
            else:
                mb_ckpt = CHECKPOINTS_DIR / "mobilenet_v3_small_best.pt"
                if mb_ckpt.exists():
                    checkpoint_path = mb_ckpt
                else:
                    available_ckpts = list(CHECKPOINTS_DIR.glob("*.pt"))
                    checkpoint_path = available_ckpts[0] if available_ckpts else None

        if checkpoint_path is None or not checkpoint_path.exists():
            raise FileNotFoundError(
                f"CRITICAL ERROR: Trained model weights file not found! Looked for models/skinsense_v2/best_model.pt. "
                "Silent random-weight initialization is strictly forbidden."
            )

        self.checkpoint_path = checkpoint_path
        self.model = None
        self.explainer = None
        self.architecture = "efficientnet_b0"
        self._load_model()

        # Deterministic inference transform
        self.transform = T.Compose([
            T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
            T.ToTensor(),
            T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])

    def _load_model(self):
        """Loads model weights from checkpoint."""
        file_size_mb = self.checkpoint_path.stat().st_size / (1024 * 1024)
        print(f"[*] Loading SkinSense model checkpoint from {self.checkpoint_path} ({file_size_mb:.2f} MB)...")
        ckpt = torch.load(self.checkpoint_path, map_location=self.device, weights_only=False)
        self.architecture = ckpt.get("architecture", "efficientnet_b0")
        if "classes" in ckpt:
            self.classes = ckpt["classes"]
        self.model = get_model(architecture=self.architecture, num_classes=len(self.classes), pretrained=False)
        self.model.load_state_dict(ckpt["model_state_dict"])
        self.model.to(self.device)
        self.model.eval()
        print(f"[+] Model Path:  {self.checkpoint_path}")
        print(f"[+] File Size:   {file_size_mb:.2f} MB")
        print(f"[+] Arch:        '{self.architecture}'")
        print(f"[+] Class List:  {self.classes}")
        print(f"[+] Class Order: {', '.join(f'{i}:{c}' for i, c in enumerate(self.classes))}")

        # Initialize Grad-CAM Explainer
        try:
            self.explainer = GradCAMExplainer(self.model)
            print("[+] Grad-CAM Saliency Explainer initialized.")
        except Exception as e:
            print(f"[!] Note: Grad-CAM Explainer could not be initialized: {e}")
            self.explainer = None

    def validate_image_quality(self, img: Image.Image) -> Dict[str, Any]:
        """
        Runs automated image quality checks:
        - Minimum dimensions check
        - Extreme darkness / underexposure check
        - Glare / overexposure check
        - Blurriness estimation via Laplacian variance
        """
        issues = []
        width, height = img.size

        # 1. Dimension Check
        if width < MIN_IMAGE_DIMENSION or height < MIN_IMAGE_DIMENSION:
            issues.append(f"Image resolution too low ({width}x{height}). Minimum is {MIN_IMAGE_DIMENSION}x{MIN_IMAGE_DIMENSION}.")

        # Convert to grayscale for illumination & blur checks
        gray_img = img.convert("L")
        stat = ImageStat.Stat(gray_img)
        mean_lum = stat.mean[0]

        # 2. Illumination Checks
        if mean_lum < 28:
            issues.append("Image is severely underexposed (too dark) for reliable epidermal texture extraction.")
        elif mean_lum > 235:
            issues.append("Image is overexposed with specular glare washing out skin features.")

        # 3. Blur Estimation using Laplacian Edge Filter
        edge_img = gray_img.filter(ImageFilter.FIND_EDGES)
        edge_stat = ImageStat.Stat(edge_img)
        edge_var = edge_stat.var[0]
        # In low-texture blurry photos, edge variance drops significantly
        is_blurry = edge_var < 35.0

        if is_blurry:
            issues.append("Image appears significantly blurred or out of focus. Fine dermal details may be lost.")

        return {
            "is_valid": len(issues) == 0,
            "issues": issues,
            "mean_luminance": round(mean_lum, 2),
            "edge_sharpness_score": round(edge_var, 2),
            "resolution": f"{width}x{height}"
        }

    def predict(self, image_input: Union[Image.Image, bytes, Path, str]) -> Dict[str, Any]:
        """
        Executes complete inference workflow:
        Input -> Quality Validation -> PyTorch Model -> Softmax Distribution -> Safety Gating -> Result Payload.
        """
        # Parse image
        if isinstance(image_input, (str, Path)):
            img = Image.open(image_input)
        elif isinstance(image_input, bytes):
            img = Image.open(io.BytesIO(image_input))
        elif isinstance(image_input, Image.Image):
            img = image_input
        else:
            raise TypeError("Unsupported image input format.")

        img = img.convert("RGB")

        # 1. Image Quality Assessment
        quality_report = self.validate_image_quality(img)

        # 2. Neural Forward Pass
        tensor = self.transform(img).unsqueeze(0).to(self.device)

        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1).squeeze(0).cpu().numpy()

        pred_idx = int(np.argmax(probs))
        top_prob = float(probs[pred_idx])
        pred_class = self.classes[pred_idx]

        # Compute Shannon Entropy for prediction uncertainty
        entropy = -sum([p * math.log(p + 1e-12) for p in probs])

        # All class probabilities mapped
        class_probabilities = {
            cls_name: round(float(probs[i]), 4)
            for i, cls_name in enumerate(self.classes)
        }

        # 3. Clinical Safety & Uncertainty Gate
        is_uncertain = (top_prob < CONFIDENCE_THRESHOLD) or (not quality_report["is_valid"])

        if is_uncertain:
            status_summary = "Uncertain / Clinical Review Recommended"
            if not quality_report["is_valid"]:
                primary_guidance = "Image quality checks detected potential issues (" + "; ".join(quality_report["issues"]) + "). Please recapture with bright, indirect daylight and clear focus."
            else:
                primary_guidance = f"The model's highest matching class confidence ({top_prob*100:.1f}%) is below our medical safety threshold ({CONFIDENCE_THRESHOLD*100:.0f}%). To avoid premature misclassification, we recommend an evaluation with a board-certified dermatologist."
        else:
            status_summary = "Screening Pattern Detected"
            primary_guidance = f"Preliminary analysis is consistent with {CLASS_DISPLAY_NAMES[pred_class]} patterns ({top_prob*100:.1f}% confidence match)."

        # 4. Generate Explainable AI Grad-CAM Saliency Heatmap
        gradcam_data = None
        if self.explainer is not None:
            try:
                gradcam_data = self.explainer.generate_heatmap(img, target_class_idx=pred_idx)
            except Exception as e:
                print(f"[!] Warning: Grad-CAM generation failed: {e}")

        # Clinical Condition Metadata Mapping
        clinical_payload = {
            "prediction": {
                "class_id": pred_class,
                "condition_name": CLASS_DISPLAY_NAMES[pred_class],
                "confidence_score": round(top_prob * 100, 1),
                "is_uncertain": is_uncertain,
                "status_summary": status_summary,
                "uncertainty_entropy": round(float(entropy), 4),
                "primary_guidance": primary_guidance
            },
            "class_probabilities": class_probabilities,
            "quality_report": quality_report,
            "gradcam": gradcam_data,
            "model_metadata": {
                "architecture": self.architecture,
                "num_classes": len(self.classes),
                "device": str(self.device)
            },
            "medical_disclaimer": (
                "SkinSense AI provides preliminary educational screening suggestions and is NOT a definitive "
                "medical diagnosis. Diagnostic confirmation and clinical treatment require direct consultation "
                "with a qualified, licensed dermatologist."
            )
        }

        return clinical_payload
