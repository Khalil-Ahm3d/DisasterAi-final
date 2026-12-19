"""DisasterLens AI v2: live flood-risk assessment and preparedness dashboard (Streamlit)."""
import json
from datetime import datetime

import pandas as pd
import streamlit as st

from agents.workflow import DisasterLensWorkflow
from services.cities import city_dicts
from services.live import build_context, derive_inputs, fetch_live, label_sources
from services.overview import scan_cities
from services.risk_engine import (MAX_POINTS, RAINFALL_BANDS, RIVER_CONDITIONS, RIVER_POINTS,
                                  WEATHER_CONDITIONS, WEATHER_POINTS)
from services.weather_service import search_locations
from ui import charts, theme
from ui.theme import esc, pill
from utils.pdf_generator import generate_assessment_pdf

st.set_page_config(page_title="DisasterLens AI", page_icon="🌊", layout="wide", initial_sidebar_state="collapsed")
st.markdown(theme.CSS, unsafe_allow_html=True)

DISCLAIMER = ("DisasterLens AI is an experimental decision-support prototype, not an official flood forecast or "
              "warning service. Its score is illustrative and unvalidated. Always follow instructions from official "
              "authorities (e.g. PMD, NDMA, provincial disaster-management authorities).")


# ----------------------------------------------------------------- state
def init_state():
    defaults = {"loc": None, "live": None, "search_results": [], "overview": None,
                "in_rain": 0.0, "in_river": "Unknown", "in_weather": "Unknown", "manual_ok": False}
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def location_key(loc):
    return f"{float(loc['latitude']):.3f},{float(loc['longitude']):.3f}"


def apply_live_defaults(live):
    """Pre-fill the editable inputs with live values (called after each fetch)."""
    d = derive_inputs(live)
    st.session_state.in_rain = round(float(d["rainfall"]), 1) if d["rainfall"] is not None else 0.0
    st.session_state.in_river = d["river_condition"]
    st.session_state.in_weather = d["weather_condition"]


def ensure_live(loc, force=False):
    key = location_key(loc)
    live = st.session_state.live
    if force or live is None or live["key"] != key:
        with st.spinner(f"Fetching live weather and river data for {loc['name']}..."):
            result = fetch_live(loc["latitude"], loc["longitude"], force_refresh=force)
        st.session_state.live = {"key": key, "fetched_at": datetime.now().astimezone(), **result}
        apply_live_defaults(st.session_state.live)
        st.session_state.manual_ok = False
    return st.session_state.live


# ----------------------------------------------------------------- header
def render_header():
    st.markdown(
        '<div class="dl-hero"><h1>🌊 DisasterLens AI</h1>'
        "<p>Live flood-risk assessment and emergency preparedness for Pakistan.</p>"
        '<span class="dl-chip">Prototype decision-support tool · not an official warning service</span></div>',
        unsafe_allow_html=True)


# ----------------------------------------------------------------- step 1: location
def pick_location():
    st.markdown(theme.step_label(1, "Choose a location"), unsafe_allow_html=True)
    with st.container(border=True):
        mode = st.radio("Location mode", ["Major Pakistani city", "Search any place"], horizontal=True,
                        label_visibility="collapsed")
        loc = None
        if mode == "Major Pakistani city":
            cities = city_dicts()
            labels = [c["label"] for c in cities]
            default = 1 if st.session_state.loc is None else next(
                (i for i, c in enumerate(cities) if c["label"] == st.session_state.loc.get("label")), 1)
            choice = st.selectbox("City", labels, index=default)
            loc = cities[labels.index(choice)]
        else:
            c1, c2 = st.columns([5, 1])
            query = c1.text_input("Place name", placeholder="e.g. Skardu, Larkana, Dera Ghazi Khan")
            if c2.button("Search", use_container_width=True) and query.strip():
                try:
                    with st.spinner("Searching..."):
                        st.session_state.search_results = search_locations(query)
                except (ValueError, ConnectionError) as error:
                    st.session_state.search_results = []
                    st.error(str(error))
            results = st.session_state.search_results
            if results:
                labels = [r["label"] for r in results]
                loc = results[labels.index(st.selectbox("Matching places", labels))]
            else:
                st.caption("Search for a place, then pick the right match.")
    if loc:
        st.session_state.loc = loc
    return st.session_state.loc


