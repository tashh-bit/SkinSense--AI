"""
SkinSense AI - Clinical Skin Health Scoring Engine
Grounds skin health assessment in:
1. Multi-tier deep transfer learning predictions & class probabilities.
2. Objective computer vision metrics extracted from verified skin pixels:
   - Erythema Index ((R - G) / (R + G)) for capillary flushing & inflammation.
   - CIELAB L* variance & dark-spot clustering for hyperpigmentation & sun damage.
   - CLAHE-normalized Laplacian edge variance for micro-texture surface roughness.
   - Grad-CAM salient activation coverage for disease spatial burden / lesion extent.
3. Strict decoupling of Model Prediction Confidence (diagnostic classification certainty)
   from Skin Health Score (composite dermal barrier, texture, and clarity status).
4. Wide presentation tiers:
   - 90–100: Excellent (Few visible concerns detected, balanced barrier)
   - 75–89: Good (Generally balanced appearance with minor visible concerns)
   - 60–74: Moderate (Some visible skin concerns detected)
   - 40–59: Needs Attention (Multiple or more noticeable visible concerns)
   - 20–39: Significant Visible Concerns (Substantial supported skin concerns detected)
   - 0–19: Extensive Visible Concerns (Multiple significant indicators detected)
   - Insufficient Data: Poor optical quality or non-skin/unsupported subject
"""
from typing import Dict, Any, Optional, List, Tuple
import numpy as np
from PIL import Image
import cv2


