"""
SkinSense AI - Clinical Analysis Schemas (Pydantic v2)
Backward-compatible with original API while providing extended v2 diagnostics.
"""
from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field


class TopPrediction(BaseModel):
    condition_id: str
    condition_name: str
    confidence: float
    calibrated_confidence: float


class RegionBox(BaseModel):
    x: float = Field(..., description="Normalized top-left X coordinate [0.0, 1.0]")
    y: float = Field(..., description="Normalized top-left Y coordinate [0.0, 1.0]")
    width: float = Field(..., description="Normalized width [0.0, 1.0]")
    height: float = Field(..., description="Normalized height [0.0, 1.0]")
    label: str
    score: float


class QualityReport(BaseModel):
    is_valid: bool
    blur_score: float = Field(..., description="Laplacian variance edge density")
    luminance_score: float = Field(..., description="Mean luminance [0.0, 255.0]")
    detected_face: bool = True
    issues: List[str] = Field(default_factory=list)
    guidance: Optional[str] = None


class RecommendationDetails(BaseModel):
    routine: List[Dict[str, Any]] = Field(default_factory=list)
    diet: List[Dict[str, Any]] = Field(default_factory=list)
    ingredients: List[str] = Field(default_factory=list)
    when_to_see_doctor: List[str] = Field(default_factory=list)


class LegacyPrediction(BaseModel):
    condition_id: str
    condition_name: str
    confidence_score: float
    severity: str
    severity_level: int
    is_uncertain: bool
    status_summary: str
    primary_guidance: str
    uncertainty_entropy: float


class AnalyzeResponse(BaseModel):
    # Core extended fields (Step 5 requirements)
    status: Literal["ok", "uncertain", "low_quality", "success"] = "ok"
    condition: str
    condition_id: str
    confidence: float
    calibrated_confidence: float
    top_predictions: List[TopPrediction] = Field(default_factory=list)
    quality: QualityReport
    heatmap: Optional[str] = None
    regions: List[RegionBox] = Field(default_factory=list)
    model_version: str = "v2.0.0"
    inference_ms: float = 0.0
    recommendations: RecommendationDetails
    
    # Backward compatibility with v1 clients
    filename: Optional[str] = None
    patient_skin_type: Optional[str] = "Combination"
    prediction: LegacyPrediction
    detected_concerns: List[str] = Field(default_factory=list)
    key_observation: str = ""
    summary: str = ""
    recommended_next_steps: List[str] = Field(default_factory=list)
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    quality_report: QualityReport
    medical_disclaimer: str = (
        "AI screening aid, not a medical diagnosis. "
        "Consult a certified dermatologist for clinical diagnosis and prescription."
    )


class HealthResponse(BaseModel):
    status: str
    ready: bool
    model_version: str
    model_architecture: str
    device: str
    classes: List[str]
    confidence_threshold: float


class ModelInfoResponse(BaseModel):
    version: str
    architecture: str
    classes: List[str]
    class_display_names: Dict[str, str]
    git_commit: str
    test_accuracy: float
    test_macro_f1: float
    test_calibrated_ece: float
    optimal_temperature: float
    per_class_metrics: Dict[str, Any]
    trained_at: Optional[str] = None
