"""DisasterLens AI v2.1: live flood-risk assessment and preparedness dashboard (Streamlit)."""
import importlib
import json
import sys
from datetime import datetime

import streamlit as st

# Streamlit Cloud can keep an older copy of local modules in memory after a git update.
# Reload the stateless UI modules so the files on disk are always the ones used.
for _name in ("ui.theme", "ui.charts"):
    if _name in sys.modules:
        importlib.reload(sys.modules[_name])

from agents.workflow import DisasterLensWorkflow
from services.cities import city_dicts
from services.live import build_context, derive_inputs, fetch_live, label_sources
from services.overview import scan_cities
from services.risk_engine import (MAX_POINTS, RAINFALL_BANDS, RIVER_CONDITIONS, RIVER_POINTS,
                                  WEATHER_CONDITIONS, WEATHER_POINTS)
from services.weather_service import search_locations
from ui import charts, theme
from ui.theme import esc, html_table, notice, pill
from utils.pdf_generator import generate_assessment_pdf

st.set_page_config(page_title="DisasterLens AI | Intelligence Centre", page_icon="🌊", layout="wide",
                   initial_sidebar_state="expanded")

# Clear message instead of a cryptic crash if a file in the repo is out of date.
_missing = [n for n, ok in (("ui/charts.py: set_mode", hasattr(charts, "set_mode")),
                            ("ui/theme.py: css", hasattr(theme, "css"))) if not ok]
if _missing:
    st.error("Some files in your GitHub repo are older than app.py. Replace these with the latest versions, "
             "commit, then reboot the app: " + ", ".join(_missing) +
             f". (ui/charts.py is loaded from: {getattr(charts, '__file__', 'unknown')})")
    st.stop()
def resolve_dark(mode):
    """Auto follows the Streamlit/browser theme when the running Streamlit exposes it."""
    if mode == "Dark":
        return True
    if mode == "Light":
        return False
    try:
        return st.context.theme.type == "dark"
    except Exception:  # older Streamlit: no st.context.theme
        return False


DARK = resolve_dark(st.session_state.get("theme_mode", "Auto"))
charts.set_mode(DARK)
st.markdown(theme.css(DARK), unsafe_allow_html=True)

PAGES = ["Overview", "Risk Assessment", "Data Monitoring", "AI Agents", "Reports"]
DISCLAIMER = ("DisasterLens AI is an experimental decision-support prototype, not an official flood forecast or "
              "warning service. Its score is illustrative and has not been scientifically validated. Always follow "
              "instructions from official authorities (e.g. PMD, NDMA, provincial disaster-management authorities).")
PERSISTENT = ("in_rain", "in_river", "in_weather", "manual_ok", "theme_mode")


def md(html_text):
    st.markdown(html_text, unsafe_allow_html=True)


def plot(fig, key):
    st.plotly_chart(fig, use_container_width=True, key=key, theme=None, config={"displayModeBar": False})


# ------------------------------------------------------------------ state
def init_state():
    defaults = {"loc": None, "live": None, "search_results": [], "scan": None, "result": None,
                "in_rain": 0.0, "in_river": "Unknown", "in_weather": "Unknown", "manual_ok": False, "theme_mode": "Auto"}
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    # Keep input values alive on pages where their widgets are not drawn.
    for key in PERSISTENT:
        st.session_state[key] = st.session_state[key]


def location_key(loc):
    return f"{float(loc['latitude']):.3f},{float(loc['longitude']):.3f}"


def apply_live_defaults(live):
    d = derive_inputs(live)
    st.session_state.in_rain = round(float(d["rainfall"]), 1) if d["rainfall"] is not None else 0.0
    st.session_state.in_river = d["river_condition"]
    st.session_state.in_weather = d["weather_condition"]


def ensure_live(loc, force=False):
    key = location_key(loc)
    live = st.session_state.live
    if force or live is None or live["key"] != key:
        with st.spinner(f"Fetching live weather and river data for {loc['name']} (max ~20 s)..."):
            result = fetch_live(loc["latitude"], loc["longitude"], force_refresh=force)
        st.session_state.live = {"key": key, "fetched_at": datetime.now().astimezone(), **result}
        apply_live_defaults(st.session_state.live)
        st.session_state.manual_ok = False
    return st.session_state.live


