"""
SkinSense AI - Clinical Analysis Endpoint (/api/analyze)
Provides:
- Strict magic-byte file validation (JPEG, PNG, WEBP)
- Decompression bomb protection (PIL MAX_IMAGE_PIXELS)
- EXIF metadata and GPS privacy stripping
- Memory-only processing (no disk persistence of user dermal imagery)
- Backward-compatible response contract extending legacy and v2 schemas
"""
import io
from typing import Optional, List
from PIL import Image, ImageOps
from fastapi import APIRouter, File, UploadFile, HTTPException, Query, status, Depends
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.security import get_current_user_optional
from app.services.inference_service import inference_service
from app.services.recommendation_service import recommendation_service
from app.services.scoring_service import scoring_service
from app.schemas.analysis import (
    AnalyzeResponse, TopPrediction, RegionBox, QualityReport,
    RecommendationDetails, LegacyPrediction
)

router = APIRouter(prefix="", tags=["Clinical Inference"])

# Guard against decompression bomb attacks
Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS


def to_dict(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    return obj


def verify_image_bytes(contents: bytes) -> Image.Image:
    """
    Validates file payload by magic bytes and decodes safely.
    Strips EXIF / GPS metadata to protect user privacy.
    """
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    if len(contents) > settings.MAX_IMAGE_FILE_SIZE_BYTES:
        max_mb = settings.MAX_IMAGE_FILE_SIZE_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image size exceeds the {max_mb} MB limit."
        )

    # Magic byte verification
    is_jpeg = contents.startswith(b"\xff\xd8\xff")
    is_png = contents.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = len(contents) >= 12 and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP"

    if not (is_jpeg or is_png or is_webp):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image format. Only authentic JPEG, PNG, and WebP files are accepted."
        )

    try:
        raw_img = Image.open(io.BytesIO(contents))
        # Handle orientation from EXIF if present
        transposed = ImageOps.exif_transpose(raw_img)
        if transposed is None:
            transposed = raw_img

        # Handle RGBA / transparency safely with white background composite
        if transposed.mode in ("RGBA", "LA") or (transposed.mode == "P" and "transparency" in transposed.info):
            rgba = transposed.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            clean_rgb = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            clean_rgb = transposed.convert("RGB")

        # Strip all EXIF / GPS / device metadata by re-allocating pure pixel buffer
        clean_img = Image.frombytes("RGB", clean_rgb.size, clean_rgb.tobytes())
        return clean_img
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to decode image data: {str(e)}"
        )


