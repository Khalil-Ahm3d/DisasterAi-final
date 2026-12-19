import unittest
import conftest_helpers  # noqa: F401
from agents.data_agent import DataCollectionAgent
from agents.response_agent import EmergencyResponseAgent
from agents.workflow import DisasterLensWorkflow
from utils.pdf_generator import generate_assessment_pdf


class DataAgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = DataCollectionAgent()

    def test_unknown_weather_is_accepted(self):  # regression: used to be rejected
        r = self.agent.validate_data("Lahore", 5, "Stable", "Unknown")
        self.assertTrue(r["valid"], r["errors"])
        self.assertTrue(any("Weather condition is unknown" in w for w in r["warnings"]))

    def test_normalises_case(self):
        r = self.agent.validate_data("Lahore", "5", "rising", "heavy rain")
        self.assertEqual((r["river_condition"], r["weather_condition"], r["rainfall_mm"]), ("Rising", "Heavy Rain", 5.0))

    def test_errors_collected(self):
        r = self.agent.validate_data("  ", -3, "Flooded", "Foggy", data_source="")
        self.assertFalse(r["valid"])
        self.assertGreaterEqual(len(r["errors"]), 5)

    def test_mixed_source_labels_are_accepted(self):  # regression: whitelist rejected them
        r = self.agent.validate_data("Lahore", 5, "Stable", "Clear", data_source="Mixed (live + manual)")
        self.assertTrue(r["valid"])

    def test_partial_coverage_warning(self):
        r = self.agent.validate_data("X", 5, "Stable", "Clear", context={"rainfall_hours_available": 20, "rainfall_hours_expected": 24})
        self.assertTrue(any("20/24" in w for w in r["warnings"]))


class ResponseAgentTests(unittest.TestCase):
    def _resp(self, river):
        wf = DisasterLensWorkflow().run("X", 20, river, "Clear")
        return wf["emergency_response"]["recommendations"]

    def test_river_specific_advice_present(self):  # regression: was dead code
        self.assertTrue(any("rising" in r.lower() for r in self._resp("Rising")))
        self.assertTrue(any("critical" in r.lower() for r in self._resp("Critical")))

    def test_no_river_advice_when_stable(self):
        self.assertFalse(any("River level is" in r for r in self._resp("Stable")))


class WorkflowTests(unittest.TestCase):
    def test_success_and_report_contents(self):
        ctx = {"latitude": 31.5, "longitude": 74.3, "timezone": "Asia/Karachi", "data_retrieved_at": "2026-12-19T14:16:00+05:00",
               "forecast_next_24h_mm": 42.0}
        src = {"rainfall": "Open-Meteo Forecast API", "weather": "User entered", "river": "Not available"}
        r = DisasterLensWorkflow().run("Lahore", 45, "Rising", "Rainy", "Mixed (live + manual)", src, ctx)
        self.assertTrue(r["success"])
        self.assertEqual([t["status"] for t in r["agent_trace"]], ["completed"] * 4)
        rep = r["report_result"]["report"]
        for key in ("inputs", "data_sources", "timestamps", "data_quality", "limitations", "location_details"):
            self.assertIn(key, rep)
        self.assertEqual(rep["inputs"]["rainfall_mm"], 45.0)
        self.assertEqual(rep["timestamps"]["data_retrieved_at"], ctx["data_retrieved_at"])
        pdf = generate_assessment_pdf(rep)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_invalid_input_stops_at_agent_1(self):
        r = DisasterLensWorkflow().run("", -1, "Stable", "Clear")
        self.assertFalse(r["success"])
        self.assertEqual(r["failed_agent"], "Data Collection Agent")
        self.assertEqual(len(r["agent_trace"]), 1)

    def test_pdf_survives_hostile_text_and_empty_report(self):
        self.assertTrue(generate_assessment_pdf({}).startswith(b"%PDF"))
        r = DisasterLensWorkflow().run("<b>Lahore & co</b>", 5, "Stable", "Clear")
        self.assertTrue(generate_assessment_pdf(r["report_result"]["report"]).startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
