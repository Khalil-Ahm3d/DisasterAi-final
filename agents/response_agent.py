"""Agent 3: preparedness guidance based on the risk level and indicators.

Bug fixed: the prototype searched the contributing factors for the text
'river level' (which never appears) so river-specific advice was dead code, and
when it did apply it always claimed the river was 'rising'.
"""

EMERGENCY_CONTACTS_NOTE = (
    "Verify local emergency numbers with your provincial or district authorities. "
    "Commonly cited: Rescue 1122 (available in many districts) and the NDMA helpline 1700."
)

LEVEL_GUIDANCE = {
    "low": (
        "Maintain routine preparedness and monitoring.",
        ["Continue monitoring local weather conditions.",
         "Keep emergency contact information accessible.",
         "Review basic household emergency supplies."]),
    "moderate": (
        "Increase preparedness and monitor official updates.",
        ["Monitor official weather and flood advisories.",
         "Prepare an emergency kit with essential supplies.",
         "Identify nearby safe locations and evacuation routes.",
         "Keep important documents protected."]),
    "high": (
        "Review evacuation arrangements and follow official instructions.",
        ["Follow updates from official disaster-management authorities.",
         "Prepare essential medicines, food, water and documents.",
         "Avoid unnecessary travel through flood-prone areas.",
         "Identify safe evacuation routes.",
         "Keep mobile phones charged and emergency contacts available."]),
    "very high": (
        "Prioritize personal safety and official emergency instructions.",
        ["Follow instructions issued by local emergency authorities.",
         "Move to an officially designated safe location if instructed.",
         "Avoid floodwater and flooded roads.",
         "Keep emergency supplies and essential medicines ready.",
         "Assist vulnerable household members where safe to do so."]),
}

RIVER_ADVICE = {
    "Rising": "River level is rising: stay away from riverbanks and low-lying crossings, and monitor official river-level updates.",
    "Critical": "River level is critical: avoid river areas completely and be ready to move if authorities advise evacuation.",
}


class EmergencyResponseAgent:
    def __init__(self):
        self.agent_name = "Emergency Response Agent"

    def generate_response(self, assessment):
        if not assessment.get("success", False):
            return {"agent": self.agent_name, "success": False,
                    "errors": ["Risk assessment was unsuccessful."]}

        level = str(assessment["risk_level"]).lower()
        priority, recs = LEVEL_GUIDANCE.get(level, LEVEL_GUIDANCE["very high"])
        recommendations = list(recs)
        priority_actions = [priority]

        river = (assessment.get("inputs") or {}).get("river_condition")
        if river in RIVER_ADVICE:
            recommendations.append(RIVER_ADVICE[river])
            if river == "Critical":
                priority_actions.append("Treat the river situation as urgent and check official river advisories now.")

        outlook = (assessment.get("context") or {}).get("forecast_next_24h_mm")
        if outlook is not None and outlook >= 30:
            recommendations.append(
                f"About {outlook:.0f} mm of rain is forecast in the next 24 hours; conditions may worsen, so recheck later today."
            )
        if (assessment.get("data_confidence") or "") in ("Limited", "Low"):
            recommendations.append("Some inputs are missing or uncertain; rely on official local advisories for decisions.")

        return {
            "agent": self.agent_name, "success": True,
            "location": assessment["location"], "risk_score": assessment["risk_score"],
            "risk_level": assessment["risk_level"],
            "priority_actions": priority_actions, "recommendations": recommendations,
            "emergency_contacts_note": EMERGENCY_CONTACTS_NOTE,
        }