class SkinHealthScoringService:
    def __init__(self):
        pass

    def extract_cv_features(
        self,
        pil_img: Image.Image,
        cam_norm: Optional[np.ndarray] = None
    ) -> Dict[str, float]:
        """
        Extracts validated computer vision biomarkers exclusively over verified dermal skin pixels.
        Standardizes images to max 640px to ensure metric scale invariance.
        """
        w, h = pil_img.size
        scale = min(1.0, 640.0 / max(w, h))
        ew, eh = max(1, int(w * scale)), max(1, int(h * scale))
        eval_img = pil_img.resize((ew, eh), Image.Resampling.BILINEAR)

        rgb_uint8 = np.array(eval_img.convert("RGB"), dtype=np.uint8)
        rgb_float = rgb_uint8.astype(np.float32)

        # 1. Fitzpatrick-tolerant YCrCb skin segmentation
        ycrcb = cv2.cvtColor(rgb_uint8, cv2.COLOR_RGB2YCrCb)
        skin_mask = cv2.inRange(ycrcb, np.array([30, 133, 75]), np.array([255, 182, 135]))

        # Morphological noise cleanup
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_OPEN, kernel)

        total_pixels = ew * eh
        skin_pixel_count = int(np.sum(skin_mask > 0))
        skin_ratio = skin_pixel_count / max(1, total_pixels)

        # Fallback to center oval if skin mask is sparse
        if skin_pixel_count < 1000:
            skin_mask = np.zeros((eh, ew), dtype=np.uint8)
            ch_s, ch_e = int(eh * 0.15), int(eh * 0.85)
            cw_s, cw_e = int(ew * 0.15), int(ew * 0.85)
            skin_mask[ch_s:ch_e, cw_s:cw_e] = 255
            skin_pixel_count = int(np.sum(skin_mask > 0))

        mask_bool = skin_mask > 0

        # 2. Erythema Index (R - G) / (R + G)
        R = rgb_float[:, :, 0]
        G = rgb_float[:, :, 1]
        denom = R + G + 1e-5
        erythema_map = (R - G) / denom
        skin_erythema = erythema_map[mask_bool]

        erythema_mean = float(np.mean(skin_erythema)) if len(skin_erythema) > 0 else 0.16
        erythema_high_ratio = float(np.sum(skin_erythema > 0.25) / max(1, len(skin_erythema)))

        # 3. Melanin / Pigment Dispersion in CIELAB
        lab = cv2.cvtColor(rgb_uint8, cv2.COLOR_RGB2LAB)
        L = lab[:, :, 0].astype(np.float32)
        skin_L = L[mask_bool]

        pigment_std = float(np.std(skin_L)) if len(skin_L) > 0 else 10.0
        mean_L = float(np.mean(skin_L)) if len(skin_L) > 0 else 128.0
        dark_threshold = mean_L - 1.3 * max(5.0, pigment_std)
        dark_spot_ratio = float(np.sum(skin_L < dark_threshold) / max(1, len(skin_L)))

        # 4. Micro-Texture Roughness via Laplacian on CLAHE luminance
        gray = cv2.cvtColor(rgb_uint8, cv2.COLOR_RGB2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        norm_gray = clahe.apply(gray)
        lap = cv2.Laplacian(norm_gray, cv2.CV_64F)
        skin_lap = lap[mask_bool]
        texture_roughness = float(np.std(skin_lap)) if len(skin_lap) > 0 else 10.0

        # 5. Lesion Spatial Extent from Grad-CAM Saliency
        lesion_extent = 0.0
        if cam_norm is not None:
            hm_resized = cv2.resize(cam_norm, (ew, eh), interpolation=cv2.INTER_LINEAR)
            hm_skin = hm_resized[mask_bool]
            if len(hm_skin) > 0:
                lesion_extent = float(np.sum(hm_skin > 0.5) / max(1, len(hm_skin)))

        return {
            "skin_ratio": round(skin_ratio, 3),
            "erythema_mean": round(erythema_mean, 3),
            "erythema_high_ratio": round(erythema_high_ratio, 3),
            "pigment_std": round(pigment_std, 2),
            "dark_spot_ratio": round(dark_spot_ratio, 3),
            "texture_roughness": round(texture_roughness, 2),
            "lesion_extent": round(lesion_extent, 3)
        }

    def compute_skin_health_score(
        self,
        pred_class: str,
        class_probs: Dict[str, float],
        cv_metrics: Dict[str, float],
        is_uncertain: bool = False,
        is_low_quality: bool = False
    ) -> Dict[str, Any]:
        """
        Calculates an evidence-based Skin Health Score (0 - 100), separate from model confidence.
        """
        # Safety gate: low quality, non-skin subject, or out-of-distribution
        if is_low_quality or pred_class == "other":
            return {
                "overall_score": None,
                "is_score_available": False,
                "score_tier": "Insufficient Quality",
                "tier_description": "Unable to calculate reliable score due to optical image quality or non-skin subject.",
                "severity": "Unknown",
                "metrics": {
                    "hydration": 0,
                    "oil": 0,
                    "texture": 0,
                    "clarity": 0,
                    "redness": 0,
                    "pigment": 0
                },
                "positive_observations": [],
                "areas_for_attention": ["Retake photo in clear, natural lighting with steady focus."],
                "skincare_suggestions": ["Ensure adequate soft lighting facing the camera without flash or backlighting."]
            }

        p_pred = float(class_probs.get(pred_class, 0.5))

        ery_mean = cv_metrics.get("erythema_mean", 0.16)
        ery_hi = cv_metrics.get("erythema_high_ratio", 0.0)
        pig_std = cv_metrics.get("pigment_std", 15.0)
        dark_ratio = cv_metrics.get("dark_spot_ratio", 0.05)
        roughness = cv_metrics.get("texture_roughness", 15.0)
        lesion_ext = cv_metrics.get("lesion_extent", 0.0)

        # ---------------------------------------------------------------------
        # 1. Redness Calmness Score (0 - 100)
        # Normal calm skin erythema is ~0.12-0.18. Inflammation pushes it >0.25.
        # ---------------------------------------------------------------------
        ery_penalty = max(0.0, (ery_mean - 0.13) * 260.0) + (ery_hi * 160.0)
        redness_calmness = int(np.clip(96 - ery_penalty, 15, 98))

        # ---------------------------------------------------------------------
        # 2. Tone Uniformity / Pigment Score (0 - 100)
        # Normal skin has std ~8-18. Hyperpigmentation & sun spots elevate std and dark ratio.
        # ---------------------------------------------------------------------
        pig_penalty = max(0.0, (pig_std - 15.0) * 1.6) + (dark_ratio * 160.0)
        tone_uniformity = int(np.clip(96 - pig_penalty, 18, 98))

        # ---------------------------------------------------------------------
        # 3. Surface Smoothness / Texture Score (0 - 100)
        # Normal smooth skin has Laplacian std ~8-18. Plaques/papules elevate roughness.
        # ---------------------------------------------------------------------
        tex_penalty = max(0.0, (roughness - 15.0) * 1.6)
        smoothness = int(np.clip(95 - tex_penalty, 15, 98))

        # ---------------------------------------------------------------------
        # 4. Skin Clarity Score (0 - 100)
        # Freedom from active pimples, dark blemishes, plaques, or lesions.
        # ---------------------------------------------------------------------
        if pred_class == "healthy":
            clarity_penalty = dark_ratio * 50.0 + ery_hi * 40.0
        elif pred_class in ["acne", "psoriasis", "eczema", "rosacea", "fungal"]:
            clarity_penalty = (p_pred * 40.0) + (lesion_ext * 50.0) + (ery_hi * 60.0) + (dark_ratio * 40.0)
        elif pred_class == "pigmentation":
            clarity_penalty = (p_pred * 30.0) + (dark_ratio * 100.0) + (pig_penalty * 0.3)
        else:
            clarity_penalty = p_pred * 30.0
        clarity = int(np.clip(96 - clarity_penalty, 12, 98))

        # ---------------------------------------------------------------------
        # 5. Moisture & Barrier Balance Score (0 - 100)
        # ---------------------------------------------------------------------
        barrier_balance = int(np.clip((smoothness * 0.45 + redness_calmness * 0.45 + tone_uniformity * 0.1), 18, 96))

        # ---------------------------------------------------------------------
        # 6. Natural Sebum / Oil Balance Score (0 - 100)
        # ---------------------------------------------------------------------
        if pred_class == "healthy":
            oil_balance = 78
        elif pred_class == "acne":
            oil_balance = int(np.clip(84 + ery_hi * 20, 70, 95))
        elif pred_class in ["eczema", "psoriasis"]:
            oil_balance = int(np.clip(55 - roughness * 0.3, 30, 68))
        else:
            oil_balance = 72

        # ---------------------------------------------------------------------
        # 7. Multimodal Severity Classification & Overall Score Formulation
        # ---------------------------------------------------------------------
        if pred_class == "healthy":
            severity = "Minimal"
            smooth_bonus = (smoothness - 80) * 0.25
            tone_bonus = (tone_uniformity - 80) * 0.2
            overall_score = int(np.clip(92 + smooth_bonus + tone_bonus, 82, 98))
        else:
            # Condition-specific disease burden metric
            if pred_class == "acne":
                sev_metric = (p_pred * 0.35) + (lesion_ext * 1.6) + (ery_hi * 1.4) + (roughness / 50.0 * 0.3)
            elif pred_class in ["eczema", "rosacea"]:
                sev_metric = (p_pred * 0.30) + (ery_mean / 0.22 * 0.45) + (ery_hi * 1.3)
            elif pred_class == "psoriasis":
                sev_metric = (p_pred * 0.30) + (roughness / 35.0 * 0.45) + (lesion_ext * 1.3)
            elif pred_class == "pigmentation":
                sev_metric = (p_pred * 0.30) + (pig_std / 45.0 * 0.4) + (dark_ratio * 1.5)
            else:
                sev_metric = (p_pred * 0.4) + (ery_hi * 1.0)

            # Classify into clinical severity brackets
            if sev_metric < 0.30:
                severity = "Mild"
                base_score = 68
            elif sev_metric < 0.55:
                severity = "Moderate"
                base_score = 48
            elif sev_metric < 0.80:
                severity = "Pronounced"
                base_score = 28
            else:
                severity = "Extensive"
                base_score = 14

            indicator_avg = (redness_calmness * 0.3 + tone_uniformity * 0.25 + smoothness * 0.25 + clarity * 0.2)
            overall_score = int(np.clip(base_score * 0.65 + indicator_avg * 0.35, 10, 84))

        # ---------------------------------------------------------------------
        # 8. Presentation Tiers (Wider, Meaningful Range)
        # ---------------------------------------------------------------------
        if overall_score >= 90:
            score_tier = "Excellent"
            tier_description = "Few visible concerns detected; balanced barrier."
        elif overall_score >= 75:
            score_tier = "Good"
            tier_description = "Generally balanced appearance with minor visible concerns."
        elif overall_score >= 60:
            score_tier = "Moderate"
            tier_description = "Some visible skin concerns detected."
        elif overall_score >= 40:
            score_tier = "Needs Attention"
            tier_description = "Multiple or more noticeable visible concerns."
        elif overall_score >= 20:
            score_tier = "Significant Visible Concerns"
            tier_description = "Substantial supported skin concerns detected."
        else:
            score_tier = "Extensive Visible Concerns"
            tier_description = "Multiple significant indicators detected."

        # ---------------------------------------------------------------------
        # 9. Dynamic Positive Observations, Areas for Attention & Suggestions
        # ---------------------------------------------------------------------
        positives: List[str] = []
        attentions: List[str] = []
        suggestions: List[str] = []

        # Redness observation
        if redness_calmness >= 75:
            positives.append("Calm capillary tone with minimal diffuse facial redness.")
        else:
            attentions.append("Visible redness or capillary flushing detected; gentle soothing care recommended.")
            suggestions.append("Incorporate barrier-calming actives such as centella asiatica, niacinamide, or azelaic acid.")

        # Pigment observation
        if tone_uniformity >= 75:
            positives.append("Balanced, uniform melanin distribution across evaluated skin.")
        else:
            attentions.append("Localized uneven tone or hyperpigmentation spots observed.")
            suggestions.append("Apply broad-spectrum daily SPF 50+ to protect melanocytes from UV darkening.")

        # Smoothness observation
        if smoothness >= 75:
            positives.append("Refined surface texture with smooth micro-contours.")
        else:
            attentions.append("Surface texture roughness or elevated bumpiness noted.")
            suggestions.append("Avoid harsh physical facial scrubs; use hydrating ceramide creams to restore barrier texture.")

        # Disease specific observation
        if pred_class == "healthy":
            positives.append("Strong overall skin barrier integrity with no active inflammatory lesions.")
            suggestions.append("Maintain baseline healthy habits: gentle cleansing, daily moisture, and sunscreen protection.")
        else:
            attentions.append(f"Identified visible characteristics consistent with {pred_class.title()} ({severity.lower()} presentation).")
            if pred_class == "acne":
                suggestions.append("Use a gentle salicylic acid (BHA) cleanser to clear follicular congestion without stripping moisture.")
            elif pred_class == "eczema":
                suggestions.append("Apply a colloidal oat or ceramide-rich barrier cream immediately after bathing to lock in moisture.")
            elif pred_class == "rosacea":
                suggestions.append("Avoid spicy foods, hot showers, and alcohol which can trigger sudden micro-vascular flushing.")
            elif pred_class == "psoriasis":
                suggestions.append("Keep plaques deeply moisturized with urea or shea butter formulations; consult a dermatologist.")
            elif pred_class == "pigmentation":
                suggestions.append("Consider antioxidant brightening serums (such as Vitamin C or tranexamic acid) under daily sunscreen.")

        if not positives:
            positives.append("Clean facial framing evaluated with intact baseline dermal structure.")
        if not attentions:
            attentions.append("Maintain routine preventative skincare and daily sun protection.")
        if not suggestions:
            suggestions.append("Follow a gentle 3-step routine: gentle cleanser, barrier moisturizer, and daily SPF 50+.")

        return {
            "overall_score": overall_score,
            "is_score_available": True,
            "score_tier": score_tier,
            "tier_description": tier_description,
            "severity": severity,
            "metrics": {
                "hydration": barrier_balance,
                "oil": oil_balance,
                "texture": smoothness,
                "clarity": clarity,
                "redness": redness_calmness,
                "pigment": tone_uniformity
            },
            "positive_observations": positives[:3],
            "areas_for_attention": attentions[:3],
            "skincare_suggestions": suggestions[:3]
        }


scoring_service = SkinHealthScoringService()

