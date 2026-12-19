"""National overview: score many cities with live data (parallel, fault tolerant)."""
from concurrent.futures import ThreadPoolExecutor

from agents.workflow import DisasterLensWorkflow
from services.live import build_context, derive_inputs, fetch_live, label_sources


def assess_city(city, fetch=fetch_live):
    row = {"city": city["name"], "province": city.get("admin1", ""), "latitude": city["latitude"],
           "longitude": city["longitude"], "score": None, "level": None, "rain_24h_mm": None,
           "rain_next_24h_mm": None, "river": "Unknown", "weather": "Unknown", "confidence": None, "error": None}
    live = fetch(city["latitude"], city["longitude"])
    inputs = derive_inputs(live)
    row.update(rain_24h_mm=inputs["rainfall"], river=inputs["river_condition"], weather=inputs["weather_condition"])
    if live["errors"] or inputs["rainfall"] is None:
        row["error"] = (live["errors"] or ["Rainfall data unavailable."])[0]
        return row
    sources, summary = label_sources(inputs, inputs, True)
    result = DisasterLensWorkflow().run(
        city["name"], inputs["rainfall"], inputs["river_condition"], inputs["weather_condition"],
        data_source=summary, sources=sources, context=build_context(live, city))
    if not result["success"]:
        row["error"] = "; ".join(result["errors"])
        return row
    a = result["assessment"]
    row.update(score=a["risk_score"], level=a["risk_level"], confidence=a["data_confidence"],
               rain_next_24h_mm=(live["weather"] or {}).get("next_24h_precipitation_mm"))
    return row


def scan_cities(cities, fetch=fetch_live, workers=4):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda c: assess_city(c, fetch), cities))
    rows.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), r["city"]))
    return rows
