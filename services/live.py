"""Combine live weather + river data into assessment inputs."""
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

from services.flood_service import DATA_SOURCE as RIVER_SOURCE, get_river_outlook
from services.weather_service import DATA_SOURCE as WEATHER_SOURCE, get_weather

SRC_RAIN = f"{WEATHER_SOURCE} (model total, past 24 h)"
SRC_WEATHER = f"{WEATHER_SOURCE} (current conditions)"
SRC_RIVER = RIVER_SOURCE
SRC_MANUAL = "User entered"
SRC_NONE = "Not available"


DEADLINE_SECONDS = 22  # hard cap so the UI can never wait longer than this


def fetch_live(latitude, longitude, force_refresh=False, deadline=DEADLINE_SECONDS):
    """Fetch weather (required) and river outlook (optional) in parallel. Never raises or hangs."""
    errors, weather, river = [], None, None
    pool = ThreadPoolExecutor(max_workers=2)
    fw = pool.submit(get_weather, latitude, longitude, force_refresh)
    fr = pool.submit(get_river_outlook, latitude, longitude, force_refresh)
    end = time.monotonic() + deadline
    try:
        weather = fw.result(timeout=max(0.1, end - time.monotonic()))
    except FutureTimeout:
        errors.append("Live weather timed out. The weather service is slow or unreachable; press Refresh to retry.")
    except (ConnectionError, ValueError) as error:
        errors.append(str(error))
    except Exception as error:  # unexpected parsing problem: report, do not crash the page
        errors.append(f"Unexpected weather error: {error}")
    try:
        river = fr.result(timeout=max(0.1, end - time.monotonic()))
    except FutureTimeout:
        river = {"available": False, "condition": "Unknown", "reason": "River data timed out."}
    except Exception as error:
        river = {"available": False, "condition": "Unknown", "reason": f"River data unavailable: {error}"}
    pool.shutdown(wait=False)  # never block on a hung request
    return {"weather": weather, "river": river, "errors": errors}


def derive_inputs(live):
    """Turn a fetch_live() result into assessment inputs (rainfall may be None)."""
    weather, river = live.get("weather"), live.get("river")
    rainfall = weather.get("previous_24h_precipitation_mm") if weather else None
    return {
        "rainfall": rainfall,
        "weather_condition": weather.get("weather_condition", "Unknown") if weather else "Unknown",
        "river_condition": (river or {}).get("condition", "Unknown"),
    }


def build_context(live, location=None):
    """Context passed through the agents and into the report."""
    weather, river = live.get("weather") or {}, live.get("river") or {}
    loc = location or {}
    return {
        "latitude": loc.get("latitude"), "longitude": loc.get("longitude"),
        "timezone": weather.get("timezone") or loc.get("timezone"),
        "data_retrieved_at": weather.get("retrieved_at"),
        "observation_time_local": weather.get("now"),
        "rainfall_hours_available": weather.get("previous_24h_hours_available"),
        "rainfall_hours_expected": weather.get("previous_24h_hours_expected"),
        "forecast_next_24h_mm": weather.get("next_24h_precipitation_mm"),
        "forecast_next_48h_mm": weather.get("next_48h_precipitation_mm"),
        "river_detail": {k: river.get(k) for k in
                         ("condition", "reason", "current_m3s", "baseline_median_m3s", "peak_m3s",
                          "peak_date", "ratio_to_baseline", "caveat")} if river else None,
    }


def label_sources(final, live_inputs, live_available):
    """Decide per-input provenance: live value unchanged -> live source, else user entered."""
    def same_num(a, b):
        return a is not None and b is not None and abs(float(a) - float(b)) < 0.05

    def categorical(value, live_value, live_src):
        if value == "Unknown":
            return SRC_NONE
        if live_available and value == live_value:
            return live_src
        return SRC_MANUAL

    src = {
        "rainfall": SRC_RAIN if live_available and same_num(final["rainfall"], live_inputs["rainfall"]) else SRC_MANUAL,
        "weather": categorical(final["weather_condition"], live_inputs["weather_condition"], SRC_WEATHER),
        "river": categorical(final["river_condition"], live_inputs["river_condition"], SRC_RIVER),
    }
    live_n = sum(1 for v in src.values() if v in (SRC_RAIN, SRC_WEATHER, SRC_RIVER))
    summary = "Manual" if live_n == 0 else ("Open-Meteo live data" if live_n == 3 else "Mixed (live + manual)")
    return src, summary
