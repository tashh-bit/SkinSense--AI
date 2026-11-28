"""
SkinSense AI - Clinical Recommendation Engine
Dynamically maps predicted conditions and clinical severity levels to tailored skincare routines,
dietary interventions, active ingredients, and clinical doctor referral triggers.
"""
import json
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from app.core.config import settings
from app.schemas.analysis import RecommendationDetails


class RecommendationService:
    def __init__(self, data_path: Optional[Path] = None):
        self.data_path = data_path or (settings.ROOT_DIR / "app" / "data" / "recommendations.json")
        self.registry: Dict[str, Any] = {}
        self._load_registry()

    def _load_registry(self):
        """Loads recommendations registry from JSON data file."""
        if self.data_path.exists():
            with open(self.data_path, "r", encoding="utf-8") as f:
                self.registry = json.load(f)
        else:
            self.registry = {}

    def get_recommendation(
        self,
        condition_id: str,
        severity: Optional[str] = None,
        confidence: float = 100.0,
        is_uncertain: bool = False
    ) -> Tuple[RecommendationDetails, Dict[str, Any]]:
        """
        Synthesizes personalized routine, diet, ingredients, and doctor triggers.
        Automatically elevates doctor consultation trigger if confidence < 60% or uncertain.
        """
        clean_id = condition_id.lower()
        condition_data = self.registry.get(clean_id, self.registry.get("acne", {}))

        # Select severity
        severities = condition_data.get("severities", {})
        target_sev = severity or condition_data.get("default_severity", "Moderate")

        if target_sev not in severities and severities:
            target_sev = list(severities.keys())[0]

        sev_data = severities.get(target_sev, {})

        routine = sev_data.get("routine", [])
        diet = sev_data.get("diet", [])
        ingredients = sev_data.get("ingredients", [])
        when_to_see_doctor = list(sev_data.get("when_to_see_doctor", []))

        # Clinical Safety Trigger: Low-confidence / high-risk / uncertain
        if confidence < (settings.CONFIDENCE_SAFETY_THRESHOLD * 100) or is_uncertain:
            doctor_alert = (
                f"Low confidence ({confidence:.1f}%): We recommend consulting a qualified dermatologist "
                "in person for an accurate assessment rather than trying home remedies."
            )
            if doctor_alert not in when_to_see_doctor:
                when_to_see_doctor.insert(0, doctor_alert)

        meta = {
            "condition_name": condition_data.get("condition_name", condition_id.title()),
            "detected_concern": condition_data.get("detected_concern", condition_data.get("condition_name", condition_id.title())),
            "what_it_means": condition_data.get("what_it_means", condition_data.get("summary", "")),
            "common_signs": condition_data.get("common_signs", []),
            "possible_causes": condition_data.get("possible_causes", []),
            "basic_skincare_tips": condition_data.get("basic_skincare_tips", []),
            "when_to_see_doctor": when_to_see_doctor or condition_data.get("when_to_see_doctor", []),
            "severity": target_sev,
            "severity_level": sev_data.get("severity_level", condition_data.get("default_severity_level", 2)),
            "detected_concerns": condition_data.get("detected_concerns", []),
            "key_observation": condition_data.get("key_observation", ""),
            "summary": condition_data.get("what_it_means", condition_data.get("summary", "")),
            "avoid_ingredients": sev_data.get("avoid_ingredients", [])
        }

        rec_details = RecommendationDetails(
            routine=routine,
            diet=diet,
            ingredients=ingredients,
            when_to_see_doctor=when_to_see_doctor
        )

        return rec_details, meta


recommendation_service = RecommendationService()
