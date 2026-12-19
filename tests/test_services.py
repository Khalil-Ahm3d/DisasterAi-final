import unittest
from datetime import date, timedelta

import requests

import conftest_helpers as H
from services import flood_service, http_client, live, overview, weather_service as ws


class WeatherServiceTests(unittest.TestCase):
    def setUp(self):
        http_client.cache_clear()
        self._orig = ws.session

    def tearDown(self):
        ws.session = self._orig

    def test_windows_and_status(self):
        ws.session = H.FakeSession(H.weather_payload(past=1.0, future=0.5))
        w = ws.get_weather(31.5, 74.3)
        self.assertEqual(w["previous_24h_precipitation_mm"], 24.0)
        self.assertEqual(w["next_24h_precipitation_mm"], 12.0)
        self.assertEqual(w["next_48h_precipitation_mm"], 24.0)
        self.assertEqual(w["rainfall_status"], "positive")
        self.assertEqual(w["weather_condition"], "Rainy")

    def test_missing_hours_not_zero_and_flagged(self):
        # indices 15..38 are the past-24h window (now = 19th 14:15, series starts 18th 00:00)
        ws.session = H.FakeSession(H.weather_payload(none_hours=(20, 21, 22)))
        w = ws.get_weather(31.5, 74.3, force_refresh=True)
        self.assertEqual(w["rainfall_status"], "incomplete")
        self.assertEqual(w["previous_24h_hours_available"], 21)
        self.assertEqual(w["previous_24h_hours_missing"], 3)
        self.assertEqual(w["previous_24h_precipitation_mm"], 21.0)

    def test_all_missing_is_none_not_zero(self):
        p = H.weather_payload()
        p["hourly"]["precipitation"] = [None] * len(p["hourly"]["precipitation"])
        ws.session = H.FakeSession(p)
        w = ws.get_weather(1, 2, force_refresh=True)
        self.assertIsNone(w["previous_24h_precipitation_mm"])
        self.assertEqual(w["rainfall_status"], "unavailable")

    def test_cache_avoids_second_request(self):
        fake = H.FakeSession(H.weather_payload())
        ws.session = fake
        ws.get_weather(10, 20)
        ws.get_weather(10, 20)
        self.assertEqual(len(fake.calls), 1)
        ws.get_weather(10, 20, force_refresh=True)
        self.assertEqual(len(fake.calls), 2)

    def test_errors_become_connection_error(self):
        ws.session = H.FakeSession(error=requests.ConnectionError("down"))
        with self.assertRaises(ConnectionError):
            ws.get_weather(1, 2, force_refresh=True)
        ws.session = H.FakeSession({"hourly": {}, "current": None})
        with self.assertRaises(ValueError):
            ws.get_weather(3, 4, force_refresh=True)

    def test_classification(self):
        c = ws.classify_weather_condition
        self.assertEqual(c(0, 0)[0], "Clear")
        self.assertEqual(c(3, 0)[0], "Clear")
        self.assertEqual(c(61, 0.2)[0], "Rainy")
        self.assertEqual(c(3, 1.5)[0], "Rainy")      # precipitation rate wins over an 'overcast' code
        self.assertEqual(c(65, 3)[0], "Heavy Rain")
        self.assertEqual(c(3, 9)[0], "Heavy Rain")
        self.assertEqual(c(95, 0)[0], "Storm")
        self.assertEqual(c(73, 0.3)[0], "Rainy")      # snow was wrongly 'Clear' before
        self.assertEqual(c(None, None)[0], "Unknown")

    def test_search_prefers_pakistan(self):
        payload = {"results": [
            {"name": "Lahore", "country": "USA", "country_code": "US", "latitude": 1, "longitude": 2, "population": 99999999},
            {"name": "Lahore", "admin1": "Punjab", "country": "Pakistan", "country_code": "PK", "latitude": 31.5, "longitude": 74.3, "population": 1000}]}
        ws.session = H.FakeSession(payload)
        res = ws.search_locations("Lahore")
        self.assertEqual(res[0]["country_code"], "PK")
        self.assertIn("Punjab", res[0]["label"])
        ws.session = H.FakeSession({"results": []})
        with self.assertRaises(ValueError):
            ws.search_locations("zzzzzz")
        with self.assertRaises(ValueError):
            ws.search_locations("  ")