def live_ok(live):
    w = live["weather"]
    return bool(w) and w["previous_24h_precipitation_mm"] is not None


# ------------------------------------------------------------------ sidebar
def sidebar():
    with st.sidebar:
        md('<div class="dl-brand">🌊 DisasterLens AI</div><div class="dl-muted">Flood-risk intelligence for Pakistan</div>')
        st.write("")
        page = st.radio("Navigation", PAGES, label_visibility="collapsed")
        st.divider()
        st.markdown("**Location**")
        mode = st.radio("Location mode", ["Major city", "Search any place"], horizontal=True, label_visibility="collapsed")
        loc = None
        if mode == "Major city":
            cities = city_dicts()
            labels = [c["label"] for c in cities]
            current = (st.session_state.loc or {}).get("label")
            index = labels.index(current) if current in labels else 1
            loc = cities[labels.index(st.selectbox("City", labels, index=index, label_visibility="collapsed"))]
        else:
            query = st.text_input("Place name", placeholder="e.g. Skardu, Larkana", label_visibility="collapsed")
            if st.button("Search", use_container_width=True) and query.strip():
                try:
                    with st.spinner("Searching..."):
                        st.session_state.search_results = search_locations(query)
                except (ValueError, ConnectionError) as error:
                    st.session_state.search_results = []
                    md(notice("error", str(error)))
            results = st.session_state.search_results
            if results:
                labels = [r["label"] for r in results]
                loc = results[labels.index(st.selectbox("Matching places", labels))]
            else:
                st.caption("Search, then pick the right match.")
        if loc:
            st.session_state.loc = loc
        st.divider()
        st.markdown("**System status**")
        live = st.session_state.live
        if live is None:
            md(notice("info", "Waiting for a location."))
        elif live["weather"] and live["weather"].get("stale"):
            md(notice("warn", f"Live service unreachable. Showing data from {live['weather']['stale_age_minutes']} min ago."))
        elif live["weather"]:
            md(notice("ok", f"Live data connected · fetched {live['fetched_at'].strftime('%H:%M')}"))
        else:
            md(notice("error", "Live data unavailable. Manual entry still works."))
    return page


# ------------------------------------------------------------------ shared blocks
def appearance_bar():
    """Theme selector shown at the top of every page."""
    _, right = st.columns([5, 3])
    right.radio("Appearance", ["Auto", "Light", "Dark"], horizontal=True, key="theme_mode",
                help="Auto follows your browser / Streamlit theme. Light and Dark override it.")


def live_banner(loc, live):
    """Errors / stale data / manual-mode explanation shown on pages that use live data."""
    w = live["weather"]
    if not w:
        for error in live["errors"]:
            md(notice("error", error, "Live weather unavailable."))
        md(notice("info", "You can still run an assessment by entering the values yourself on the Risk Assessment page."))
    elif w.get("stale"):
        md(notice("warn", f"The live service could not be reached ({w['stale_reason']}). "
                          f"Showing the last good data from {w['stale_age_minutes']} minute(s) ago.", "Stale data."))


def refresh_button(loc, key):
    if st.button("↻ Refresh live data", key=key):
        ensure_live(loc, force=True)
        st.rerun()


def live_metrics(weather):
    cur = weather["current"]
    past, nxt, prob = (weather["previous_24h_precipitation_mm"], weather["next_24h_precipitation_mm"],
                       weather["peak_probability_next_24h"])
    top, bottom = st.columns(3), st.columns(3)
    top[0].metric("Temperature", f"{cur.get('temperature_2m', 'n/a')} °C")
    top[1].metric("Humidity", f"{cur.get('relative_humidity_2m', 'n/a')} %")
    top[2].metric("Wind", f"{cur.get('wind_speed_10m', 'n/a')} km/h")
    bottom[0].metric("Rain, past 24 h", "n/a" if past is None else f"{past:.1f} mm")
    bottom[1].metric("Rain, next 24 h", "n/a" if nxt is None else f"{nxt:.1f} mm")
    bottom[2].metric("Peak chance of rain", "n/a" if prob is None else f"{prob:.0f} %")