# ----------------------------------------------------------------- step 2: live data
def render_live_panel(loc, live):
    weather, river = live["weather"], live["river"]
    st.markdown(theme.step_label(2, "Live conditions"), unsafe_allow_html=True)
    head, btn = st.columns([5, 1])
    if weather:
        head.markdown(f"**{esc(loc['label'])}** &nbsp;·&nbsp; <span class='dl-small'>model observation time "
                      f"{esc(str(weather['now']).replace('T', ' '))} ({esc(weather['timezone'])}) · fetched "
                      f"{live['fetched_at'].strftime('%H:%M')} · data are cached for up to 10 minutes</span>",
                      unsafe_allow_html=True)
    else:
        head.markdown(f"**{esc(loc['label'])}**")
    if btn.button("↻ Refresh", use_container_width=True, help="Fetch the latest data now"):
        ensure_live(loc, force=True)
        st.rerun()

    if not weather:
        for error in live["errors"]:
            st.error(f"Live weather unavailable: {error}")
        st.info("You can still run an assessment by entering the values yourself in Step 3.")
        return

    cur = weather["current"]
    m = st.columns(6)
    m[0].metric("Temperature", f"{cur.get('temperature_2m', 'n/a')} °C")
    m[1].metric("Humidity", f"{cur.get('relative_humidity_2m', 'n/a')} %")
    m[2].metric("Wind", f"{cur.get('wind_speed_10m', 'n/a')} km/h")
    past = weather["previous_24h_precipitation_mm"]
    m[3].metric("Rain, past 24 h", "n/a" if past is None else f"{past:.1f} mm")
    nxt = weather["next_24h_precipitation_mm"]
    m[4].metric("Rain, next 24 h", "n/a" if nxt is None else f"{nxt:.1f} mm")
    prob = weather["peak_probability_next_24h"]
    m[5].metric("Peak chance of rain", "n/a" if prob is None else f"{prob:.0f} %")
    st.caption(f"Now: {weather['weather_description']} · {weather['rainfall_quality']}")

    has_river_chart = bool(river and river.get("available") and river.get("series"))
    if has_river_chart:
        left, right = st.columns([3, 2])
        right.plotly_chart(charts.river_discharge(river), use_container_width=True, key="chart_river")
    else:
        left = st.container()
    left.plotly_chart(charts.hourly_rainfall(weather), use_container_width=True, key="chart_hourly")
    if river:
        if river.get("available"):
            st.markdown(f'<div class="dl-callout"><b>River outlook (modelled):</b> {pill(river["condition"], color="#1E293B", bg="#E2E8F0")} '
                        f'&nbsp;{esc(river.get("reason", ""))}<br><span class="dl-small">{esc(river.get("caveat", ""))}</span></div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="dl-warn"><b>River data unavailable.</b> {esc(river.get("reason", ""))} '
                        "Set the river condition yourself in Step 3 if you have local information.</div>",
                        unsafe_allow_html=True)


# ----------------------------------------------------------------- step 3: inputs
def render_inputs(live):
    st.markdown(theme.step_label(3, "Assessment inputs (pre-filled from live data, editable)"), unsafe_allow_html=True)
    have_live = bool(live["weather"]) and live["weather"]["previous_24h_precipitation_mm"] is not None
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.number_input("Rainfall, past 24 h (mm)", min_value=0.0, max_value=2000.0, step=1.0, format="%.1f", key="in_rain",
                        help="Live value is the Open-Meteo model total for the past 24 hours. Replace it with a local gauge reading if you have one.")
        c2.selectbox("River condition", RIVER_CONDITIONS, key="in_river",
                     help="Derived from modelled discharge when available. Override with local or official information.")
        c3.selectbox("Weather condition", WEATHER_CONDITIONS, key="in_weather",
                     help="Derived from the current weather code and precipitation rate.")
        if live["weather"]:
            # callback runs before the rerun, so widget state may be changed safely
            st.button("Reset to live values", on_click=apply_live_defaults, args=(live,))
    if have_live:
        return True
    st.markdown('<div class="dl-warn">No reliable live rainfall total is available, so the assessment will only run on '
                "values you enter yourself.</div>", unsafe_allow_html=True)
    return st.checkbox("I have entered rainfall, river and weather values myself and want an assessment", key="manual_ok")


# ----------------------------------------------------------------- step 4: results
def run_assessment(loc, live):
    live_ok = bool(live["weather"]) and live["weather"]["previous_24h_precipitation_mm"] is not None
    live_inputs = derive_inputs(live)
    final = {"rainfall": st.session_state.in_rain, "river_condition": st.session_state.in_river,
             "weather_condition": st.session_state.in_weather}
    sources, summary = label_sources(final, live_inputs, live_ok)
    return DisasterLensWorkflow().run(
        location=loc["label"], rainfall=final["rainfall"], river_condition=final["river_condition"],
        weather_condition=final["weather_condition"], data_source=summary, sources=sources,
        context=build_context(live, loc))


