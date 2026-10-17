"""
SkinSense AI - Clinical Backend REST API (FastAPI)
Serves model inference, image quality gating, uncertainty handling,
and personalized non-prescriptive skincare guidance.
"""
from pathlib import Path
import json
from typing import Dict, Any, Optional
from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, EXPERIMENTS_DIR, METADATA_DIR,
    MAX_IMAGE_FILE_SIZE, CONFIDENCE_THRESHOLD
)
from ml.inference import SkinInferenceEngine

# Initialize FastAPI App
app = FastAPI(
    title="SkinSense AI - Dermatology Inference API",
    description="AI-assisted dermal image screening and skincare guidance backend.",
    version="1.0.0"
)

# Enable CORS for local web interface
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Inference Engine
engine = SkinInferenceEngine()

# Clinical recommendations repository
RECOMMENDATIONS_REGISTRY = {
    "acne": {
        "condition_name": "Acne Vulgaris",
        "severity": "Moderate",
        "severity_level": 2,
        "detected_concerns": ["Inflammatory Papules", "Uneven Follicular Texture", "Mild Erythema (Redness)", "Microcomedones"],
        "key_observation": "Clustered follicular microcomedones with localized superficial inflammation.",
        "summary": "Preliminary AI analysis indicates polymorphic inflammatory papules and localized microcomedones concentrated around follicular openings.",
        "next_steps": [
            "Adopt a balanced pH 5.5 gentle foaming cleanser morning and evening",
            "Incorporate gentle exfoliation (0.5% - 2% Salicylic Acid BHA or Azelaic Acid) to decongest pores",
            "Apply lightweight non-comedogenic hydration with barrier-supporting Ceramides",
            "Wear daily broad-spectrum SPF 50+ mineral or chemical sun protection",
            "Refrain from mechanical squeezing or harsh physical scrubs to prevent post-inflammatory hyperpigmentation (PIH)"
        ]
    },
    "eczema": {
        "condition_name": "Atopic Dermatitis / Eczema Pattern",
        "severity": "Mild to Moderate",
        "severity_level": 2,
        "detected_concerns": ["Micro-Fissuring & Flaking", "Sub-Epidermal Erythema", "Elevated Barrier Moisture Loss", "Skin Desquamation"],
        "key_observation": "Weakened acid mantle with diminished ceramides, exhibiting heightened sensitivity to environmental triggers.",
        "summary": "AI pattern analysis reveals superficial desquamation (micro-scaling) and diffused erythema characteristic of lipid barrier depletion.",
        "next_steps": [
            "Switch immediately to fragrance-free, soap-free syndet cleansing bars or cleansing milks",
            "Apply thick emollient moisturizers within 3 minutes of washing ('soak and seal')",
            "Eliminate physical exfoliants, alcohol-based toners, and essential oils",
            "Maintain indoor humidity levels around 45–55%",
            "Seek medical dermatological review if cracked skin exhibits oozing or secondary crusting"
        ]
    },
    "pigmentation": {
        "condition_name": "Hyperpigmentation & Melasma",
        "severity": "Moderate",
        "severity_level": 2,
        "detected_concerns": ["Epidermal Melanin Clustering", "Uneven Tone Distribution", "Post-Inflammatory Macules", "Sun-Exposed Photo-Aging Signs"],
        "key_observation": "Localized overproduction of melanin triggered by cumulative UV exposure and cellular oxidative stress.",
        "summary": "Preliminary analysis registers optical density variances corresponding to patchy hyper-melanosis across high sun-exposure zones.",
        "next_steps": [
            "Commit to strict daily broad-spectrum SPF 50+ sun protection with high UVA/PA++++ rating",
            "Introduce pigment-inhibiting topicals such as Tranexamic Acid, Alpha-Arbutin, or Vitamin C",
            "Incorporate mild polyhydroxy acids (PHA) or lactic acid for gentle surface cell renewal",
            "Wear wide-brimmed hats and seek shade during peak UV intensity hours (10 AM - 4 PM)",
            "Consult a dermatologist regarding in-clinic chemical peels or targeted laser therapies if needed"
        ]
    },
    "fungal": {
        "condition_name": "Superficial Fungal / Tinea Pattern",
        "severity": "Mild to Moderate",
        "severity_level": 2,
        "detected_concerns": ["Annular Erythematous Borders", "Fine Furfuraceous Scaling", "Follicular Itch Sensation", "Moisture Retention Sensitivity"],
        "key_observation": "Overgrowth facilitated by localized humidity, heat, and lipid-rich topical formulations.",
        "summary": "Visual signatures display well-demarcated circular or oval patches with peripheral fine scaling, consistent with Malassezia or dermatophyte colonization.",
        "next_steps": [
            "Avoid heavy botanical oils, squalane, and fatty ester formulations that feed fungal organisms",
            "Wash with antifungal active ingredients like Ketoconazole 1-2% or Zinc Pyrithione",
            "Keep the skin cool, dry, and thoroughly ventilated",
            "Launder clothing and towels at high temperatures to prevent reinfection",
            "Consult a clinical physician for targeted topical antifungal prescription if no improvement within 10 days"
        ]
    },
    "healthy": {
        "condition_name": "Balanced & Healthy Epidermis",
        "severity": "Optimal",
        "severity_level": 1,
        "detected_concerns": ["Uniform Dermal Hydration", "Minimal Follicular Occlusion", "Balanced Lipid Barrier", "Smooth Light Reflection"],
        "key_observation": "Optimal barrier function with well-maintained moisture retention and minimal phototoxic stress.",
        "summary": "Dermal image mapping demonstrates homogeneous stratum corneum texture, minimal vascular inflammation, and well-regulated lipid distribution.",
        "next_steps": [
            "Continue consistent preventive skincare rituals",
            "Prioritize daily UV barrier protection against photo-aging",
            "Maintain adequate internal hydration and balanced antioxidant-rich nutrition",
            "Undergo routine visual checkups every 3–4 months for proactive skin wellness"
        ]
    }
}