def run_assessment(loc, live):
    final = {"rainfall": st.session_state.in_rain, "river_condition": st.session_state.in_river,
             "weather_condition": st.session_state.in_weather}
    sources, summary = label_sources(final, derive_inputs(live), live_ok(live))
    return DisasterLensWorkflow().run(
        location=loc["label"], rainfall=final["rainfall"], river_condition=final["river_condition"],
        weather_condition=final["weather_condition"], data_source=summary, sources=sources,
        context=build_context(live, loc))


def assessment_allowed(live):
    return live_ok(live) or st.session_state.manual_ok


def download_buttons(report, prefix):
    a, b = st.columns(2)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    slug = "".join(ch if ch.isalnum() else "_" for ch in str(report.get("location", "report")).split(",")[0])
    try:
        a.download_button("⬇ Download PDF report", data=generate_assessment_pdf(report),
                          file_name=f"DisasterLens_{slug}_{stamp}.pdf", mime="application/pdf",
                          use_container_width=True, key=f"{prefix}_pdf")
    except Exception as error:
        a.markdown(notice("error", f"PDF could not be generated: {error}"), unsafe_allow_html=True)
    b.download_button("⬇ Download JSON report", data=json.dumps(report, indent=2, ensure_ascii=False),
                      file_name=f"DisasterLens_{slug}_{stamp}.json", mime="application/json",
                      use_container_width=True, key=f"{prefix}_json")


def result_summary(result, prefix):
    """Gauge + plain-language summary + explanation tabs."""
    a, resp, report = result["assessment"], result["emergency_response"], result["report_result"]["report"]
    level, score = a["risk_level"], a["risk_score"]
    g, info = st.columns([2, 3])
    with g:
        plot(charts.risk_gauge(score, level), f"{prefix}_gauge")
    with info:
        conf = theme.CONF_COLORS.get(a["data_confidence"], "#475569")
        md(f'<div class="dl-panel">{pill(level + " risk", level)} &nbsp; '
           f'{pill("Data confidence: " + a["data_confidence"], color=conf, bg="#F1F5F9")}'
           f'<p style="margin:.8rem 0 .4rem 0;">Illustrative score <b>{score}/100</b> for <b>{esc(a["location"])}</b>, based on '
           f'<b>{a["inputs"]["rainfall_mm"]:.1f} mm</b> of rain in the past 24 h, river condition '
           f'<b>{esc(a["inputs"]["river_condition"])}</b> and <b>{esc(a["inputs"]["weather_condition"])}</b> weather.</p>'
           f'{notice("info", " ".join(resp["priority_actions"]), "Priority:")}'
           f'<span class="dl-muted">Not an official warning. Data: {esc(a["data_source"])}.</span></div>')
    return a, resp, report


