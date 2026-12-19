"""Modelled river-discharge outlook from the Open-Meteo Flood API (GloFAS-based).

IMPORTANT: this is *modelled* discharge for the nearest ~5 km grid cell, not a
river-gauge reading. Converting discharge to Stable / Rising / Critical uses
simple heuristic thresholds (below) that are NOT validated or official.
Users can always override the derived river condition in the app.
"""
from datetime import date, datetime, timedelta, timezone
from statistics import median

import requests

from services import http_client

FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
DATA_SOURCE = "Open-Meteo Flood API (modelled river discharge)"

session = http_client.create_session()

# --- heuristic thresholds (documented assumptions; see docs/REVIEW_AND_CHANGES.md) ---
HISTORY_DAYS = 30            # baseline window
OUTLOOK_DAYS = 5             # look-ahead window for the peak
CRITICAL_RATIO = 3.0         # peak >= 3x baseline median  -> Critical
RISING_RATIO = 1.5           # peak >= 1.5x baseline median -> Rising
RISING_GROWTH = 0.25         # +25% vs today AND ratio >= 1.2 -> Rising
MIN_BASELINE_M3S = 0.5       # below this the grid cell has no meaningful river


def classify_river(times, values, today=None):
    """Derive a river condition and supporting numbers from a daily discharge series."""
    today = today or datetime.now(timezone.utc).date()
    points = []
    for t, v in zip(times, values):
        d = t if isinstance(t, date) else date.fromisoformat(t)
        points.append((d, None if v is None else float(v)))

    past = [v for d, v in points if d < today and v is not None]
    future = [(d, v) for d, v in points if today <= d <= today + timedelta(days=OUTLOOK_DAYS) and v is not None]
    today_val = next((v for d, v in points if d == today and v is not None), None)
    current = today_val if today_val is not None else (past[-1] if past else None)

    base = {"current_m3s": current, "baseline_median_m3s": None, "peak_m3s": None,
            "peak_date": None, "ratio_to_baseline": None, "growth_vs_current": None}

    if current is None or not past:
        return {**base, "condition": "Unknown", "reason": "No river-discharge values available for this location."}

    baseline = median(past[-HISTORY_DAYS:])
    base["baseline_median_m3s"] = baseline
    if baseline < MIN_BASELINE_M3S:
        return {**base, "condition": "Unknown",
                "reason": "Modelled discharge is negligible here (no significant river in the nearest grid cell)."}

    peak_date, peak = max(future, key=lambda x: x[1]) if future else (today, current)
    peak = max(peak, current)
    ratio = peak / baseline
    growth = (peak - current) / current if current > 0 else 0.0
    base.update({"peak_m3s": peak, "peak_date": peak_date.isoformat(),
                 "ratio_to_baseline": ratio, "growth_vs_current": growth})

    if ratio >= CRITICAL_RATIO:
        cond, why = "Critical", f"Modelled discharge is forecast to reach {ratio:.1f}x the {HISTORY_DAYS}-day median."
    elif ratio >= RISING_RATIO or (growth >= RISING_GROWTH and ratio >= 1.2):
        cond, why = "Rising", f"Modelled discharge is {ratio:.1f}x the {HISTORY_DAYS}-day median and/or rising ({growth:+.0%})."
    else:
        cond, why = "Stable", f"Modelled discharge stays near its {HISTORY_DAYS}-day median ({ratio:.1f}x)."
    return {**base, "condition": cond, "reason": why}


def get_river_outlook(latitude, longitude, force_refresh=False):
    """Never raises: returns {'available': False, ...} when the data cannot be obtained."""
    key = ("river", round(float(latitude), 3), round(float(longitude), 3))
    if not force_refresh:
        cached = http_client.cache_get(key)
        if cached:
            return cached

    unavailable = {"available": False, "condition": "Unknown", "data_source": DATA_SOURCE,
                   "retrieved_at": datetime.now().astimezone().isoformat()}
    params = {"latitude": latitude, "longitude": longitude, "daily": "river_discharge",
              "past_days": HISTORY_DAYS, "forecast_days": 7}
    try:
        resp = session.get(FLOOD_URL, params=params, timeout=(http_client.CONNECT_TIMEOUT, http_client.READ_TIMEOUT))
        resp.raise_for_status()
        daily = resp.json().get("daily") or {}
        times, values = daily.get("time") or [], daily.get("river_discharge") or []
        if not times or len(times) != len(values):
            return {**unavailable, "reason": "Flood API returned no discharge series."}
    except (requests.RequestException, ValueError) as error:
        stale = http_client.cache_get_stale(key)
        if stale:
            value, age = stale
            return {**value, "stale": True, "stale_age_minutes": int(age // 60)}
        return {**unavailable, "reason": f"River data unavailable: {http_client.describe_request_error(error, 'river-data service')}"}

    analysis = classify_river(times, values)
    result = {**unavailable, "available": analysis["condition"] != "Unknown" or any(v is not None for v in values),
              **analysis, "series": {"time": times, "river_discharge": values}, "unit": "m³/s",
              "caveat": ("Modelled discharge for the nearest ~5 km grid cell, not a river-gauge reading. "
                         "Thresholds are heuristic and unvalidated.")}
    return http_client.cache_set(key, result)
