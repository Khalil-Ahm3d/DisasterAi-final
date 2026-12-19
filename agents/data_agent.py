"""Agent 1: validates and normalises environmental inputs."""
from datetime import datetime

from services.risk_engine import (RAINFALL_MAX_MM, RIVER_CONDITIONS, WEATHER_CONDITIONS,
                                  normalize_label)


class DataCollectionAgent:
    def __init__(self):
        self.agent_name = "Data Collection Agent"

    def validate_data(self, location, rainfall, river_condition, weather_condition,
                      data_source="Manual", sources=None, context=None):
        errors, warnings = [], []
        context = dict(context or {})

        if not isinstance(location, str) or not location.strip():
            errors.append("Location is missing.")

        rain = None
        try:
            if isinstance(rainfall, bool):
                raise ValueError
            rain = float(rainfall)
            if rain != rain or rain in (float("inf"), float("-inf")):
                raise ValueError
            if rain < 0:
                errors.append("Rainfall cannot be negative.")
            elif rain > RAINFALL_MAX_MM:
                errors.append("Rainfall exceeds the accepted input range.")
        except (TypeError, ValueError):
            rain = None
            errors.append("Rainfall must be a valid number.")

        river = weather = "Unknown"
        try:
            river = normalize_label(river_condition, RIVER_CONDITIONS, "river condition")
        except ValueError:
            errors.append("Invalid river condition.")
        try:
            weather = normalize_label(weather_condition, WEATHER_CONDITIONS, "weather condition")
        except ValueError:
            errors.append("Invalid weather condition.")

        if not isinstance(data_source, str) or not data_source.strip():
            errors.append("Data source is missing.")
            data_source = "Not specified"
        sources = dict(sources or {k: data_source for k in ("rainfall", "weather", "river")})

        if river == "Unknown":
            warnings.append("River condition is unknown; river-related assessment may be limited.")
        if weather == "Unknown":
            warnings.append("Weather condition is unknown; weather-related assessment may be limited.")
        if any("Open-Meteo" in str(v) for v in sources.values()) or "Open-Meteo" in data_source:
            warnings.append("Live rainfall and weather values are model-based, not direct rain-gauge observations.")
        if any("modelled" in str(v).lower() for v in sources.values()):
            warnings.append("River condition is derived from modelled discharge, not a river-gauge reading.")
        got, exp = context.get("rainfall_hours_available"), context.get("rainfall_hours_expected")
        if got is not None and exp and got < exp:
            warnings.append(f"Only {got}/{exp} hourly rainfall values were available; the 24-hour total may be understated.")

        return {
            "agent": self.agent_name,
            "valid": not errors,
            "location": location.strip() if isinstance(location, str) else "",
            "rainfall_mm": rain,
            "river_condition": river,
            "weather_condition": weather,
            "data_source": data_source,
            "sources": sources,
            "context": context,
            "errors": errors,
            "warnings": warnings,
            "validated_at": datetime.now().astimezone().isoformat(),
        }