# ------------------------------------------------------------------ pages
def page_overview(loc, live):
    md(theme.hero("Flood Risk Overview", "Live conditions, an illustrative risk score and national comparison in one place."))
    if loc and live:
        live_banner(loc, live)
        st.markdown(f"#### {loc['label']}")
        res = st.session_state.result
        if res and res["success"]:
            a = res["assessment"]
            m = st.columns(4)
            m[0].metric("Risk score", f"{a['risk_score']}/100")
            m[1].metric("Risk level", a["risk_level"])
            m[2].metric("Rain, past 24 h", f"{a['inputs']['rainfall_mm']:.1f} mm")
            nxt = (a.get("context") or {}).get("forecast_next_24h_mm")
            m[3].metric("Rain, next 24 h", "n/a" if nxt is None else f"{nxt:.1f} mm")
            md(notice("info", "Open Risk Assessment for the full explanation, advice and downloads."))
        else:
            md(notice("info", "Open Risk Assessment to run an assessment for this location."))
    st.markdown("#### Pakistan scan")
    st.caption("Fetches live data for 14 major cities and ranks them with the same scoring rules. River condition is derived "
               "from modelled discharge.")
    cities = city_dicts()
    if st.button(f"Scan {len(cities)} cities now"):
        with st.spinner("Fetching live data for all cities (about 10-30 seconds)..."):
            rows = scan_cities(cities)
        st.session_state.scan = {"rows": rows, "at": datetime.now().astimezone()}
    scan = st.session_state.scan
    if not scan:
        md(notice("info", "Press the button to fetch live data for all cities. Nothing is stored between sessions."))
        return
    rows = scan["rows"]
    ok = [r for r in rows if r["score"] is not None]
    st.caption(f"Scanned at {scan['at'].strftime('%Y-%m-%d %H:%M')} · {len(ok)} of {len(rows)} cities assessed")
    if ok:
        m = st.columns(3)
        m[0].metric("Highest score", f"{ok[0]['score']}/100", ok[0]["city"], delta_color="off")
        m[1].metric("High / Very High cities", sum(1 for r in ok if r["level"] in ("High", "Very High")))
        m[2].metric("Wettest past 24 h", f"{max((r['rain_24h_mm'] or 0) for r in ok):.1f} mm")
        left, right = st.columns([3, 2])
        with left:
            plot(charts.overview_map(rows), "scan_map")
        with right:
            plot(charts.overview_bars(rows), "scan_bars")
        md(html_table([{"City": r["city"], "Province": r["province"], "Score": r["score"], "Level": r["level"],
                        "Rain 24 h (mm)": r["rain_24h_mm"], "Next 24 h (mm)": r["rain_next_24h_mm"],
                        "River": r["river"], "Weather": r["weather"], "Confidence": r["confidence"]} for r in ok]))
    failed = [r for r in rows if r["score"] is None]
    if failed:
        with st.expander(f"{len(failed)} city(ies) could not be assessed"):
            for r in failed:
                st.write(f"**{r['city']}**: {r['error']}")


def page_assessment(loc, live):
    md(theme.hero("Risk Assessment", "Live values are pre-filled. Adjust them if you have better local information.",
                  "FLOOD RISK ENGINE"))
    live_banner(loc, live)
    md(theme.step_label(1, f"Live conditions for {loc['label']}"))
    if live["weather"]:
        live_metrics(live["weather"])
        st.caption(f"Now: {live['weather']['weather_description']} · {live['weather']['rainfall_quality']}")
    refresh_button(loc, "refresh_assess")

    md(theme.step_label(2, "Assessment inputs (editable)"))
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.number_input("Rainfall, past 24 h (mm)", min_value=0.0, max_value=2000.0, step=1.0, format="%.1f", key="in_rain",
                        help="Live value = Open-Meteo model total. Replace it with a local gauge reading if you have one.")
        c2.selectbox("River condition", RIVER_CONDITIONS, key="in_river",
                     help="Derived from modelled discharge when available. Override with local or official information.")
        c3.selectbox("Weather condition", WEATHER_CONDITIONS, key="in_weather",
                     help="Derived from the current weather code and precipitation rate.")
        if live["weather"]:
            st.button("Reset to live values", on_click=apply_live_defaults, args=(live,))
    river = live["river"] or {}
    if river.get("available"):
        md(notice("info", f"{river.get('reason', '')} {river.get('caveat', '')}", f"River outlook (modelled): {river['condition']}."))
    elif live["weather"]:
        md(notice("warn", f"{river.get('reason', 'No river data.')} Set the river condition yourself if you have local information.",
                  "River data unavailable."))

    if not assessment_allowed(live):
        md(notice("warn", "No reliable live rainfall total is available, so the assessment runs only on values you enter yourself."))
        st.checkbox("I entered rainfall, river and weather values myself and want an assessment", key="manual_ok")
    if not assessment_allowed(live):
        return
    result = st.session_state.result
    md(theme.step_label(3, "Result"))
    if not result["success"]:
        md(notice("error", "; ".join(result["errors"]), f"The {result['failed_agent']} could not complete:"))
        return
    a, resp, report = result_summary(result, "assess")
    t_why, t_do = st.tabs(["Why this score", "What to do"])
    with t_why:
        plot(charts.score_breakdown(a), "assess_breakdown")
        st.markdown("**Contributing factors**")
        for factor in a["contributing_factors"]:
            st.markdown(f"- {factor}")
        for note in a["data_quality_notes"]:
            md(notice("warn", note))
        st.markdown("**Input sources**")
        md(html_table([{"Input": k.title(), "Source": v} for k, v in a["sources"].items()]))
    with t_do:
        for rec in resp["recommendations"]:
            st.markdown(f"- {rec}")
        md(notice("info", resp["emergency_contacts_note"]))
    st.write("")
    download_buttons(report, "assess")


