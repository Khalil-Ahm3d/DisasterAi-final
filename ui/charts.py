"""Plotly figures. Each function returns a figure; the app decides where to render it.

Layout rules learned from the first live run: fixed y-ranges (a flat all-zero series
used to produce a -1..1 axis), automargin on every axis, legends below the plot
and no overlap with the title.
"""
import pandas as pd
import plotly.graph_objects as go

from ui.theme import LEVEL_COLORS

_MODE = {"dark": False}


def set_mode(dark):
    _MODE["dark"] = bool(dark)


def _ink():
    return "#E5ECEA" if _MODE["dark"] else "#243746"


def _grid():
    return "rgba(255,255,255,0.12)" if _MODE["dark"] else "rgba(36,55,70,0.10)"


def _base(fig, height=320, title=None, legend=True):
    fig.update_layout(
        font=dict(family="Arial, Helvetica, sans-serif", color=_ink(), size=12), height=height,
        margin=dict(l=20, r=20, t=56 if title else 16, b=64 if legend else 24),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        title=dict(text=title, x=0.01, xanchor="left", y=0.97, yanchor="top", font=dict(size=15)) if title else None,
        showlegend=legend,
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.22, yanchor="top"),
    )
    fig.update_xaxes(showgrid=True, gridcolor=_grid(), automargin=True, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor=_grid(), automargin=True, zeroline=False)
    return fig


def risk_gauge(score, level):
    color = LEVEL_COLORS.get(level, "#475569")
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number=dict(suffix="/100", font=dict(size=40, color=color)),
        title=dict(text=f"<b>{level}</b>", font=dict(size=22, color=color)),
        gauge=dict(axis=dict(range=[0, 100], tickvals=[0, 25, 50, 75, 100]), bar=dict(color=color, thickness=0.28),
                   steps=[dict(range=[0, 25], color="#DCEFE4"), dict(range=[25, 50], color="#F6EBC8"),
                          dict(range=[50, 75], color="#F9DFC6"), dict(range=[75, 100], color="#F2D0D0")])))
    return _base(fig, height=260, legend=False)


def score_breakdown(assessment):
    mx = assessment.get("max_points", {"rainfall": 40, "river": 40, "weather": 20})
    names = ["Rainfall", "River condition", "Weather"]
    vals = [assessment["rainfall_score"], assessment["river_score"], assessment["weather_score"]]
    caps = [mx["rainfall"], mx["river"], mx["weather"]]
    fig = go.Figure()
    fig.add_bar(y=names, x=caps, orientation="h", name="Maximum",
                marker_color="#33454F" if _MODE["dark"] else "#E2E8F0", hoverinfo="skip")
    fig.add_bar(y=names, x=vals, orientation="h", name="Points", marker_color="#28766f",
                text=[f"{v}/{c}" for v, c in zip(vals, caps)], textposition="inside")
    fig.update_layout(barmode="overlay", yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 40], title="Points"))
    return _base(fig, height=250, title="Score contribution by indicator")