def render_result(result):
    st.markdown(theme.step_label(4, "Risk assessment"), unsafe_allow_html=True)
    if not result["success"]:
        st.error(f"The {result['failed_agent']} could not complete: " + "; ".join(result["errors"]))
        return
    a, resp, report = result["assessment"], result["emergency_response"], result["report_result"]["report"]
    level, score = a["risk_level"], a["risk_score"]

    g, info = st.columns([2, 3])
    g.plotly_chart(charts.risk_gauge(score, level), use_container_width=True, key="chart_gauge")
    conf_color = theme.CONF_COLORS.get(a["data_confidence"], "#475569")
    info.markdown(
        f'<div class="dl-card">{pill(level + " risk", level)} &nbsp;'
        f'{pill("Data confidence: " + a["data_confidence"], color=conf_color, bg="#F1F5F9")}'
        f'<p style="margin:.8rem 0 .3rem 0;">Illustrative score <b>{score}/100</b> for <b>{esc(a["location"])}</b>, '
        f'based on {a["inputs"]["rainfall_mm"]:.1f} mm of rain in the past 24 h, river condition '
        f'<b>{esc(a["inputs"]["river_condition"])}</b> and <b>{esc(a["inputs"]["weather_condition"])}</b> weather.</p>'
        f'<div class="dl-callout"><b>Priority:</b> {esc(" ".join(resp["priority_actions"]))}</div>'
        f'<span class="dl-small">Not an official warning. Sources: {esc(a["data_source"])}.</span></div>',
        unsafe_allow_html=True)

    t_why, t_do, t_agents, t_report = st.tabs(["Why this score", "What to do", "Agent trace", "Download report"])
    with t_why:
        st.plotly_chart(charts.score_breakdown(a), use_container_width=True, key="chart_breakdown")
        st.markdown("**Contributing factors**")
        for factor in a["contributing_factors"]:
            st.markdown(f"- {factor}")
        if a["data_quality_notes"]:
            st.markdown("**Data-quality notes**")
            for note in a["data_quality_notes"]:
                st.markdown(f'<div class="dl-warn">{esc(note)}</div>', unsafe_allow_html=True)
        st.markdown("**Input sources**")
        st.dataframe(pd.DataFrame([{"Input": k.title(), "Source": v} for k, v in a["sources"].items()]),
                     hide_index=True, use_container_width=True)
    with t_do:
        for rec in resp["recommendations"]:
            st.markdown(f"- {rec}")
        st.info(resp["emergency_contacts_note"])
    with t_agents:
        st.dataframe(pd.DataFrame(result["agent_trace"]).rename(columns={
            "agent": "Agent", "status": "Status", "duration_ms": "Time (ms)", "summary": "Result"}),
            hide_index=True, use_container_width=True)
        st.caption("Agents run sequentially: data validation → risk scoring → preparedness guidance → report. "
                   "They are rule-based Python agents, not LLM agents.")
    with t_report:
        c1, c2 = st.columns(2)
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        slug = "".join(ch if ch.isalnum() else "_" for ch in a["location"].split(",")[0])
        try:
            c1.download_button("⬇ Download PDF report", data=generate_assessment_pdf(report),
                               file_name=f"DisasterLens_{slug}_{stamp}.pdf", mime="application/pdf",
                               use_container_width=True)
        except Exception as error:
            c1.error(f"PDF could not be generated: {error}")
        c2.download_button("⬇ Download JSON report", data=json.dumps(report, indent=2, ensure_ascii=False),
                           file_name=f"DisasterLens_{slug}_{stamp}.json", mime="application/json",
                           use_container_width=True)


def render_assess_tab():
    loc = pick_location()
    if not loc:
        st.info("Search for a place to begin.")
        return
    live = ensure_live(loc)
    render_live_panel(loc, live)
    allowed = render_inputs(live)
    if allowed:
        render_result(run_assessment(loc, live))