def page_monitoring(loc, live):
    md(theme.hero("Environmental Monitoring", "Live weather, rainfall trend and modelled river discharge.", "LIVE DATA MODULE"))
    live_banner(loc, live)
    st.markdown(f"#### {loc['label']}")
    refresh_button(loc, "refresh_monitor")
    w, river = live["weather"], live["river"] or {}
    if not w:
        return
    st.caption(f"Model observation time {str(w['now']).replace('T', ' ')} ({w['timezone']}) · fetched "
               f"{live['fetched_at'].strftime('%H:%M')} · cached up to 10 minutes · source: {w['data_source']}")
    live_metrics(w)
    st.write("")
    if river.get("available") and river.get("series"):
        left, right = st.columns([3, 2])
        with right:
            plot(charts.river_discharge(river), "mon_river")
    else:
        left = st.container()
    with left:
        plot(charts.hourly_rainfall(w), "mon_hourly")
    md(f'<div class="dl-panel"><h4>Rainfall summary</h4>'
       f'Past 24 h: <b>{_fmt(w["previous_24h_precipitation_mm"])} mm</b> · Next 24 h: <b>{_fmt(w["next_24h_precipitation_mm"])} mm</b> · '
       f'Next 48 h: <b>{_fmt(w["next_48h_precipitation_mm"])} mm</b> · Peak hour (next 24 h): <b>{_fmt(w["peak_hourly_next_24h_mm"])} mm/h</b><br>'
       f'<span class="dl-muted">{esc(w["rainfall_quality"])} Values are model-based, not rain-gauge observations.</span></div>')
    if river.get("available"):
        md(f'<div class="dl-panel"><h4>River outlook (modelled): {esc(river["condition"])}</h4>{esc(river.get("reason", ""))}<br>'
           f'Current {_fmt(river.get("current_m3s"))} m³/s · 30-day median {_fmt(river.get("baseline_median_m3s"))} m³/s · '
           f'5-day peak {_fmt(river.get("peak_m3s"))} m³/s ({esc(river.get("peak_date"))})<br>'
           f'<span class="dl-muted">{esc(river.get("caveat", ""))}</span></div>')
    else:
        md(notice("warn", river.get("reason", "No river data for this location."), "River data unavailable."))


def _fmt(value):
    return "n/a" if value is None else f"{value:.1f}"


def page_agents(loc, live):
    md(theme.hero("Multi-Agent Workflow", "Four rule-based Python agents run in sequence and hand off structured results.",
                  "AGENT PIPELINE"))
    result = st.session_state.result
    trace = {t["agent"]: t for t in (result or {}).get("agent_trace", [])}
    names = ["Data Collection Agent", "Risk Assessment Agent", "Emergency Response Agent", "Report Generation Agent"]
    cols = st.columns(4)
    for i, (col, name) in enumerate(zip(cols, names), 1):
        t = trace.get(name)
        col.markdown(theme.agent_node(i, name, t["status"] if t else "waiting",
                                      f"{t['duration_ms']} ms" if t else ""), unsafe_allow_html=True)
    st.write("")
    if result:
        md(html_table([{"Agent": t["agent"], "Status": t["status"], "Time (ms)": t["duration_ms"], "Result": t["summary"]}
                       for t in result["agent_trace"]]))
    else:
        md(notice("info", "Run an assessment on the Risk Assessment page to see each agent's result here."))
    st.markdown("#### What each agent does")
    md(html_table([
        {"Agent": "1. Data Collection", "Input": "Location, rainfall, river, weather, sources", "Output": "Validated, normalised data + warnings"},
        {"Agent": "2. Risk Assessment", "Input": "Validated data", "Output": "Score 0-100, level, factors, confidence"},
        {"Agent": "3. Emergency Response", "Input": "Assessment", "Output": "Priority action + preparedness guidance"},
        {"Agent": "4. Report Generation", "Input": "Assessment + guidance", "Output": "Structured report (PDF/JSON)"}]))
    st.caption("These are deterministic rule-based agents, not LLM agents. No AI API key is required.")


