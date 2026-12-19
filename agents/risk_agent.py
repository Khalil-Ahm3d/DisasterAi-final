"""Agent 2: runs the transparent risk engine."""
from services.risk_engine import assess_flood_risk


class RiskAssessmentAgent:
    def __init__(self):
        self.agent_name = "Risk Assessment Agent"

    def analyze(self, validated_data):
        if not validated_data.get("valid", False):
            return {"agent": self.agent_name, "success": False,
                    "errors": validated_data.get("errors", ["Input validation failed."])}
        try:
            ctx = validated_data.get("context") or {}
            result = assess_flood_risk(
                rainfall=validated_data["rainfall_mm"],
                river_condition=validated_data.get("river_condition", "Unknown"),
                weather_condition=validated_data.get("weather_condition", "Unknown"),
                forecast_24h_mm=ctx.get("forecast_next_24h_mm"),
            )
            notes = list(result["data_quality_notes"]) + list(validated_data.get("warnings", []))
            return {
                "agent": self.agent_name,
                "success": True,
                "location": validated_data.get("location", "Unknown location"),
                "data_source": validated_data.get("data_source", "Unknown"),
                "sources": validated_data.get("sources", {}),
                "context": ctx,
                "inputs": result["inputs"],
                "risk_score": result["score"],
                "risk_level": result["risk_level"],
                "rainfall_score": result["rainfall_score"],
                "river_score": result["river_score"],
                "weather_score": result["weather_score"],
                "max_points": result["max_points"],
                "contributing_factors": result["contributing_factors"],
                "recommendations": result["recommendations"],
                "data_confidence": result["data_confidence"],
                "data_quality_notes": notes,
                "assessment_scope": result["assessment_scope"],
                "validated_at": validated_data.get("validated_at"),
            }
        except (ValueError, KeyError, TypeError) as error:
            return {"agent": self.agent_name, "success": False, "errors": [str(error)]}
