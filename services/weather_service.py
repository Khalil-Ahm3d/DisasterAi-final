"""Open-Meteo geocoding + forecast integration (live data, no API key needed).

Rainfall windows are computed from hourly model precipitation:
    past 24 h   -> hours in (now-24h, now]
    next 24 h   -> hours in (now, now+24h]
    next 48 h   -> hours in (now, now+48h]
Missing hours are never treated as zero rainfall.
"""
from datetime import datetime, timedelta

import requests

from services import http_client

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
DATA_SOURCE = "Open-Meteo Forecast API"

session = http_client.create_session()

# WMO weather-code groups (https://open-meteo.com/en/docs)
STORM_CODES = {95, 96, 99}
HEAVY_RAIN_CODES = {65, 67, 82}
RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 66, 80, 81}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
HEAVY_RATE_MM_H = 7.5  # WMO: > 7.5 mm/h is "heavy" rain

WMO_TEXT = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle", 56: "Freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Heavy freezing rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Slight showers", 81: "Moderate showers", 82: "Violent showers", 85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


def describe_weather_code(code):
    return WMO_TEXT.get(code, "Unknown")


def classify_weather_condition(weather_code, precipitation_mm_h=None):
    """Map WMO code + current precipitation rate to Clear/Rainy/Heavy Rain/Storm/Unknown.

    Returns (condition, reason). The previous prototype ignored the actual
    precipitation rate and treated unmapped codes (e.g. snow) as 'Clear'.
    """
    rate = None
    try:
        rate = float(precipitation_mm_h) if precipitation_mm_h is not None else None
    except (TypeError, ValueError):
        rate = None

    if weather_code is None and rate is None:
        return "Unknown", "No current weather code or precipitation rate returned."
    if weather_code in STORM_CODES:
        return "Storm", f"WMO code {weather_code}: {describe_weather_code(weather_code)}."
    if weather_code in HEAVY_RAIN_CODES or (rate is not None and rate > HEAVY_RATE_MM_H):
        return "Heavy Rain", f"WMO code {weather_code} / precipitation {rate if rate is not None else 'n/a'} mm/h."
    if weather_code in RAIN_CODES or weather_code in SNOW_CODES or (rate is not None and rate > 0):
        return "Rainy", f"WMO code {weather_code}: {describe_weather_code(weather_code)}."
    return "Clear", f"WMO code {weather_code}: {describe_weather_code(weather_code)}."


def search_locations(query, count=8, prefer_country="PK"):
    """Return a list of candidate places, Pakistani matches first."""
    if not query or not str(query).strip():
        raise ValueError("Please provide a valid place name.")
    params = {"name": str(query).strip(), "count": count, "language": "en", "format": "json"}
    try:
        resp = session.get(GEOCODING_URL, params=params, timeout=(http_client.CONNECT_TIMEOUT, http_client.READ_TIMEOUT))
        resp.raise_for_status()
        results = resp.json().get("results") or []
    except requests.RequestException as error:
        raise ConnectionError(f"Location search failed: {http_client.describe_request_error(error, 'location service')}") from error
    if not results:
        raise ValueError(f"No matching location found for '{query}'.")

    out = []
    for r in results:
        parts = [r.get("name"), r.get("admin1"), r.get("country")]
        out.append({
            "name": r.get("name", ""), "admin1": r.get("admin1", ""), "country": r.get("country", ""),
            "country_code": r.get("country_code", ""), "latitude": r["latitude"], "longitude": r["longitude"],
            "timezone": r.get("timezone", "Unknown"), "population": r.get("population"),
            "label": ", ".join(p for p in parts if p),
        })
    out.sort(key=lambda x: (x["country_code"] != prefer_country, -(x["population"] or 0)))
    return out


def search_location(city_name):
    """Backwards-compatible: best single match."""
    best = search_locations(city_name)[0]
    return {k: best[k] for k in ("name", "country", "latitude", "longitude", "timezone")}


def _window(times, values, start_excl, end_incl):
    """Sum values for hours in (start_excl, end_incl]. Returns (total|None, valid, missing, expected)."""
    expected = int(round((end_incl - start_excl).total_seconds() / 3600))
    total, valid, missing = 0.0, 0, 0
    for t, v in zip(times, values):
        if start_excl < t <= end_incl:
            if v is None:
                missing += 1
            else:
                total += float(v)
                valid += 1
    missing += max(0, expected - valid - missing)  # hours absent from the series
    return (round(total, 2) if valid else None), valid, missing, expected


