"""
SkinSense AI - Clinical Inference Engine (v2)
Features:
- Single-instance lifecycle management with zero-latency warm-up
- Temperature scaling confidence calibration
- Test-Time Augmentation (TTA) with multi-crop and horizontal flip averaging
- Grad-CAM visual explainability overlay & salient region bounding box localization
- Out-of-Distribution (OOD) and uncertainty safety gating
- Multi-capture temporal averaging mode for live camera stability
- Non-blocking threadpool execution
"""                                                    
import io
import os
import json
import time
import base64
import asyncio
from pathlib import Path
from typing import Dict, Any, Union, Optional, List, Tuple
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
import cv2
import matplotlib.cm as cm

try:
    import torch
    import torch.nn as nn
    import torchvision.transforms as T
    from ml.model import get_model, ModelWithTemperature
    from ml.explainability import GradCAMExplainer
    TORCH_AVAILABLE = True
except ImportError:
    torch = None  # type: ignore
    nn = None  # type: ignore
    T = None  # type: ignore
    get_model = None  # type: ignore
    ModelWithTemperature = None  # type: ignore
    GradCAMExplainer = None  # type: ignore
    TORCH_AVAILABLE = False

from app.core.config import settings
from app.schemas.analysis import TopPrediction, RegionBox, QualityReport, LegacyPrediction
from app.services.quality_service import quality_service
from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD,
    MODELS_V3_DIR, MODELS_V2_DIR, CHECKPOINTS_DIR, DEVICE 
)