@router.post("/api/analyze")
async def analyze_skin_image(
    image: UploadFile = File(..., description="Dermal photograph or smartphone selfie (JPEG, PNG, WebP)"),
    skin_type: Optional[str] = Query("Combination", description="Patient self-reported skin type"),
    current_user: Optional[dict] = Depends(get_current_user_optional)
):
    """
    Primary Clinical Inference & Skincare Guidance Endpoint:
    1. Validates image size, format, and magic bytes.
    2. Strips EXIF metadata for user privacy.
    3. Evaluates optical quality gate (blur, lighting, skin ROI).
    4. Runs deep transfer learning model with Test-Time Augmentation (TTA).
    5. Applies Temperature-calibrated confidence and Out-of-Distribution safety thresholding.
    6. Extracts Grad-CAM saliency bounding boxes.
    7. Synthesizes condition- and severity-driven routines, dietary protocols, and doctor referral triggers.
    """
    # 1. Read & Validate Bytes
    contents = await image.read()
    clean_pil_img = verify_image_bytes(contents)

    # 2. Run Inference in Threadpool
    try:
        result = await inference_service.predict_async(clean_pil_img, use_tta=True)
    except Exception as e:
        import logging
        import traceback
        logging.getLogger("skinsense.api").exception(f"Unhandled exception in /api/analyze: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference pipeline execution failure: {str(e)}"
        )

    pred_class = result["condition_id"]
    confidence = result["calibrated_confidence"]
    is_uncertain = result.get("is_uncertain", False)

    # 3. Dynamic Recommendations
    rec_details, condition_meta = recommendation_service.get_recommendation(
        condition_id=pred_class,
        confidence=confidence,
        is_uncertain=is_uncertain
    )

    # 4. Construct Backward-Compatible Response Payload
    legacy_prediction = {
        "condition_id": pred_class,
        "condition_name": condition_meta["condition_name"],
        "confidence_score": confidence,
        "severity": condition_meta["severity"],
        "severity_level": condition_meta["severity_level"],
        "is_uncertain": is_uncertain,
        "status_summary": (
            "Screening inconclusive — elevated optical uncertainty"
            if is_uncertain else f"High-confidence match ({confidence:.1f}%)"
        ),
        "primary_guidance": (
            "Consult a dermatologist for clinical examination"
            if is_uncertain else f"Follow personalized {condition_meta['condition_name']} protocol"
        ),
        "uncertainty_entropy": round(1.0 - (confidence / 100.0), 3)
    }

    # Format recommendations for legacy and v2
    legacy_next_steps = [
        s["instructions"] for s in rec_details.routine if "instructions" in s
    ] or [
        "Adopt a gentle pH-balanced cleanser morning and evening",
        "Apply broad-spectrum daily SPF 50+ protection",
        "Maintain barrier hydration with non-comedogenic ceramides"
    ]

    # Build dynamic UI metrics grounded in computer vision and deep learning
    cv_metrics = scoring_service.extract_cv_features(
        clean_pil_img,
        cam_norm=result.get("cam_norm")
    )
    score_data = scoring_service.compute_skin_health_score(
        pred_class=pred_class,
        class_probs=result.get("class_probabilities", {}),
        cv_metrics=cv_metrics,
        is_uncertain=is_uncertain,
        is_low_quality=(result.get("status") == "low_quality")
    )

    overall_score = score_data["overall_score"]
    score_tier = score_data["score_tier"]
    score_tier_description = score_data["tier_description"]
    clinical_severity = score_data["severity"]
    m = score_data["metrics"]

    ui_metrics = [
        {
            "id": "hydration",
            "name": "Moisture & Hydration",
            "score": m["hydration"],
            "status": "optimal" if m["hydration"] >= 75 else "attention",
            "displayValue": f"{m['hydration']}%" if overall_score is not None else "--",
            "description": "How well your skin holds water to stay soft, plump, and supple.",
            "category": "barrier",
            "optimalRange": "75% - 90%"
        },
        {
            "id": "oilBalance",
            "name": "Oil Balance",
            "score": m["oil"],
            "status": "balanced" if 65 <= m["oil"] <= 80 else "attention",
            "displayValue": f"{m['oil']}%" if overall_score is not None else "--",
            "description": "Whether your skin produces the right amount of natural oils (neither too dry nor too oily).",
            "category": "barrier",
            "optimalRange": "65% - 80%"
        },
        {
            "id": "texture",
            "name": "Skin Smoothness",
            "score": m["texture"],
            "status": "optimal" if m["texture"] >= 80 else "moderate",
            "displayValue": f"{m['texture']}%" if overall_score is not None else "--",
            "description": "How smooth and even your skin feels on the surface.",
            "category": "texture",
            "optimalRange": "80% - 95%"
        },
        {
            "id": "clarity",
            "name": "Skin Clarity",
            "score": m["clarity"],
            "status": "optimal" if m["clarity"] >= 75 else "moderate",
            "displayValue": f"{m['clarity']}%" if overall_score is not None else "--",
            "description": "How clear your skin appears, with minimal visible spots or blemishes.",
            "category": "tone",
            "optimalRange": "75% - 90%"
        },
        {
            "id": "redness",
            "name": "Skin Redness",
            "score": m["redness"],
            "status": "low" if m["redness"] >= 80 else "attention",
            "displayValue": "Low" if m["redness"] >= 80 else "Visible",
            "description": "Whether your skin shows visible signs of flushing, irritation, or redness.",
            "category": "tone",
            "optimalRange": "Low"
        },
        {
            "id": "pigmentation",
            "name": "Even Skin Tone",
            "score": m["pigment"],
            "status": "low" if m["pigment"] >= 75 else "moderate",
            "displayValue": "Even" if m["pigment"] >= 75 else "Uneven",
            "description": "How evenly distributed your natural skin tone is, without dark patches or sun spots.",
            "category": "tone",
            "optimalRange": "Even"
        }
    ]

    ui_concerns = [
        {
            "id": f"c-{i+1}",
            "name": concern,
            "severity": clinical_severity.lower(),
            "description": f"Observed feature for {condition_meta['condition_name']}.",
            "area": "Cheek & Facial Area"
        }
        for i, concern in enumerate(condition_meta["detected_concerns"][:3])
    ]

    # Format structured routine steps in plain English
    ui_routine = []
    for idx, step in enumerate(rec_details.routine):
        phase_str = str(step.get("phase", "Morning")).lower()
        time_of_day = "morning" if "morn" in phase_str else "evening" if "eve" in phase_str else "both"
        step_title = step.get("title", f"Step {idx+1}")
        category = "Cleanser" if "clean" in step_title.lower() else "Moisturizer" if "hydrat" in step_title.lower() or "moist" in step_title.lower() or "barrier" in step_title.lower() else "SPF" if "sun" in step_title.lower() or "spf" in step_title.lower() else "Treatment"
        ui_routine.append({
            "id": f"step-{idx+1}",
            "stepNumber": idx + 1,
            "timeOfDay": time_of_day,
            "category": category,
            "productName": step.get("productName", step_title),
            "subtitle": f"{step.get('phase', 'Daily')} routine step",
            "keyActives": step.get("actives", ["Gentle skincare"]),
            "what": step.get("instructions", "Apply evenly across clean skin."),
            "why": f"Tailored to support skin health for {condition_meta['condition_name']}.",
            "when": f"{step.get('phase', 'Daily')} — Step {idx+1} in your routine.",
            "how": step.get("instructions", "Apply gently.")
        })

    import datetime
    now_dt = datetime.datetime.now()
    formatted_date = now_dt.strftime("%B %d, %Y")

    if pred_class == "other" or result.get("status") == "low_quality":
        display_headline = "Unable to identify the skin concern accurately"
        display_condition_name = "Unable to identify the skin concern accurately"
        detected_concern = "Unable to identify the skin concern accurately"
        what_it_means = "Unable to identify the skin concern confidently. Please upload a clearer image."
    elif pred_class == "healthy":
        display_headline = "Balanced Skin Barrier — No supported skin concern detected."
        display_condition_name = "No supported skin concern detected"
        detected_concern = "No supported skin concern detected"
        what_it_means = "Your skin appears balanced and healthy, with no visible signs of the supported skin concerns (acne, eczema, psoriasis, rosacea, or fungal infections). Keep up your daily skincare basics to maintain your skin barrier."
    else:
        display_headline = condition_meta.get("display_title", condition_meta["condition_name"])
        display_condition_name = condition_meta["condition_name"]
        detected_concern = condition_meta.get("detected_concern", display_condition_name)
        what_it_means = condition_meta.get("what_it_means", condition_meta["summary"])

    explanation = {
        "detected_concern": detected_concern,
        "what_it_means": what_it_means,
        "common_signs": condition_meta.get("common_signs", []),
        "possible_causes": condition_meta.get("possible_causes", []),
        "basic_skincare_tips": condition_meta.get("basic_skincare_tips", []),
        "when_to_see_doctor": condition_meta.get("when_to_see_doctor", rec_details.when_to_see_doctor),
    }

    response = {
        # Extended v2 fields
        "status": result["status"],
        "condition": display_condition_name,
        "condition_id": pred_class,
        "confidence": result["confidence"],
        "calibrated_confidence": result["calibrated_confidence"],
        "top_predictions": [to_dict(p) for p in result["top_predictions"]],
        "quality": to_dict(result["quality"]),
        "heatmap": result.get("heatmap"),
        "regions": [to_dict(r) for r in result.get("regions", [])],
        "model_version": result["model_version"],
        "inference_ms": result["inference_ms"],
        "recommendations": to_dict(rec_details),
        "explanation": explanation,

        # Frontend interoperability fields
        "id": f"scan-{int(now_dt.timestamp()*1000)}",
        "date": now_dt.isoformat(),
        "formattedDate": formatted_date,
        "imageUrl": "",
        "overallScore": overall_score,
        "scoreTier": score_tier,
        "scoreTierDescription": score_tier_description,
        "severityLevel": clinical_severity,
        "positiveObservations": score_data["positive_observations"],
        "areasForAttention": score_data["areas_for_attention"],
        "skincareSuggestions": score_data["skincare_suggestions"],
        "cvMetrics": cv_metrics,
        "skinType": skin_type or "Combination",
        "headline": display_headline,
        "summary": condition_meta["summary"],
        "metrics": ui_metrics,
        "concerns": ui_concerns,
        "routine": ui_routine,
        "detectedCondition": pred_class,
        "conditionLabel": display_condition_name,

        # Backward compatibility fields for original frontend
        "filename": image.filename,
        "patient_skin_type": skin_type,
        "prediction": legacy_prediction,
        "detected_concerns": condition_meta["detected_concerns"],
        "key_observation": condition_meta["key_observation"],
        "recommended_next_steps": legacy_next_steps,
        "class_probabilities": result["class_probabilities"],
        "quality_report": to_dict(result["quality"]),
        "medical_disclaimer": (
            "This is an AI-based skin analysis tool and not a medical diagnosis. "
            "A single photograph cannot measure complete skin health. "
            "Results may not always be accurate. Please consult a qualified dermatologist for confirmation."
        )
    }

    return JSONResponse(content=response)


