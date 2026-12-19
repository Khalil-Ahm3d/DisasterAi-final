# DisasterLens AI v2

Live flood-risk assessment and emergency-preparedness dashboard for Pakistan (Streamlit).
**Prototype decision-support tool, not an official forecast or warning service.** The score is illustrative and unvalidated.

## What's new in v2
- **Live data, no API keys:** Open-Meteo Forecast (weather, past-24 h and next-48 h rainfall), Open-Meteo Flood (modelled river discharge → river condition) and Open-Meteo Geocoding (search any place).
- **One-flow UX:** pick a city → live conditions load automatically → inputs are pre-filled and editable → the four-agent assessment updates instantly → download PDF/JSON.
- **Pakistan overview:** scan 14 cities in parallel, ranked on a map, chart and table.
- **Honest provenance:** every input is labelled *live*, *user entered* or *not available*; reports include sources, timestamps, data confidence and limitations.
- Bug fixes and tests: see `docs/REVIEW_AND_CHANGES.md`.

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Requires internet access to `*.open-meteo.com` for live data. Without it, the app still allows manual entry.

## Tests
```bash
python -m unittest discover -s tests -v        # no network needed (HTTP is mocked)
```

## Deploy (Streamlit Community Cloud)
Push this folder to a **new branch or repo**, point the app at `app.py`. `requirements.txt` pins `streamlit<1.50`.

## Layout
```
app.py                  Streamlit UI (3 tabs)
agents/                 data, risk, response, report agents + workflow (with per-agent trace)
services/               weather_service, flood_service, live, overview, risk_engine, cities, http_client
ui/                     theme (CSS/HTML helpers), charts (Plotly)
utils/pdf_generator.py  PDF report
tests/                  30 unit tests
docs/REVIEW_AND_CHANGES.md
```
