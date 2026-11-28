"""
SkinSense AI - Explainable AI (Grad-CAM Saliency Maps)
Computes Gradient-weighted Class Activation Mapping for MobileNetV3 and EfficientNet-B0
to visually highlight dermatological regions of interest (papules, scaling, erythema).
"""
from typing import Dict, Any, Optional, Tuple, Union
import io
import base64
import numpy as np
from PIL import Image
import matplotlib.cm as cm
import torch
import torch.nn.functional as F

from ml.config import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, DEVICE


class GradCAMExplainer:
    """
    Grad-CAM saliency generator for SkinSense AI convolutional classifiers.
    """
    def __init__(self, model: torch.nn.Module, target_layer: Optional[torch.nn.Module] = None):
        self.model = model
        self.model.eval()

        if target_layer is None:
            # Default to the final convolutional feature layer of SkinClassifier
            if hasattr(self.model, "features"):
                self.target_layer = self.model.features[-1]
            else:
                raise ValueError("Target convolutional layer could not be automatically resolved.")
        else:
            self.target_layer = target_layer

    def generate_heatmap(
        self,
        image_input: Union[Image.Image, bytes],
        target_class_idx: Optional[int] = None,
        alpha: float = 0.45
    ) -> Dict[str, Any]:
        """
        Generates Grad-CAM activation heatmap overlaid on the input dermal image.
        Returns base64 data URL, focus region coordinates, and intensity summary.
        """
        # Parse image
        if isinstance(image_input, bytes):
            img_pil = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, Image.Image):
            img_pil = image_input.convert("RGB")
        else:
            raise TypeError("Unsupported image input type for Grad-CAM.")

        orig_w, orig_h = img_pil.size
        # Resize to standard model input dimensions
        resized_pil = img_pil.resize(IMAGE_SIZE, Image.Resampling.BILINEAR)

        # Convert to normalized PyTorch tensor
        img_arr = np.array(resized_pil, dtype=np.float32) / 255.0
        norm_arr = (img_arr - np.array(IMAGENET_MEAN, dtype=np.float32)) / np.array(IMAGENET_STD, dtype=np.float32)
        tensor = torch.tensor(norm_arr.transpose(2, 0, 1), dtype=torch.float32).unsqueeze(0).to(DEVICE)

        activations = []
        def forward_hook(module, inp, out):
            activations.append(out)

        hook = self.target_layer.register_forward_hook(forward_hook)

        # Forward pass
        logits = self.model(tensor)
        if target_class_idx is None:
            target_class_idx = int(logits.argmax(dim=1).item())

        score = logits[0, target_class_idx]

        # Compute gradient of target score with respect to target feature activations
        feature_maps = activations[0]
        grads = torch.autograd.grad(score, feature_maps, retain_graph=False)[0]

        # Global average pool the gradients
        weights = grads.mean(dim=(2, 3), keepdim=True)

        # Compute weighted sum of feature maps followed by ReLU
        cam = (weights * feature_maps).sum(dim=1, keepdim=True)
        cam = F.relu(cam)

        # Upsample CAM to original image size
        cam_upsampled = F.interpolate(
            cam,
            size=(orig_h, orig_w),
            mode="bilinear",
            align_corners=False
        ).squeeze().detach().cpu().numpy()

        hook.remove()

        # Normalize CAM to [0, 1]
        cam_min, cam_max = cam_upsampled.min(), cam_upsampled.max()
        if cam_max > cam_min:
            cam_norm = (cam_upsampled - cam_min) / (cam_max - cam_min)
        else:
            cam_norm = np.zeros_like(cam_upsampled)

        # Apply colormap (Jet / Turbo for vibrant thermal gradients)
        try:
            import matplotlib
            cmap = matplotlib.colormaps["turbo"]
        except Exception:
            cmap = cm.get_cmap("turbo") if hasattr(cm, "get_cmap") else cm.turbo

        heatmap = cmap(cam_norm)[:, :, :3]  # Strip alpha channel, keep RGB in [0, 1]
        heatmap_uint8 = (heatmap * 255).astype(np.uint8)

        # Alpha-blend with original image
        orig_np = np.array(img_pil, dtype=np.float32)
        blended = (1.0 - alpha) * orig_np + alpha * (heatmap_uint8.astype(np.float32))
        blended = np.clip(blended, 0, 255).astype(np.uint8)
        blended_pil = Image.fromarray(blended)

        # Compute hotspot bounding box / centroid
        threshold = 0.65
        hotspot_mask = cam_norm > threshold
        if np.any(hotspot_mask):
            y_indices, x_indices = np.where(hotspot_mask)
            center_x = round(float(np.mean(x_indices)) / orig_w * 100, 1)
            center_y = round(float(np.mean(y_indices)) / orig_h * 100, 1)
            radius = round(float(np.std(x_indices) + np.std(y_indices)) / 2 / orig_w * 100, 1)
        else:
            center_x, center_y, radius = 50.0, 50.0, 15.0

        # Encode blended image to Base64 JPEG
        buf = io.BytesIO()
        blended_pil.save(buf, format="JPEG", quality=85)
        b64_data = base64.b64encode(buf.getvalue()).decode("utf-8")
        gradcam_url = f"data:image/jpeg;base64,{b64_data}"

        return {
            "gradcam_image_url": gradcam_url,
            "target_class_idx": target_class_idx,
            "hotspot": {
                "center_x_pct": center_x,
                "center_y_pct": center_y,
                "estimated_radius_pct": max(8.0, radius)
            },
            "peak_activation_score": round(float(cam_max), 4),
            "cam_norm": cam_norm
        }
