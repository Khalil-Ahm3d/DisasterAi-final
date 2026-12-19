"""Illustrative flood-risk scoring engine (rule-based, transparent).

Scoring model (unchanged from the prototype so results stay comparable):
    Rainfall  0-40  |  River condition 0-40  |  Weather 0-20   => 0-100

This is an illustrative decision-support index. It is NOT a calibrated flood
probability and NOT an official forecast. See docs/REVIEW_AND_CHANGES.md.
"""
from math import isfinite

RIVER_CONDITIONS = ("Stable", "Rising", "Critical", "Unknown")
WEATHER_CONDITIONS = ("Clear", "Rainy", "Heavy Rain", "Storm", "Unknown")
RAINFALL_MAX_MM = 2000.0

MAX_POINTS = {"rainfall": 40, "river": 40, "weather": 20}
RIVER_POINTS = {"Stable": 0, "Rising": 25, "Critical": 40, "Unknown": 0}
WEATHER_POINTS = {"Clear": 0, "Rainy": 5, "Heavy Rain": 15, "Storm": 20, "Unknown": 0}

# (upper bound in mm, inclusive) -> (points, message)
RAINFALL_BANDS = (
    (10, 0, "Low rainfall indicator."),
    (30, 10, "Moderate rainfall indicator."),
    (60, 20, "Elevated rainfall indicator."),
    (100, 30, "High rainfall indicator."),
)
VERY_HIGH_RAINFALL = (40, "Very high rainfall indicator.")

RISK_BANDS = ((25, "Low"), (50, "Moderate"), (75, "High"))  # else "Very High"
OUTLOOK_NOTE_THRESHOLD_MM = 30.0

RECOMMENDATIONS = {
    "Low": [
        "Continue monitoring local weather conditions.",
        "Keep emergency contact information available.",
        "Follow updates from official authorities.",
    ],
    "Moderate": [
        "Monitor rainfall and river-level changes.",
        "Check drainage around homes and buildings.",
        "Review family emergency communication plans.",
        "Keep essential emergency supplies accessible.",
    ],
    "High": [
        "Monitor official flood advisories frequently.",
        "Prepare essential supplies and important documents.",
        "Identify safe routes and nearby shelters.",
        "Avoid unnecessary travel through flooded areas.",
        "Check on vulnerable family members and neighbours.",
    ],
    "Very High": [
        "Immediately check official emergency instructions.",
        "Prepare to move to safer ground if authorities advise evacuation.",
        "Keep essential medicines and documents ready.",
        "Never walk or drive through floodwater.",
        "Follow local emergency-management instructions.",
    ],
}


def normalize_label(value, allowed, field):
    """Case/whitespace-insensitive match against `allowed`; blank -> 'Unknown'."""
    text = "" if value is None else " ".join(str(value).replace("_", " ").split())
    if not text:
        return "Unknown"
    for option in allowed:
        if option.lower() == text.lower():
            return option
    raise ValueError(f"Invalid {field}: {value!r}. Allowed: {', '.join(allowed)}.")


def parse_rainfall(value):
    """Return a finite, non-negative float or raise ValueError."""
    if value is None:
        raise ValueError("Rainfall information is missing.")
    if isinstance(value, bool):
        raise ValueError("Rainfall must be a valid number.")
    try:
        rainfall = float(value)
    except (TypeError, ValueError):
        raise ValueError("Rainfall must be a valid number.")
    if not isfinite(rainfall) or rainfall < 0:
        raise ValueError("Rainfall must be a finite non-negative number.")
    if rainfall > RAINFALL_MAX_MM:
        raise ValueError(f"Rainfall exceeds the accepted input range ({RAINFALL_MAX_MM:.0f} mm).")
    return rainfall


def classify_risk(score):
    for upper, label in RISK_BANDS:
        if score < upper:
            return label
    return "Very High"


def rainfall_points(rainfall):
    for upper, points, message in RAINFALL_BANDS:
        if rainfall <= upper:
            return points, message
    return VERY_HIGH_RAINFALL


def assess_flood_risk(rainfall, river_condition, weather_condition, forecast_24h_mm=None):
    """Score the three indicators and return a structured, explainable result.

    `forecast_24h_mm` (optional) is shown as an informational outlook only and
    never changes the score.
    """
    rainfall = parse_rainfall(rainfall)
    river = normalize_label(river_condition, RIVER_CONDITIONS, "river condition")
    weather = normalize_label(weather_condition, WEATHER_CONDITIONS, "weather condition")

    factors, notes = [], []

    rain_pts, rain_msg = rainfall_points(rainfall)
    factors.append(f"{rain_msg} ({rainfall:.1f} mm)")

    river_pts = RIVER_POINTS[river]
    if river == "Unknown":
        notes.append("River-level information is unavailable. The assessment may underestimate flood risk.")
    else:
        factors.append(f"River or water level reported as {river.lower()}.")

    weather_pts = WEATHER_POINTS[weather]
    if weather == "Unknown":
        notes.append("Weather condition is unknown. Additional weather information is required.")
    else:
        factors.append(f"Weather condition: {weather}.")

    outlook = None
    if forecast_24h_mm is not None:
        try:
            outlook = float(forecast_24h_mm)
        except (TypeError, ValueError):
            outlook = None
    if outlook is not None and outlook >= OUTLOOK_NOTE_THRESHOLD_MM:
        factors.append(
            f"Outlook (not scored): about {outlook:.0f} mm of rain is forecast in the next 24 hours."
        )

    score = min(max(rain_pts + river_pts + weather_pts, 0), 100)
    level = classify_risk(score)
    confidence = "Higher" if not notes else ("Limited" if len(notes) == 1 else "Low")

    return {
        "score": score,
        "risk_level": level,
        "rainfall_score": rain_pts,
        "river_score": river_pts,
        "weather_score": weather_pts,
        "max_points": dict(MAX_POINTS),
        "inputs": {"rainfall_mm": rainfall, "river_condition": river, "weather_condition": weather},
        "contributing_factors": factors,
        "recommendations": list(RECOMMENDATIONS[level]),
        "data_confidence": confidence,
        "data_quality_notes": notes,
        "assessment_scope": (
            "Illustrative flood-risk decision-support index. "
            "Not an official flood forecast or probability."
        ),
    }
