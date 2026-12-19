"""Visual theme: palette, CSS and small HTML helpers (all dynamic text is escaped)."""
import html

NAVY, BLUE, TEAL = "#1E293B", "#2563EB", "#0F766E"
LEVEL_COLORS = {"Low": "#15803D", "Moderate": "#CA8A04", "High": "#EA580C", "Very High": "#B91C1C"}
LEVEL_BG = {"Low": "#DCFCE7", "Moderate": "#FEF9C3", "High": "#FFEDD5", "Very High": "#FEE2E2"}
CONF_COLORS = {"Higher": "#15803D", "Limited": "#CA8A04", "Low": "#B91C1C"}

CSS = """
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1250px;}
.dl-hero {background: linear-gradient(120deg, #1E293B 0%, #0F3D5E 60%, #0F766E 120%); color: #fff;
  border-radius: 16px; padding: 1.4rem 1.6rem; margin-bottom: 1rem;}
.dl-hero h1 {font-size: 1.9rem; margin: 0 0 .2rem 0; color: #fff; letter-spacing: -.01em;}
.dl-hero p {margin: 0; color: #CBD5E1; font-size: 1rem;}
.dl-chip {display:inline-block; margin-top:.7rem; padding:.18rem .65rem; border-radius:999px;
  background: rgba(255,255,255,.14); color:#E2E8F0; font-size:.78rem;}
.dl-card {background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:1rem 1.2rem; height:100%;}
.dl-pill {display:inline-block; padding:.25rem .8rem; border-radius:999px; font-weight:700; font-size:.95rem;}
.dl-small {color:#64748B; font-size:.85rem;}
.dl-big {font-size:2.6rem; font-weight:800; line-height:1.05;}
.dl-callout {border-left:5px solid #2563EB; background:#EFF6FF; border-radius:8px; padding:.7rem 1rem; margin:.6rem 0;}
.dl-warn {border-left:5px solid #CA8A04; background:#FEFCE8; border-radius:8px; padding:.6rem 1rem; margin:.4rem 0; font-size:.92rem;}
.dl-step {font-weight:700; color:#0F766E; font-size:.8rem; letter-spacing:.06em; text-transform:uppercase; margin-bottom:.2rem;}
.dl-disclaimer {border-top:1px solid #E2E8F0; margin-top:2rem; padding-top:.8rem; color:#64748B; font-size:.82rem;}
div[data-testid="stMetric"] {background:#fff; border:1px solid #E2E8F0; border-radius:12px; padding:.6rem .9rem;}
</style>
"""


def esc(value):
    return html.escape("" if value is None else str(value))


def pill(text, level=None, color=None, bg=None):
    color = color or LEVEL_COLORS.get(level, "#475569")
    bg = bg or LEVEL_BG.get(level, "#E2E8F0")
    return f'<span class="dl-pill" style="color:{color};background:{bg}">{esc(text)}</span>'


def step_label(number, text):
    return f'<div class="dl-step">Step {number} &middot; {esc(text)}</div>'