def page_reports(loc, live):
    md(theme.hero("Assessment Reports", "Download the latest assessment with inputs, sources, timestamps and limitations.",
                  "REPORT CENTRE"))
    result = st.session_state.result
    if not result or not result["success"]:
        md(notice("info", "No assessment available yet. Open Risk Assessment first."))
        return
    report = result["report_result"]["report"]
    download_buttons(report, "reports")
    r, q, ts = report["risk_assessment"], report["data_quality"], report["timestamps"]
    st.markdown("#### Report preview")
    md(html_table([
        {"Item": "Location", "Value": report["location"]},
        {"Item": "Risk score / level", "Value": f"{r['risk_score']}/100 · {r['risk_level']}"},
        {"Item": "Data confidence", "Value": q["confidence"]},
        {"Item": "Rainfall, river, weather", "Value": f"{report['inputs']['rainfall_mm']:.1f} mm · {report['inputs']['river_condition']} · {report['inputs']['weather_condition']}"},
        {"Item": "Data retrieved", "Value": str(ts.get("data_retrieved_at") or "n/a")[:19].replace("T", " ")},
        {"Item": "Report generated", "Value": str(ts["generated_at"])[:19].replace("T", " ")}]))
    st.markdown("#### Priority and guidance")
    for action in report["emergency_preparedness"]["priority_actions"]:
        st.markdown(f"**{action}**")
    for rec in report["emergency_preparedness"]["recommendations"]:
        st.markdown(f"- {rec}")
    st.markdown("#### Limitations")
    for item in report["limitations"]:
        st.markdown(f"- {item}")


def page_method():
    with st.expander("Scoring rules and data sources", expanded=False):
        rows, prev = [], 0
        for upper, pts, _ in RAINFALL_BANDS:
            rows.append({"Indicator": f"Rainfall (max {MAX_POINTS['rainfall']})", "Condition": f"{prev}-{upper} mm" if prev else f"up to {upper} mm", "Points": pts})
            prev = upper
        rows.append({"Indicator": f"Rainfall (max {MAX_POINTS['rainfall']})", "Condition": f"over {prev} mm", "Points": 40})
        rows += [{"Indicator": f"River (max {MAX_POINTS['river']})", "Condition": k, "Points": v} for k, v in RIVER_POINTS.items()]
        rows += [{"Indicator": f"Weather (max {MAX_POINTS['weather']})", "Condition": k, "Points": v} for k, v in WEATHER_POINTS.items()]
        md(html_table(rows))
        st.markdown("Levels: **0-24 Low · 25-49 Moderate · 50-74 High · 75-100 Very High**. Forecast rainfall is an outlook only and does not change the score.")
        st.markdown("Sources: **Open-Meteo Forecast** (model-based weather and rainfall), **Open-Meteo Flood** (modelled river discharge; "
                    "Stable/Rising/Critical uses unvalidated heuristic thresholds), **Open-Meteo Geocoding** (place search).")


# ------------------------------------------------------------------ main
init_state()
page = sidebar()
appearance_bar()
loc = st.session_state.loc
live = ensure_live(loc) if loc else None

st.session_state.result = run_assessment(loc, live) if (loc and live and assessment_allowed(live)) else None

if not loc:
    md(theme.hero("DisasterLens AI", "Choose a location in the sidebar to begin."))
elif page == "Overview":
    page_overview(loc, live)
elif page == "Risk Assessment":
    page_assessment(loc, live)
elif page == "Data Monitoring":
    page_monitoring(loc, live)
elif page == "AI Agents":
    page_agents(loc, live)
else:
    page_reports(loc, live)

page_method()
md(f'<div class="dl-footer">{esc(DISCLAIMER)}</div>')
