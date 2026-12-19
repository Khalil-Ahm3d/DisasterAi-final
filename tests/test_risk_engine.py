import unittest
import conftest_helpers  # noqa: F401
from services.risk_engine import assess_flood_risk, classify_risk, normalize_label, RIVER_CONDITIONS


class RiskEngineTests(unittest.TestCase):
    def test_documented_example_is_50_high(self):
        r = assess_flood_risk(45, "Rising", "Rainy")
        self.assertEqual((r["rainfall_score"], r["river_score"], r["weather_score"], r["score"]), (20, 25, 5, 50))
        self.assertEqual(r["risk_level"], "High")

    def test_rainfall_band_edges(self):
        pts = {m: assess_flood_risk(m, "Stable", "Clear")["rainfall_score"] for m in (0, 10, 10.1, 30, 30.1, 60, 60.1, 100, 100.1)}
        self.assertEqual(list(pts.values()), [0, 0, 10, 10, 20, 20, 30, 30, 40])

    def test_level_boundaries(self):
        self.assertEqual([classify_risk(s) for s in (0, 24, 25, 49, 50, 74, 75, 100)],
                         ["Low", "Low", "Moderate", "Moderate", "High", "High", "Very High", "Very High"])

    def test_max_score_is_100(self):
        self.assertEqual(assess_flood_risk(500, "Critical", "Storm")["score"], 100)

    def test_case_insensitive_and_unknown_weather_allowed(self):
        r = assess_flood_risk("12", "  rising ", "heavy rain")
        self.assertEqual((r["river_score"], r["weather_score"]), (25, 15))
        r = assess_flood_risk(5, "Stable", "Unknown")
        self.assertEqual(r["data_confidence"], "Limited")

    def test_unknown_river_and_weather_lowers_confidence(self):
        self.assertEqual(assess_flood_risk(5, "Unknown", "Unknown")["data_confidence"], "Low")

    def test_invalid_inputs(self):
        for bad in (None, "abc", -1, float("nan"), float("inf"), True, 5000):
            with self.assertRaises(ValueError, msg=str(bad)):
                assess_flood_risk(bad, "Stable", "Clear")
        with self.assertRaises(ValueError):
            assess_flood_risk(1, "Flooded", "Clear")

    def test_outlook_never_changes_score(self):
        a, b = assess_flood_risk(20, "Stable", "Clear"), assess_flood_risk(20, "Stable", "Clear", forecast_24h_mm=90)
        self.assertEqual(a["score"], b["score"])
        self.assertTrue(any("Outlook" in f for f in b["contributing_factors"]))

    def test_normalize_blank_is_unknown(self):
        self.assertEqual(normalize_label("", RIVER_CONDITIONS, "river"), "Unknown")


if __name__ == "__main__":
    unittest.main()
