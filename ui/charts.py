"""Plotly figures. Each function returns a figure; the app decides where to render it."""
import pandas as pd
import plotly.graph_objects as go

from ui.theme import LEVEL_COLORS

FONT = dict(family="Arial, Helvetica, sans-serif", color="#1E293B")


def _base(fig, height=300, title=None):
    fig.update_layout(font=FONT, height=height, margin=dict(l=10, r=10, t=44 if title else 12, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      title=dict(text=title, x=0.01, font=dict(size=15)) if title else None,
                      legend=dict(orientation="h", y=1.12, x=0))
    return fig


def risk_gauge(score, level):
    color = LEVEL_COLORS.get(level, "#475569")
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number=dict(suffix="/100", font=dict(size=40, color=color)),
        title=dict(text=f"<b>{level}</b>", font=dict(size=22, color=color)),
        gauge=dict(axis=dict(range=[0, 100], tickvals=[0, 25, 50, 75, 100]), bar=dict(color=color, thickness=0.28),
                   steps=[dict(range=[0, 25], color="#DCFCE7"), dict(range=[25, 50], color="#FEF9C3"),
                          dict(range=[50, 75], color="#FFEDD5"), dict(range=[75, 100], color="#FEE2E2")])))
    return _base(fig, height=250)


def score_breakdown(assessment):
    mx = assessment.get("max_points", {"rainfall": 40, "river": 40, "weather": 20})
    names = ["Rainfall", "River condition", "Weather"]
    vals = [assessment["rainfall_score"], assessment["river_score"], assessment["weather_score"]]
    caps = [mx["rainfall"], mx["river"], mx["weather"]]
    fig = go.Figure()
    fig.add_bar(y=names, x=caps, orientation="h", name="Maximum", marker_color="#E2E8F0", hoverinfo="skip")
    fig.add_bar(y=names, x=vals, orientation="h", name="Points", marker_color="#2563EB",
                text=[f"{v}/{c}" for v, c in zip(vals, caps)], textposition="inside")
    fig.update_layout(barmode="overlay", yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 40], title="Points"))
    return _base(fig, height=210, title="Score contribution by indicator")


def hourly_rainfall(weather):
    h = weather["hourly"]
    df = pd.DataFrame({"time": pd.to_datetime(h["time"]), "mm": h["precipitation"], "prob": h.get("precipitation_probability")})
    now = pd.to_datetime(weather["now"])
    df = df[(df["time"] > now - pd.Timedelta(hours=24)) & (df["time"] <= now + pd.Timedelta(hours=48))]
    past, fut = df[df["time"] <= now], df[df["time"] > now]
    fig = go.Figure()
    fig.add_bar(x=past["time"], y=past["mm"], name="Past 24 h (model)", marker_color="#64748B")
    fig.add_bar(x=fut["time"], y=fut["mm"], name="Forecast", marker_color="#2563EB")
    if df["prob"].notna().any():
        fig.add_scatter(x=fut["time"], y=fut["prob"], name="Chance of rain (%)", yaxis="y2",
                        mode="lines", line=dict(color="#0F766E", width=2, dash="dot"))
    fig.add_shape(type="line", x0=now, x1=now, y0=0, y1=1, yref="paper", line=dict(color="#DC2626", width=1.5, dash="dash"))
    fig.add_annotation(x=now, y=1, yref="paper", text="Now", showarrow=False, yanchor="bottom", font=dict(color="#DC2626"))
    fig.update_layout(yaxis=dict(title="mm / hour"),
                      yaxis2=dict(title="%", overlaying="y", side="right", range=[0, 100], showgrid=False),
                      bargap=0.15)
    return _base(fig, height=300, title="Hourly precipitation: past 24 h and next 48 h")


def river_discharge(river):
    s = river["series"]
    df = pd.DataFrame({"date": pd.to_datetime(s["time"]), "q": s["river_discharge"]})
    today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    past, fut = df[df["date"] <= today], df[df["date"] >= today]
    fig = go.Figure()
    fig.add_scatter(x=past["date"], y=past["q"], name="Past (modelled)", mode="lines", line=dict(color="#64748B", width=2))
    fig.add_scatter(x=fut["date"], y=fut["q"], name="Forecast (modelled)", mode="lines+markers",
                    line=dict(color="#2563EB", width=2, dash="dash"))
    base = river.get("baseline_median_m3s")
    if base:
        fig.add_hline(y=base, line=dict(color="#0F766E", width=1, dash="dot"),
                      annotation_text="30-day median", annotation_position="top left")
    fig.update_layout(yaxis=dict(title="m³/s"))
    return _base(fig, height=300, title="Modelled river discharge")


def overview_map(rows):
    ok = [r for r in rows if r["score"] is not None]
    fig = go.Figure(go.Scattergeo(
        lat=[r["latitude"] for r in ok], lon=[r["longitude"] for r in ok], mode="markers+text",
        text=[r["city"] for r in ok], textposition="top center",
        marker=dict(size=[14 + r["score"] / 4 for r in ok], color=[LEVEL_COLORS.get(r["level"], "#475569") for r in ok],
                    line=dict(width=1, color="white")),
        hovertext=[f"{r['city']}: {r['score']}/100 ({r['level']})<br>Rain 24 h: {r['rain_24h_mm']} mm" for r in ok],
        hoverinfo="text"))
    fig.update_geos(lonaxis_range=[60, 78], lataxis_range=[23, 38], showcountries=True, countrycolor="#94A3B8",
                    showland=True, landcolor="#F1F5F9", showocean=True, oceancolor="#E0F2FE", resolution=50)
    return _base(fig, height=520)


def overview_bars(rows):
    ok = [r for r in rows if r["score"] is not None]
    fig = go.Figure(go.Bar(x=[r["score"] for r in ok], y=[r["city"] for r in ok], orientation="h",
                           marker_color=[LEVEL_COLORS.get(r["level"], "#475569") for r in ok],
                           text=[r["level"] for r in ok], textposition="auto"))
    fig.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 100], title="Risk score"))
    return _base(fig, height=max(260, 28 * len(ok) + 60))
