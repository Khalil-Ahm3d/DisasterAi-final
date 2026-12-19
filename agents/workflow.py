"""Sequential orchestration of the four agents, with a per-agent trace."""
import time

from agents.data_agent import DataCollectionAgent
from agents.report_agent import ReportGenerationAgent
from agents.response_agent import EmergencyResponseAgent
from agents.risk_agent import RiskAssessmentAgent


class DisasterLensWorkflow:
    """Agent 1 (data) -> Agent 2 (risk) -> Agent 3 (response) -> Agent 4 (report)."""

    def __init__(self):
        self.data_agent = DataCollectionAgent()
        self.risk_agent = RiskAssessmentAgent()
        self.response_agent = EmergencyResponseAgent()
        self.report_agent = ReportGenerationAgent()

    def run(self, location, rainfall, river_condition, weather_condition,
            data_source="Manual", sources=None, context=None):
        log, trace = [], []

        def fail(agent, errors):
            return {"success": False, "failed_agent": agent, "errors": errors,
                    "workflow_log": log, "agent_trace": trace}

        def step(name, call, ok_key, summarise):
            """Run one agent, record timing/status, never let an exception escape."""
            start = time.perf_counter()
            try:
                out = call()
                ok = bool(out.get(ok_key, False))
                errors = out.get("errors") or ([out["error"]] if out.get("error") else [])
            except Exception as error:
                out, ok, errors = {}, False, [str(error)]
            trace.append({
                "agent": name, "status": "completed" if ok else "failed",
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                "summary": summarise(out) if ok else "; ".join(errors) or "Failed.",
            })
            if ok:
                log.append(f"{name}: completed.")
            return out, ok, errors

        validated, ok, errors = step(
            "Data Collection Agent",
            lambda: self.data_agent.validate_data(location, rainfall, river_condition,
                                                  weather_condition, data_source, sources, context),
            "valid", lambda o: f"Inputs validated and normalised; {len(o['warnings'])} data-quality warning(s).")
        if not ok:
            return fail("Data Collection Agent", errors)

        assessment, ok, errors = step(
            "Risk Assessment Agent", lambda: self.risk_agent.analyze(validated), "success",
            lambda o: f"Score {o['risk_score']}/100 -> {o['risk_level']} (confidence: {o['data_confidence']}).")
        if not ok:
            return fail("Risk Assessment Agent", errors)

        response, ok, errors = step(
            "Emergency Response Agent", lambda: self.response_agent.generate_response(assessment), "success",
            lambda o: f"{len(o['recommendations'])} recommendation(s) prepared.")
        if not ok:
            return fail("Emergency Response Agent", errors)

        report_result, ok, errors = step(
            "Report Generation Agent", lambda: self.report_agent.generate_report(assessment, response), "success",
            lambda o: "Structured report assembled (inputs, sources, timestamps, limitations).")
        if not ok:
            return fail("Report Generation Agent", errors)

        return {
            "success": True, "location": location, "validated_data": validated,
            "assessment": assessment, "emergency_response": response, "report_result": report_result,
            "workflow_log": log, "agent_trace": trace,
        }
