"""Agent 4: builds the structured report (inputs, sources, timestamps, limitations)."""
from datetime import datetime

LIMITATIONS = [
    "Experimental decision-support prototype; not an official flood forecast or warning service.",
    "The risk score is an illustrative index and has not been scientifically validated.",
    "Live rainfall and weather values are model-based and may differ from local rain-gauge observations.",
    "River condition derived from modelled discharge uses heuristic thresholds; it is not a river-gauge reading.",
    "Always follow instructions and advisories from the relevant meteorological and disaster-management authorities.",
]


class ReportGenerationAgent:
    def __init__(self):
        self.agent_name = "Report Generation Agent"

    def generate_report(self, assessment, response):
        if not assessment.get("success", False):
            return {"success": False, "error": "Risk assessment is unavailable."}
        if not response.get("success", False):
            return {"success": False, "error": "Emergency response information is unavailable."}

        ctx = assessment.get("context") or {}
        now = datetime.now().astimezone().isoformat()
        report = {
            "report_title": "DisasterLens AI - Flood Risk Assessment",
            "generated_by": self.agent_name,
            "generated_at": now,
            "location": assessment["location"],
            "location_details": {"latitude": ctx.get("latitude"), "longitude": ctx.get("longitude"),
                                 "timezone": ctx.get("timezone")},
            "inputs": {**assessment.get("inputs", {}),
                       "forecast_next_24h_mm": ctx.get("forecast_next_24h_mm"),
                       "forecast_next_48h_mm": ctx.get("forecast_next_48h_mm")},
            "data_sources": assessment.get("sources", {}),
            "data_source": assessment.get("data_source", "Not specified"),
            "timestamps": {"data_retrieved_at": ctx.get("data_retrieved_at"),
                           "observation_time_local": ctx.get("observation_time_local"),
                           "validated_at": assessment.get("validated_at"), "generated_at": now},
            "risk_assessment": {
                "risk_score": assessment["risk_score"], "risk_level": assessment["risk_level"],
                "rainfall_contribution": assessment["rainfall_score"],
                "river_contribution": assessment["river_score"],
                "weather_contribution": assessment["weather_score"],
                "max_points": assessment.get("max_points", {}),
                "contributing_factors": assessment["contributing_factors"],
            },
            "data_quality": {"confidence": assessment.get("data_confidence", "Unknown"),
                             "notes": assessment.get("data_quality_notes", [])},
            "river_detail": ctx.get("river_detail"),
            "emergency_preparedness": {"priority_actions": response["priority_actions"],
                                       "recommendations": response["recommendations"],
                                       "contacts_note": response.get("emergency_contacts_note", "")},
            "limitations": list(LIMITATIONS),
            "important_notice": ("This report is a decision-support prototype. It is not an official flood "
                                 "forecast or emergency warning. Follow instructions from relevant authorities."),
        }
        return {"success": True, "report": report}