def get_weather(latitude, longitude, force_refresh=False):
    """Fetch current weather, past-24 h and next-48 h precipitation for a point.

    Cached for 10 minutes. If the live service fails, the last good result is
    returned flagged with stale=True; with no earlier data the error is raised.
    """
    key = ("weather", round(float(latitude), 3), round(float(longitude), 3))
    if not force_refresh:
        cached = http_client.cache_get(key)
        if cached:
            return cached
    try:
        return http_client.cache_set(key, _download_weather(latitude, longitude))
    except (ConnectionError, ValueError) as error:
        stale = http_client.cache_get_stale(key)
        if stale:
            value, age = stale
            return {**value, "stale": True, "stale_age_minutes": int(age // 60), "stale_reason": str(error)}
        raise


def _download_weather(latitude, longitude):
    params = {
        "latitude": latitude, "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m",
        "hourly": "precipitation,temperature_2m,precipitation_probability",
        "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min",
        "past_days": 1, "forecast_days": 3, "timezone": "auto",
    }
    try:
        resp = session.get(WEATHER_URL, params=params, timeout=(http_client.CONNECT_TIMEOUT, http_client.READ_TIMEOUT))
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as error:
        raise ConnectionError(f"Live weather unavailable: {http_client.describe_request_error(error)}") from error
    except ValueError as error:
        raise ConnectionError("Weather service returned an unreadable response.") from error

    current = data.get("current")
    hourly = data.get("hourly") or {}
    if not current or not current.get("time"):
        raise ValueError("Current weather information is unavailable.")
    times_s = hourly.get("time") or []
    precip = hourly.get("precipitation") or []
    temps = hourly.get("temperature_2m") or []
    prob = hourly.get("precipitation_probability") or [None] * len(times_s)
    if not times_s:
        raise ValueError("Hourly weather information is unavailable.")
    if not (len(times_s) == len(precip) == len(temps) == len(prob)):
        raise ValueError("Hourly weather series have inconsistent lengths.")

    now = datetime.fromisoformat(current["time"])
    times = [datetime.fromisoformat(t) for t in times_s]

    past24, p_ok, p_miss, p_exp = _window(times, precip, now - timedelta(hours=24), now)
    next24, n_ok, n_miss, n_exp = _window(times, precip, now, now + timedelta(hours=24))
    next48, n48_ok, _, _ = _window(times, precip, now, now + timedelta(hours=48))

    fut = [(t, v) for t, v in zip(times, precip) if now < t <= now + timedelta(hours=24) and v is not None]
    peak_hourly = max((v for _, v in fut), default=None)
    fut_prob = [p for t, p in zip(times, prob) if now < t <= now + timedelta(hours=24) and p is not None]
    peak_prob = max(fut_prob, default=None)

    if p_ok == 0:
        status, quality = "unavailable", "No valid hourly rainfall values returned."
    elif p_ok < p_exp:
        status, quality = "incomplete", f"Partial coverage: {p_ok}/{p_exp} hourly values available."
    elif past24 == 0:
        status, quality = "zero", "24 valid hourly values. No precipitation in this model dataset."
    else:
        status, quality = "positive", "24 valid hourly values available."

    condition, reason = classify_weather_condition(current.get("weather_code"), current.get("precipitation"))

    result = {
        "latitude": data.get("latitude", latitude), "longitude": data.get("longitude", longitude),
        "current": current,
        "hourly": {"time": times_s, "precipitation": precip, "temperature": temps, "precipitation_probability": prob},
        "daily": data.get("daily") or {},
        "now": current["time"],
        "recent_precipitation_total_mm": past24,
        "previous_24h_precipitation_mm": past24,
        "previous_24h_hours_available": p_ok, "previous_24h_hours_missing": p_miss, "previous_24h_hours_expected": p_exp,
        "next_24h_precipitation_mm": next24, "next_24h_hours_available": n_ok,
        "next_48h_precipitation_mm": next48,
        "peak_hourly_next_24h_mm": peak_hourly, "peak_probability_next_24h": peak_prob,
        "rainfall_status": status, "rainfall_quality": quality,
        "weather_condition": condition, "weather_condition_reason": reason,
        "weather_description": describe_weather_code(current.get("weather_code")),
        "timezone": data.get("timezone", "Unknown"), "model_timezone": data.get("timezone", "Unknown"),
        "retrieved_at": datetime.now().astimezone().isoformat(),
        "data_source": DATA_SOURCE,
    }
    return result