class ClinicalInferenceService:
    def __init__(self):
        self.device = DEVICE
        self.classes = CLASSES
        self.model: Optional[Any] = None
        self.onnx_net: Optional[Any] = None
        self.backend: str = "onnx" if (os.environ.get("INFERENCE_BACKEND", "").lower() == "onnx" or not TORCH_AVAILABLE) else "pytorch"
        self.explainer: Optional[Any] = None
        self.temperature: float = 1.0
        self.architecture: str = "efficientnet_b0"
        self.model_version: str = "v3.0.0"
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.is_ready: bool = False

        if TORCH_AVAILABLE and T is not None:
            self.base_transform = T.Compose([
                T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
                T.ToTensor(),
                T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
            ])
            self.tta_transforms = [
                T.Compose([
                    T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
                    T.ToTensor(),
                    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
                ]),
                T.Compose([
                    T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
                    T.RandomHorizontalFlip(p=1.0),
                    T.ToTensor(),
                    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
                ]),
                T.Compose([
                    T.Resize((int(IMAGE_SIZE[0] * 1.05), int(IMAGE_SIZE[1] * 1.05)), interpolation=T.InterpolationMode.BICUBIC),
                    T.CenterCrop(IMAGE_SIZE),
                    T.ToTensor(),
                    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
                ])
            ]
        else:
            self.base_transform = None
            self.tta_transforms = []

    def _preprocess_onnx(self, pil_img: Image.Image, variant: str = "base") -> np.ndarray:
        """Pure Pillow/NumPy preprocessing matching PyTorch TTA transforms."""
        w, h = IMAGE_SIZE
        if variant == "flip":
            img = pil_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT).resize((w, h), Image.Resampling.BICUBIC)
        elif variant == "zoom":
            zw, zh = int(w * 1.05), int(h * 1.05)
            resized = pil_img.resize((zw, zh), Image.Resampling.BICUBIC)
            left, top = (zw - w) // 2, (zh - h) // 2
            img = resized.crop((left, top, left + w, top + h))
        else:
            img = pil_img.resize((w, h), Image.Resampling.BICUBIC)

        arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
        mean = np.array(IMAGENET_MEAN, dtype=np.float32)
        std = np.array(IMAGENET_STD, dtype=np.float32)
        arr = (arr - mean) / std
        return np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)

    @staticmethod
    def _softmax_np(logits: np.ndarray) -> np.ndarray:
        e = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
        return e / np.sum(e, axis=-1, keepdims=True)

    def _generate_onnx_saliency(self, rgb_pil: Image.Image, target_class_idx: int, base_logits: np.ndarray) -> Dict[str, Any]:
        """Generates low-RAM 5x5 occlusion saliency heatmap and hotspot compatible with Grad-CAM output."""
        x = self._preprocess_onnx(rgb_pil, "base")
        grid, patch = 5, 44
        saliency = np.zeros((grid, grid), dtype=np.float32)
        base_score = float(base_logits[target_class_idx])

        for r in range(grid):
            for c in range(grid):
                occ = x.copy()
                occ[0, :, r * patch:(r + 1) * patch, c * patch:(c + 1) * patch] = 0.0
                self.onnx_net.setInput(occ)
                occ_logits = self.onnx_net.forward()[0]
                saliency[r, c] = max(0.0, base_score - float(occ_logits[target_class_idx]))

        max_val = float(np.max(saliency))
        if max_val > 1e-8:
            saliency = saliency / max_val
        cam_norm = cv2.resize(saliency, (IMAGE_SIZE[0], IMAGE_SIZE[1]), interpolation=cv2.INTER_CUBIC)
        cam_norm = np.clip(cam_norm, 0.0, 1.0)

        # Render blended heatmap overlay matching GradCAMExplainer format
        orig_resized = np.asarray(rgb_pil.resize(IMAGE_SIZE, Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        colormap = cm.get_cmap("jet")(cam_norm)[:, :, :3].astype(np.float32)
        blended = np.clip(0.62 * orig_resized + 0.38 * colormap, 0.0, 1.0)
        blended_uint8 = (blended * 255).astype(np.uint8)
        bgr_out = cv2.cvtColor(blended_uint8, cv2.COLOR_RGB2BGR)
        _, buf = cv2.imencode(".jpg", bgr_out, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        data_uri = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

        peak_idx = np.unravel_index(int(np.argmax(cam_norm)), cam_norm.shape)
        cy_pct = round(float(peak_idx[0]) / IMAGE_SIZE[1] * 100.0, 1)
        cx_pct = round(float(peak_idx[1]) / IMAGE_SIZE[0] * 100.0, 1)

        return {
            "gradcam_image_url": data_uri,
            "cam_norm": cam_norm,
            "hotspot": {"center_x_pct": cx_pct, "center_y_pct": cy_pct, "radius_pct": 18.0},
        }

    def load_model(self, checkpoint_path: Optional[Path] = None):
        """Loads neural model weights (PyTorch or ONNX depending on INFERENCE_BACKEND)."""
        if self.backend == "onnx":
            onnx_path = MODELS_V3_DIR / "model.onnx"
            model_dir = MODELS_V3_DIR
            self.model_version = "v3.0.0"
            if not onnx_path.exists():
                onnx_path = MODELS_V2_DIR / "model.onnx"
                model_dir = MODELS_V2_DIR
                self.model_version = "v2.0.0"
            if not onnx_path.exists():
                raise FileNotFoundError(f"CRITICAL ERROR: ONNX model not found at {MODELS_V3_DIR / 'model.onnx'}")

            class_file = model_dir / "class_names.json"
            if class_file.exists():
                self.classes = json.loads(class_file.read_text(encoding="utf-8"))
            temp_file = model_dir / "temperature_scaling.json"
            if temp_file.exists():
                self.temperature = float(json.loads(temp_file.read_text(encoding="utf-8")).get("optimal_temperature", 1.0))

            self.architecture = "efficientnet_b0"
            self.onnx_net = cv2.dnn.readNetFromONNX(str(onnx_path))
            self.warmup()
            self.is_ready = True
            file_size_mb = onnx_path.stat().st_size / (1024 * 1024)
            print(f"[+] ONNX Model Loaded: {onnx_path} ({file_size_mb:.2f} MB) | Temp={self.temperature:.3f}")
            return
        if checkpoint_path is None:
            # Check v3 models first
            v3_ckpt = MODELS_V3_DIR / "best_model.pt"
            v2_ckpt = MODELS_V2_DIR / "best_model.pt"
            if v3_ckpt.exists():
                checkpoint_path = v3_ckpt
                self.model_version = "v3.0.0"
            elif v2_ckpt.exists():
                checkpoint_path = v2_ckpt
                self.model_version = "v2.0.0"
            else:
                # Check checkpoints directory
                mb_ckpt = CHECKPOINTS_DIR / "mobilenet_v3_small_best.pt"
                eff_ckpt = CHECKPOINTS_DIR / "efficientnet_b0_best.pt"
                if mb_ckpt.exists():
                    checkpoint_path = mb_ckpt
                    self.model_version = "v2.0.0"
                elif eff_ckpt.exists():
                    checkpoint_path = eff_ckpt
                    self.model_version = "v2.0.0"

        if checkpoint_path is None or not checkpoint_path.exists():
            raise FileNotFoundError(
                f"CRITICAL ERROR: Trained weights file not found! Looked at: {MODELS_V3_DIR / 'best_model.pt'} and {MODELS_V2_DIR / 'best_model.pt'}. "
                "Silent random-weight initialization is strictly forbidden. Server startup aborted."
            )

        file_size_mb = checkpoint_path.stat().st_size / (1024 * 1024)
        print(f"[*] Loading SkinSense inference model from {checkpoint_path} ({file_size_mb:.2f} MB)...")
        ckpt = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
        self.architecture = ckpt.get("architecture", "mobilenet_v3_small")
        if "classes" in ckpt:
            self.classes = ckpt["classes"]
        self.temperature = float(ckpt.get("temperature", 1.0))

        base_model = get_model(architecture=self.architecture, num_classes=len(self.classes), pretrained=False)
        base_model.load_state_dict(ckpt["model_state_dict"])
        base_model.to(self.device)
        base_model.eval()

        self.model = base_model

        # Initialize Grad-CAM Explainer
        try:
            self.explainer = GradCAMExplainer(self.model)
        except Exception as e:
            print(f"[!] Warning: Grad-CAM initialization note: {e}")
            self.explainer = None

        # Perform Warm-Up Call
        self.warmup()
        self.is_ready = True
        print(f"[+] Model Path:  {checkpoint_path}")
        print(f"[+] File Size:   {file_size_mb:.2f} MB")
        print(f"[+] Arch:        '{self.architecture}'")
        print(f"[+] Class List:  {self.classes}")
        print(f"[+] Class Order: {', '.join(f'{i}:{c}' for i, c in enumerate(self.classes))}")
        print(f"[+] Calibrated Temp (T): {self.temperature:.3f}")

    def warmup(self):
        """Executes dummy inference pass to prime JIT/ONNX caches."""
        if self.backend == "onnx" and self.onnx_net is not None:
            dummy = np.zeros((1, 3, IMAGE_SIZE[0], IMAGE_SIZE[1]), dtype=np.float32)
            self.onnx_net.setInput(dummy)
            _ = self.onnx_net.forward()
            return
        if self.model is not None and TORCH_AVAILABLE:
            dummy = torch.randn(1, 3, IMAGE_SIZE[0], IMAGE_SIZE[1], device=self.device)
            with torch.no_grad():
                _ = self.model(dummy)

    def _extract_saliency_regions(
        self,
        heatmap_arr: np.ndarray,
        threshold: float = 0.55
    ) -> List[RegionBox]:
        """
        Extracts localized bounding box coordinates from Grad-CAM activation peaks.
        Returns normalized coordinates [0.0, 1.0] for the UI scanning boxes.
        """
        regions: List[RegionBox] = []
        if heatmap_arr is None or heatmap_arr.size == 0:
            return regions

        h, w = heatmap_arr.shape[:2]
        # Binarize high-attention zones
        _, thresh = cv2.threshold((heatmap_arr * 255).astype(np.uint8), int(threshold * 255), 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > (w * h * 0.015):  # Ignore tiny noise spots
                x, y, bw, bh = cv2.boundingRect(cnt)
                regions.append(RegionBox(
                    x=round(x / w, 4),
                    y=round(y / h, 4),
                    width=round(bw / w, 4),
                    height=round(bh / h, 4),
                    label="Active Dermal Focus",
                    score=round(float(np.mean(heatmap_arr[y:y+bh, x:x+bw])), 3)
                ))

        
        regions = sorted(regions, key=lambda r: r.score, reverse=True)[:3]
        return regions

    def predict(
        self,
        image_input: Union[Image.Image, bytes, str],
        use_tta: bool = True
    ) -> Dict[str, Any]:
        """
        Synchronous inference pipeline:
        1. Decode and validate quality
        2. Skin ROI detection and illumination normalization
        3. Multi-view Test-Time Augmentation (TTA) forward pass
        4. Temperature-calibrated confidence computation
        5. Out-of-Distribution uncertainty safety gating
        6. Grad-CAM saliency extraction
        """
        start_time = time.perf_counter()

        # 1. Parse Image Input
        if isinstance(image_input, bytes):
            pil_img = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, (str, Path)):
            pil_img = Image.open(image_input).convert("RGB")
        elif isinstance(image_input, Image.Image):
            pil_img = image_input.convert("RGB")
        else:
            raise ValueError("Unsupported image input type.")

        # 2. Quality Gate
        quality = quality_service.evaluate_quality(pil_img)
        if not quality.is_valid:
            # Low Quality handling
            inference_ms = round((time.perf_counter() - start_time) * 1000, 2)
            fallback_pred = [
                TopPrediction(
                    condition_id="other",
                    condition_name="Optical Quality Gate Warning",
                    confidence=0.0,
                    calibrated_confidence=0.0
                )
            ]
            return {
                "status": "low_quality",
                "condition": "Inconclusive (Quality Gate)",
                "condition_id": "other",
                "confidence": 0.0,
                "calibrated_confidence": 0.0,
                "is_uncertain": True,
                "top_predictions": fallback_pred,
                "quality": quality,
                "heatmap": None,
                "regions": [],
                "model_version": self.model_version,
                "inference_ms": inference_ms,
                "class_probabilities": {cls: 0.0 for cls in self.classes},
                "cam_norm": None
            }

        # 3. Detect Skin Region & Bounding Boxes
        _, skin_regions = quality_service.detect_and_normalize_skin(pil_img)
        rgb_pil = pil_img.convert("RGB")

        # 4. Neural Model Inference (with TTA)
        base_logits_np = None
        if self.backend == "onnx":
            if self.onnx_net is None:
                raise RuntimeError("ONNX model is not loaded. Ensure model.onnx is present.")
            if use_tta:
                t_logits = []
                for variant in ("base", "flip", "zoom"):
                    self.onnx_net.setInput(self._preprocess_onnx(rgb_pil, variant))
                    t_logits.append(self.onnx_net.forward()[0])
                base_logits_np = t_logits[0]
                logits_np = np.mean(np.stack(t_logits, axis=0), axis=0)
            else:
                self.onnx_net.setInput(self._preprocess_onnx(rgb_pil, "base"))
                logits_np = self.onnx_net.forward()[0]
                base_logits_np = logits_np

            raw_probs = self._softmax_np(logits_np)
            effective_temp = min(1.0, max(0.1, self.temperature))
            calibrated_probs = self._softmax_np(logits_np / effective_temp)
        else:
            if self.model is None:
                raise RuntimeError("Neural model is not loaded. Ensure weights are present.")

            self.model.eval()
            with torch.no_grad():
                if use_tta:
                    t_logits = []
                    for tf in self.tta_transforms:
                        inp = tf(rgb_pil).unsqueeze(0).to(self.device)
                        out = self.model(inp)
                        t_logits.append(out)
                    logits = torch.mean(torch.stack(t_logits), dim=0)
                else:
                    inp = self.base_transform(rgb_pil).unsqueeze(0).to(self.device)
                    logits = self.model(inp)

                # Raw probabilities
                raw_probs = torch.softmax(logits, dim=1).squeeze(0).cpu().numpy()

                # Calibrated probabilities (temperature bounded <= 1.0 to prevent artificial probability compression)
                effective_temp = min(1.0, max(0.1, self.temperature))
                calibrated_logits = logits / effective_temp
                calibrated_probs = torch.softmax(calibrated_logits, dim=1).squeeze(0).cpu().numpy()

        # 5. Class Probabilities Dictionary
        class_probs = {cls: round(float(calibrated_probs[i]), 4) for i, cls in enumerate(self.classes)}
        sorted_indices = np.argsort(calibrated_probs)[::-1]

        top_1_idx = int(sorted_indices[0])
        top_2_idx = int(sorted_indices[1]) if len(sorted_indices) > 1 else top_1_idx

        top_1_cls = self.classes[top_1_idx]
        top_1_conf = float(raw_probs[top_1_idx]) * 100.0
        top_1_cal_conf = float(calibrated_probs[top_1_idx]) * 100.0

        top_2_cal_conf = float(calibrated_probs[top_2_idx]) * 100.0 if top_2_idx != top_1_idx else 0.0

        # Build Top 3 Predictions
        top_predictions: List[TopPrediction] = []
        for rank in range(min(3, len(sorted_indices))):
            idx = int(sorted_indices[rank])
            c_name = self.classes[idx]
            top_predictions.append(TopPrediction(
                condition_id=c_name,
                condition_name=CLASS_DISPLAY_NAMES.get(c_name, c_name.title()),
                confidence=round(float(raw_probs[idx]) * 100.0, 1),
                calibrated_confidence=round(float(calibrated_probs[idx]) * 100.0, 1)
            ))

        
        is_uncertain = False
        status = "ok"

        # Check 1: Top confidence below safety threshold (< 20% on 8-class distribution)
        if (top_1_cal_conf / 100.0) < settings.CONFIDENCE_SAFETY_THRESHOLD:
            is_uncertain = True
            status = "uncertain"

        # Check 2: Top 2 probabilities virtually identical (margin < 3% and top-1 < 25%)
        elif abs(top_1_cal_conf - top_2_cal_conf) < (settings.TOP_MARGIN_UNCERTAIN_DELTA * 100) and top_1_cal_conf < 25.0:
            is_uncertain = True
            status = "uncertain"

        # Check 3: Predicted class is 'other' (non-skin or fallback)
        elif top_1_cls == "other":
            is_uncertain = True
            status = "uncertain"

        # 7. Grad-CAM / ONNX Occlusion Heatmap & Saliency Regions
        heatmap_data_uri = None
        saliency_regions = []
        cam_norm_arr = None

        if self.backend == "onnx" and self.onnx_net is not None and base_logits_np is not None:
            try:
                cam_res = self._generate_onnx_saliency(rgb_pil, top_1_idx, base_logits_np)
                heatmap_data_uri = cam_res.get("gradcam_image_url")
                cam_norm_arr = cam_res.get("cam_norm")
                hotspot = cam_res.get("hotspot", {})
                if hotspot:
                    cx = hotspot.get("center_x_pct", 50.0) / 100.0
                    cy = hotspot.get("center_y_pct", 50.0) / 100.0
                    rad = hotspot.get("radius_pct", 15.0) / 100.0
                    saliency_regions.append(RegionBox(
                        x=round(max(0.0, cx - rad), 4),
                        y=round(max(0.0, cy - rad), 4),
                        width=round(min(1.0, rad * 2), 4),
                        height=round(min(1.0, rad * 2), 4),
                        label=f"Clinical Focus ({top_1_cls.title()})",
                        score=round(top_1_conf / 100.0, 2)
                    ))
            except Exception as e:
                print(f"[!] ONNX saliency computation note: {e}")
        elif self.explainer is not None:
            try:
                cam_res = self.explainer.generate_heatmap(rgb_pil, target_class_idx=top_1_idx)
                heatmap_data_uri = cam_res.get("gradcam_image_url")
                cam_norm_arr = cam_res.get("cam_norm")

                hotspot = cam_res.get("hotspot", {})
                if hotspot:
                    cx = hotspot.get("center_x_pct", 50.0) / 100.0
                    cy = hotspot.get("center_y_pct", 50.0) / 100.0
                    rad = hotspot.get("radius_pct", 15.0) / 100.0
                    saliency_regions.append(RegionBox(
                        x=round(max(0.0, cx - rad), 4),
                        y=round(max(0.0, cy - rad), 4),
                        width=round(min(1.0, rad * 2), 4),
                        height=round(min(1.0, rad * 2), 4),
                        label=f"Clinical Focus ({top_1_cls.title()})",
                        score=round(top_1_conf / 100.0, 2)
                    ))
            except Exception as e:
                print(f"[!] Grad-CAM computation note: {e}")

        # Combine detected skin region and saliency boxes 
        combined_regions = saliency_regions if saliency_regions else skin_regions

        inference_ms = round((time.perf_counter() - start_time) * 1000, 2)

        return {
            "status": status,
            "condition": CLASS_DISPLAY_NAMES.get(top_1_cls, top_1_cls.title()),
            "condition_id": top_1_cls,
            "confidence": round(top_1_conf, 1),
            "calibrated_confidence": round(top_1_cal_conf, 1),
            "is_uncertain": is_uncertain,
            "top_predictions": top_predictions,
            "quality": quality,
            "heatmap": heatmap_data_uri,
            "regions": combined_regions,
            "model_version": self.model_version,
            "inference_ms": inference_ms,
            "class_probabilities": class_probs,
            "cam_norm": cam_norm_arr
        }

    async def predict_async(
        self,
        image_input: Union[Image.Image, bytes, str],
        use_tta: bool = True
    ) -> Dict[str, Any]:
        """Runs synchronous inference in threadpool to guarantee non-blocking async execution."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self.executor, self.predict, image_input, use_tta)

    async def predict_multi_captures_async(
        self,
        image_inputs: List[Union[Image.Image, bytes]],
        use_tta: bool = True
    ) -> Dict[str, Any]:
        """
        Live Camera Multi-Capture Mode:
        Averages probabilities across 3 distinct frames to stabilize optical noise.
        """
        if not image_inputs:
            raise ValueError("No images provided for multi-capture mode.")
        if len(image_inputs) == 1:
            return await self.predict_async(image_inputs[0], use_tta)

        results = []
        for img in image_inputs[:3]:
            res = await self.predict_async(img, use_tta)
            results.append(res)

        # Average probabilities
        valid_results = [r for r in results if r["status"] != "low_quality"]
        if not valid_results:
            return results[0]

        avg_probs = {cls: 0.0 for cls in self.classes}
        for r in valid_results:
            for cls, p in r["class_probabilities"].items():
                avg_probs[cls] += p / len(valid_results)

        # Champion class from averaged probabilities
        best_cls = max(avg_probs, key=avg_probs.get)
        base_res = valid_results[0].copy()
        base_res["condition_id"] = best_cls
        base_res["condition"] = CLASS_DISPLAY_NAMES.get(best_cls, best_cls.title())
        base_res["calibrated_confidence"] = round(avg_probs[best_cls] * 100.0, 1)
        base_res["class_probabilities"] = {k: round(v, 4) for k, v in avg_probs.items()}
        return base_res 


inference_service = ClinicalInferenceService()
