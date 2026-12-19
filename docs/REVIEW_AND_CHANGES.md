# Review of the prototype and what changed in v2

## Bugs found in the original code and how they were fixed
| # | Bug (original) | Fix in v2 |
|---|---|---|
| 1 | `data_agent` rejected weather "Unknown" while `risk_engine` accepted it (contradiction). | One shared validation/normalisation (`risk_engine.normalize_label`); "Unknown" accepted with a warning. Inputs are case-insensitive. |
| 2 | River-specific advice in `response_agent` was **dead code**: it searched for "river level" but the factor text says "River or water level". When it did apply it always said "rising". | Uses the real river condition: separate advice for Rising and Critical, none for Stable. Regression tests added. |
| 3 | Reports omitted inputs, per-input sources, timestamps, data confidence and limitations, although the roadmap requires them. | Report now has inputs, sources, coordinates, retrieval/validation/generation times, quality notes, river detail, limitations. PDF rewritten to show them. |
| 4 | Data-source whitelist ("Manual", "Open-Meteo Forecast API") would reject any new or mixed source; a live rainfall + manual river case was labelled as pure "Open-Meteo". | Per-input provenance (live / user entered / not available) and a summary label (live, mixed, manual). |
| 5 | Weather condition came only from the *current* WMO code, ignored the precipitation rate, and mapped snow codes to "Clear". | `classify_weather_condition`: code + precipitation rate (WMO >7.5 mm/h = heavy); snow counts as precipitation. |
| 6 | Search silently took the first Pakistani result. | Candidate list ranked Pakistan-first, user picks the match. |
| 7 | Incomplete rainfall coverage hard-stopped the app (`st.stop()`). | Warns, lowers confidence and lets the user continue or override. |
| 8 | No caching: every Streamlit rerun could call the API again; no refresh control. | 10-minute TTL cache + Refresh button. |
| 9 | Unused dependencies (`openai`, `pydantic`, `python-dotenv`, `folium`) and a 2,200-line single-file UI. | Removed; UI split into `app.py`, `ui/`, `services/`. |
| 10 | Tests were scripts (one needed internet). | 30 offline unit tests incl. boundaries, missing data, API failure, PDF. |

## New: live data
- **Rainfall:** Open-Meteo hourly precipitation, windows past 24 h / next 24 h / next 48 h. Missing hours are never counted as zero.
- **River condition (new):** Open-Meteo Flood API daily modelled discharge. Heuristic (constants in `services/flood_service.py`):
  Critical if the 5-day peak ≥ 3× the 30-day median; Rising if ≥ 1.5× (or +25% vs today and ≥ 1.2×); otherwise Stable; Unknown if there is no meaningful river in the grid cell.
- Forecast rainfall is displayed as an **outlook only** and does not change the score.

## Assumptions you should verify (not in your source documents)
1. The river thresholds above are my own heuristics, **not validated**. Please review with your environmental-engineering teammate.
2. The scoring weights and rainfall bands are unchanged from the prototype (still illustrative).
3. Emergency numbers mentioned (Rescue 1122, NDMA helpline 1700) are from general knowledge; the app says to verify locally. Please confirm them.
4. Modelled discharge applies to the nearest ~5 km grid cell and may not be the river you care about.
5. City coordinates in `services/cities.py` are approximate centres.

## Not tested here
The development sandbox had no internet and no Streamlit/Plotly installed. Services, agents, PDF and scan logic are covered by unit tests with mocked HTTP. The UI was only smoke-run against stubs (no exceptions), so please run it once on your machine and check the live API calls, charts and layout.

## Suggested next steps
Validate the model with historical events; add official river-gauge data (e.g. FFD/WAPDA) if accessible; Urdu translation; basic usage analytics for the KPIs in the PRD.