class FloodServiceTests(unittest.TestCase):
    TODAY = date(2026, 12, 19)

    def series(self, past, future):
        start = self.TODAY - timedelta(days=len(past))
        vals = past + future
        return [(start + timedelta(days=i)).isoformat() for i in range(len(vals))], vals

    def test_stable_rising_critical_unknown(self):
        base = [10.0] * 30
        t, v = self.series(base, [10, 10, 11, 10, 10, 10, 10])
        self.assertEqual(flood_service.classify_river(t, v, self.TODAY)["condition"], "Stable")
        t, v = self.series(base, [10, 12, 15, 17, 14, 12, 11])
        self.assertEqual(flood_service.classify_river(t, v, self.TODAY)["condition"], "Rising")
        t, v = self.series(base, [10, 20, 35, 45, 30, 20, 15])
        self.assertEqual(flood_service.classify_river(t, v, self.TODAY)["condition"], "Critical")
        t, v = self.series([0.0] * 30, [0.0] * 7)
        self.assertEqual(flood_service.classify_river(t, v, self.TODAY)["condition"], "Unknown")
        t, v = self.series([None] * 30, [None] * 7)
        self.assertEqual(flood_service.classify_river(t, v, self.TODAY)["condition"], "Unknown")

    def test_api_failure_never_raises(self):
        orig = flood_service.session
        http_client.cache_clear()
        try:
            flood_service.session = H.FakeSession(error=requests.ConnectionError("x"))
            r = flood_service.get_river_outlook(1, 2, force_refresh=True)
            self.assertFalse(r["available"])
            self.assertEqual(r["condition"], "Unknown")
            flood_service.session = H.FakeSession(status=400, payload={"error": True})
            self.assertFalse(flood_service.get_river_outlook(3, 4, force_refresh=True)["available"])
        finally:
            flood_service.session = orig


class LiveAndOverviewTests(unittest.TestCase):
    def fake_live(self, lat=0, lon=0, rain=30.0):
        w = {"previous_24h_precipitation_mm": rain, "weather_condition": "Rainy", "next_24h_precipitation_mm": 10.0,
             "next_48h_precipitation_mm": 12.0, "retrieved_at": "t", "now": "n", "timezone": "Asia/Karachi",
             "previous_24h_hours_available": 24, "previous_24h_hours_expected": 24}
        return {"weather": w if rain is not None else None, "river": {"condition": "Rising", "available": True},
                "errors": [] if rain is not None else ["Weather service connection failed: boom"]}

    def test_derive_and_label_sources(self):
        lv = self.fake_live()
        d = live.derive_inputs(lv)
        self.assertEqual((d["rainfall"], d["river_condition"], d["weather_condition"]), (30.0, "Rising", "Rainy"))
        src, summary = live.label_sources(d, d, True)
        self.assertEqual(summary, "Open-Meteo live data")
        edited = {**d, "rainfall": 55.0}
        src, summary = live.label_sources(edited, d, True)
        self.assertEqual((src["rainfall"], summary), (live.SRC_MANUAL, "Mixed (live + manual)"))
        src, summary = live.label_sources({"rainfall": 5, "river_condition": "Unknown", "weather_condition": "Clear"}, d, False)
        self.assertEqual(summary, "Manual")
        self.assertEqual(src["river"], live.SRC_NONE)

    def test_scan_handles_failures_and_sorts(self):
        cities = [{"name": "A", "admin1": "P", "latitude": 1, "longitude": 1},
                  {"name": "B", "admin1": "P", "latitude": 2, "longitude": 2},
                  {"name": "C", "admin1": "P", "latitude": 3, "longitude": 3}]

        def fetch(lat, lon, force_refresh=False):
            return self.fake_live(rain={1: 5.0, 2: None, 3: 80.0}[lat])
        rows = overview.scan_cities(cities, fetch=fetch, workers=3)
        self.assertEqual([r["city"] for r in rows], ["C", "A", "B"])
        self.assertIsNone(rows[-1]["score"])
        self.assertIn("boom", rows[-1]["error"])
        self.assertGreater(rows[0]["score"], rows[1]["score"])


if __name__ == "__main__":
    unittest.main()