# ----------------------------------------------------------------- overview tab
def render_overview_tab():
    st.markdown("### Pakistan overview")
    st.write("Scan major cities with live data and rank them by the illustrative risk score. "
             "Each city uses the same rules as the single-location assessment, with river condition derived from modelled discharge.")
    cities = city_dicts()
    if st.button(f"Scan {len(cities)} cities now", type="primary"):
        with st.spinner("Fetching live data for all cities (takes a few seconds)..."):
            rows = scan_cities(cities)
        st.session_state.overview = {"rows": rows, "at": datetime.now().astimezone()}
    ov = st.session_state.overview
    if not ov:
        st.info("Press the button to fetch live data. Results are not stored between sessions.")
        return
    rows = ov["rows"]
    ok = [r for r in rows if r["score"] is not None]
    st.caption(f"Scanned at {ov['at'].strftime('%Y-%m-%d %H:%M')} · {len(ok)} of {len(rows)} cities assessed")
    if ok:
        elevated = [r for r in ok if r["level"] in ("High", "Very High")]
        m = st.columns(3)
        m[0].metric("Highest score", f"{ok[0]['score']}/100", ok[0]["city"], delta_color="off")
        m[1].metric("High / Very High", len(elevated))
        m[2].metric("Wettest past 24 h", f"{max((r['rain_24h_mm'] or 0) for r in ok):.1f} mm")
        st.plotly_chart(charts.overview_map(rows), use_container_width=True, key="chart_ov_map")
        st.plotly_chart(charts.overview_bars(rows), use_container_width=True, key="chart_ov_bars")
        table = pd.DataFrame([{"City": r["city"], "Province": r["province"], "Score": r["score"], "Level": r["level"],
                               "Rain 24 h (mm)": r["rain_24h_mm"], "Rain next 24 h (mm)": r["rain_next_24h_mm"],
                               "River": r["river"], "Weather": r["weather"], "Confidence": r["confidence"]} for r in ok])
        st.dataframe(table, hide_index=True, use_container_width=True)
    failed = [r for r in rows if r["score"] is None]
    if failed:
        with st.expander(f"{len(failed)} city(ies) could not be assessed"):
            for r in failed:
                st.write(f"**{r['city']}**: {r['error']}")


# ----------------------------------------------------------------- method tab
def render_method_tab():
    st.markdown("### How it works")
    st.markdown("1. **Data Collection Agent** validates and normalises inputs and records their sources.\n"
                "2. **Risk Assessment Agent** applies the transparent 100-point scoring rules.\n"
                "3. **Emergency Response Agent** selects preparedness guidance for the risk level and indicators.\n"
                "4. **Report Generation Agent** assembles inputs, sources, timestamps, limitations and advice into a PDF/JSON report.")
    st.markdown("#### Scoring rules (illustrative, unvalidated)")
    bands, prev = [], 0
    for upper, pts, _ in RAINFALL_BANDS:
        bands.append({"Indicator": f"Rainfall ({MAX_POINTS['rainfall']} max)", "Condition": f"{prev}–{upper} mm" if prev else f"≤ {upper} mm", "Points": pts})
        prev = upper
    bands.append({"Indicator": f"Rainfall ({MAX_POINTS['rainfall']} max)", "Condition": f"> {prev} mm", "Points": 40})
    bands += [{"Indicator": f"River ({MAX_POINTS['river']} max)", "Condition": k, "Points": v} for k, v in RIVER_POINTS.items()]
    bands += [{"Indicator": f"Weather ({MAX_POINTS['weather']} max)", "Condition": k, "Points": v} for k, v in WEATHER_POINTS.items()]
    st.dataframe(pd.DataFrame(bands), hide_index=True, use_container_width=True)
    st.markdown("Risk levels: **0–24 Low · 25–49 Moderate · 50–74 High · 75–100 Very High**. "
                "Forecast rainfall is shown as an outlook and does **not** change the score.")
    st.markdown("#### Live data sources")
    st.markdown("- **Open-Meteo Forecast API**: current weather and hourly precipitation (model-based, not gauge readings).\n"
                "- **Open-Meteo Flood API**: modelled river discharge (GloFAS-based) for the nearest ~5 km grid cell. "
                "The Stable / Rising / Critical label is derived with simple heuristic thresholds (peak discharge vs. the 30-day median) "
                "that have **not** been validated. Override it whenever you have better local information.\n"
                "- **Open-Meteo Geocoding API**: place search.")
    st.markdown("#### Limitations")
    st.warning(DISCLAIMER)


# ----------------------------------------------------------------- main
init_state()
render_header()
tab_assess, tab_overview, tab_method = st.tabs(["Assess a location", "Pakistan overview", "How it works"])
with tab_assess:
    render_assess_tab()
with tab_overview:
    render_overview_tab()
with tab_method:
    render_method_tab()
st.markdown(f'<div class="dl-disclaimer">{esc(DISCLAIMER)}</div>', unsafe_allow_html=True)