@app.get("/")
def read_root():
    return {
        "system": "SkinSense AI Clinical Inference API",
        "status": "online",
        "version": "1.0.0",
        "docs_url": "/docs"
    }


@app.get("/api/health")
def health_check():
    """System health check and active model status."""
    return {
        "status": "healthy",
        "model_architecture": engine.architecture,
        "device": str(engine.device),
        "classes": CLASSES,
        "confidence_threshold": CONFIDENCE_THRESHOLD
    }


@app.get("/api/classes")
def get_classes():
    """Returns all supported clinical condition classifications."""
    manifest_path = METADATA_DIR / "dataset_manifest.json"
    manifest_data = {}
    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f).get("classes", {})

    return {
        "classes": CLASSES,
        "class_details": manifest_data
    }


@app.get("/api/experiments")
def get_experiments():
    """Summarizes trained models and validation benchmarks."""
    experiments = []
    if EXPERIMENTS_DIR.exists():
        for exp_dir in sorted(EXPERIMENTS_DIR.glob("*")):
            meta_file = exp_dir / "experiment_metadata.json"
            if meta_file.exists():
                with open(meta_file, "r", encoding="utf-8") as f:
                    experiments.append(json.load(f))
    return {
        "total_experiments": len(experiments),
        "experiments": experiments
    }


@app.post("/api/analyze")
async def analyze_skin_image(
    image: UploadFile = File(...),
    skin_type: Optional[str] = Query("Combination", description="Patient self-reported skin type")
):
    """
    Main Clinical Inference Endpoint:
    - Reads and verifies uploaded skin image.
    - Validates image quality, blur, and exposure.
    - Runs deep neural network model.
    - Applies clinical confidence safety thresholding.
    - Synthesizes personalized skincare routine and next steps.
    """
    # 1. Validate File MIME Type
    if not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Invalid file type. Please upload a JPEG, PNG, or WEBP skin image.")

    # 2. Read File Bytes & Check Size
    contents = await image.read()
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(contents) > MAX_IMAGE_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Image size exceeds 10MB limit.")

    # 3. Model Inference & Safety Gate
    try:
        result = engine.predict(contents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error: {str(e)}")

    pred_class = result["prediction"]["class_id"]
    condition_info = RECOMMENDATIONS_REGISTRY.get(pred_class, RECOMMENDATIONS_REGISTRY["acne"])

    # 4. Construct Final Comprehensive Response Payload
    response = {
        "status": "success",
        "filename": image.filename,
        "patient_skin_type": skin_type,
        "prediction": {
            "condition_id": pred_class,
            "condition_name": condition_info["condition_name"],
            "confidence_score": result["prediction"]["confidence_score"],
            "severity": condition_info["severity"],
            "severity_level": condition_info["severity_level"],
            "is_uncertain": result["prediction"]["is_uncertain"],
            "status_summary": result["prediction"]["status_summary"],
            "primary_guidance": result["prediction"]["primary_guidance"],
            "uncertainty_entropy": result["prediction"]["uncertainty_entropy"]
        },
        "detected_concerns": condition_info["detected_concerns"],
        "key_observation": condition_info["key_observation"],
        "summary": condition_info["summary"],
        "recommended_next_steps": condition_info["next_steps"],
        "class_probabilities": result["class_probabilities"],
        "quality_report": result["quality_report"],
        "gradcam": result.get("gradcam"),
        "model_metadata": result["model_metadata"],
        "medical_disclaimer": result["medical_disclaimer"]
    }

    return JSONResponse(content=response)