def hourly_rainfall(weather):
    h = weather["hourly"]
    df = pd.DataFrame({"time": pd.to_datetime(h["time"]), "mm": h["precipitation"],
                       "prob": h.get("precipitation_probability")})
    now = pd.to_datetime(weather["now"])
    df = df[(df["time"] > now - pd.Timedelta(hours=24)) & (df["time"] <= now + pd.Timedelta(hours=48))]
    past, fut = df[df["time"] <= now], df[df["time"] > now]
    peak = float(df["mm"].max()) if df["mm"].notna().any() else 0.0
    fig = go.Figure()
    fig.add_bar(x=past["time"], y=past["mm"], name="Past 24 h (model)", marker_color="#64748B")
    fig.add_bar(x=fut["time"], y=fut["mm"], name="Forecast", marker_color="#2563EB")
    if df["prob"].notna().any():
        fig.add_scatter(x=fut["time"], y=fut["prob"], name="Chance of rain (%)", yaxis="y2", mode="lines",
                        line=dict(color="#2FA39A", width=2, dash="dot"))
    fig.add_shape(type="line", x0=now, x1=now, y0=0, y1=1, yref="paper", line=dict(color="#DC2626", width=1.5, dash="dash"))
    fig.add_annotation(x=now, y=0.98, yref="paper", text="Now", showarrow=False, xanchor="left", yanchor="top",
                       xshift=5, font=dict(color="#DC2626", size=12))
    fig.update_layout(
        bargap=0.15,
        yaxis=dict(title="Rain (mm per hour)", range=[0, max(1.0, peak * 1.2)], rangemode="tozero"),
        yaxis2=dict(title="Chance of rain (%)", overlaying="y", side="right", range=[0, 100], showgrid=False),
        xaxis=dict(tickformat="%H:%M<br>%d %b", nticks=8),
    )
    fig.update_layout(margin=dict(l=20, r=20))
    return _base(fig, height=340, title="Hourly rain: past 24 h and next 48 h")


def river_discharge(river):
    s = river["series"]
    df = pd.DataFrame({"date": pd.to_datetime(s["time"]), "q": s["river_discharge"]})
    today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    past, fut = df[df["date"] <= today], df[df["date"] >= today]
    top = float(df["q"].max()) if df["q"].notna().any() else 1.0
    fig = go.Figure()
    fig.add_scatter(x=past["date"], y=past["q"], name="Past (modelled)", mode="lines", line=dict(color="#64748B", width=2))
    fig.add_scatter(x=fut["date"], y=fut["q"], name="Forecast (modelled)", mode="lines+markers",
                    line=dict(color="#2563EB", width=2, dash="dash"))
    base = river.get("baseline_median_m3s")
    if base:
        fig.add_hline(y=base, line=dict(color="#2FA39A", width=1, dash="dot"),
                      annotation_text="30-day median", annotation_position="bottom right",
                      annotation_font=dict(color="#2FA39A", size=11))
    fig.update_layout(yaxis=dict(title="Discharge (m³/s)", range=[0, max(1.0, top * 1.15)], rangemode="tozero"),
                      xaxis=dict(tickformat="%d %b", nticks=6))
    return _base(fig, height=340, title="Modelled river discharge")


def overview_map(rows):
    ok = [r for r in rows if r["score"] is not None]
    dark = _MODE["dark"]
    fig = go.Figure(go.Scattergeo(
        lat=[r["latitude"] for r in ok], lon=[r["longitude"] for r in ok], mode="markers+text",
        text=[r["city"] for r in ok], textposition="top center", textfont=dict(color=_ink(), size=11),
        marker=dict(size=[14 + r["score"] / 4 for r in ok], color=[LEVEL_COLORS.get(r["level"], "#475569") for r in ok],
                    line=dict(width=1, color="white")),
        hovertext=[f"{r['city']}: {r['score']}/100 ({r['level']})<br>Rain 24 h: {r['rain_24h_mm']} mm" for r in ok],
        hoverinfo="text"))
    fig.update_geos(lonaxis_range=[60, 78], lataxis_range=[23, 38], showcountries=True,
                    countrycolor="#64748B" if dark else "#94A3B8", showland=True,
                    landcolor="#22323B" if dark else "#F1F5F9", showocean=True,
                    oceancolor="#12202A" if dark else "#E0F2FE", bgcolor="rgba(0,0,0,0)", resolution=50)
    return _base(fig, height=460, legend=False)


def overview_bars(rows):
    ok = [r for r in rows if r["score"] is not None]
    fig = go.Figure(go.Bar(x=[r["score"] for r in ok], y=[r["city"] for r in ok], orientation="h",
                           marker_color=[LEVEL_COLORS.get(r["level"], "#475569") for r in ok],
                           text=[r["level"] for r in ok], textposition="auto"))
    fig.update_layout(yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 100], title="Risk score"))
    return _base(fig, height=max(280, 30 * len(ok) + 70), legend=False)
