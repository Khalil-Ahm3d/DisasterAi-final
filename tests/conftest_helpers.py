"""Shared test helpers (fake HTTP session + canned API payloads)."""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def raise_for_status(self):
        import requests
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payload=None, status=200, error=None):
        self.payload, self.status, self.error, self.calls = payload, status, error, []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        return FakeResponse(self.payload, self.status)


def weather_payload(now="2026-12-19T14:15", past=1.0, future=0.5, code=63, none_hours=(), hours=96, start="2026-12-18T00:00"):
    """96 hourly values starting yesterday 00:00 (past_days=1, forecast_days=3)."""
    t0 = datetime.fromisoformat(start)
    times = [(t0 + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(hours)]
    nowdt = datetime.fromisoformat(now)
    precip = []
    for i, t in enumerate(times):
        v = past if datetime.fromisoformat(t) <= nowdt else future
        precip.append(None if i in none_hours else v)
    return {"latitude": 31.5, "longitude": 74.3, "timezone": "Asia/Karachi",
            "current": {"time": now, "temperature_2m": 14.0, "relative_humidity_2m": 70, "precipitation": 0.4,
                        "rain": 0.4, "weather_code": code, "wind_speed_10m": 9.0},
            "hourly": {"time": times, "precipitation": precip, "temperature_2m": [10.0] * hours,
                       "precipitation_probability": [40] * hours},
            "daily": {}}