@router.post("/api/analyze-multi")
async def analyze_multi_skin_images(
    images: List[UploadFile] = File(..., description="3 captures from live camera for noise averaging"),
    skin_type: Optional[str] = Query("Combination", description="Patient self-reported skin type")
):
    """
    Multi-Image Capture Averaging Mode:
    Averages predictions across 3 frames captured by live camera to stabilize temporal jitter.
    """
    if len(images) == 0:
        raise HTTPException(status_code=400, detail="No images uploaded.")

    pil_images = []
    for img in images[:3]:
        data = await img.read()
        pil_images.append(verify_image_bytes(data))

    result = await inference_service.predict_multi_captures_async(pil_images, use_tta=True)
    pred_class = result["condition_id"]
    confidence = result["calibrated_confidence"]

    rec_details, condition_meta = recommendation_service.get_recommendation(
        condition_id=pred_class,
        confidence=confidence,
        is_uncertain=result.get("is_uncertain", False)
    )

    response = {
        "status": result["status"],
        "condition": condition_meta["condition_name"],
        "condition_id": pred_class,
        "confidence": result["confidence"],
        "calibrated_confidence": result["calibrated_confidence"],
        "top_predictions": [to_dict(p) for p in result["top_predictions"]],
        "quality": to_dict(result["quality"]),
        "heatmap": result.get("heatmap"),
        "regions": [to_dict(r) for r in result.get("regions", [])],
        "model_version": result["model_version"],
        "inference_ms": result["inference_ms"],
        "recommendations": to_dict(rec_details),
        "class_probabilities": result["class_probabilities"]
    }
    return JSONResponse(content=response)
