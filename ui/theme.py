"""Light, teal 'Intelligence Centre' theme (matches the original prototype's look).

The CSS forces a light appearance so the app looks the same even when the
visitor's browser or Streamlit theme is dark. Dynamic text is always escaped.
"""
import html

LEVEL_COLORS = {"Low": "#2F7D5B", "Moderate": "#B7791F", "High": "#D9772B", "Very High": "#B54747"}
LEVEL_BG = {"Low": "#E6F4EC", "Moderate": "#FBF1DA", "High": "#FDEBDD", "Very High": "#F8E3E3"}
CONF_COLORS = {"Higher": "#2F7D5B", "Limited": "#B7791F", "Low": "#B54747"}
TEAL, TEAL_DARK, INK, MUTED = "#28766f", "#1f5e59", "#243746", "#657783"

LIGHT_VARS = {"page": "#f4f6f5", "surface": "#ffffff", "soft": "#edf2f1", "ink": "#243746", "muted": "#657783",
              "line": "#dce4e2", "teal": "#28766f", "teal-dark": "#1f5e59", "table-even": "#f8fafc", "input-border": "#cbd6d3",
              "info-bg": "#edf5f2", "info-bd": "#c9dfd8", "info-fg": "#1f5e59",
              "warn-bg": "#fbf1da", "warn-bd": "#ecd9a8", "warn-fg": "#7a5413",
              "error-bg": "#f8e3e3", "error-bd": "#e8bcbc", "error-fg": "#8c2f2f",
              "ok-bg": "#e6f4ec", "ok-bd": "#b9dcc9", "ok-fg": "#1f5e44", "scheme": "light"}
DARK_VARS = {"page": "#0f171c", "surface": "#172229", "soft": "#22323b", "ink": "#e5ecea", "muted": "#9fb0b8",
             "line": "#2c3d46", "teal": "#28766f", "teal-dark": "#6fd3c7", "table-even": "#1b2830", "input-border": "#3a4f5a",
             "info-bg": "#14302c", "info-bd": "#245a52", "info-fg": "#9be0d4",
             "warn-bg": "#3a2f12", "warn-bd": "#6b5521", "warn-fg": "#f1d28a",
             "error-bg": "#3d1c1c", "error-bd": "#7a3333", "error-fg": "#f3b4b4",
             "ok-bg": "#163326", "ok-bd": "#2c6246", "ok-fg": "#a6e3c0", "scheme": "dark"}

CSS_TEMPLATE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600;700&display=swap');
:root{__VARS__}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main {
  background: var(--page) !important; color: var(--ink) !important; font-family: 'Source Sans 3', sans-serif !important;}
[data-testid="stHeader"] {background: var(--page) !important; border-bottom: 1px solid var(--line);}
[data-testid="stHeader"] *, [data-testid="stToolbar"] *, [data-testid="stSidebarCollapseButton"] *,
[data-testid="stExpandSidebarButton"] *, [data-testid="collapsedControl"] * {color: var(--ink) !important; fill: var(--ink) !important;}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div {background: var(--surface) !important; border-right:1px solid var(--line);}
.block-container {max-width: 1400px; padding-top: 3.2rem; padding-bottom: 2.6rem;}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5 {color: var(--ink) !important; font-weight: 650; letter-spacing: -.2px;}
.stApp p, .stApp li, .stApp label, .stApp [data-testid="stMarkdownContainer"] p {color: var(--ink);}
.stApp [data-testid="stCaptionContainer"], .stApp small {color: var(--muted) !important;}
[data-testid="stSpinner"] * {color: var(--ink) !important;}
[data-testid="stMetric"] {background: var(--surface); border:1px solid var(--line); border-radius:9px; padding:14px 16px;
  box-shadow:0 1px 2px rgba(25,45,55,.035);}
[data-testid="stMetricLabel"] * {color: var(--muted) !important; font-size:13px !important;}
[data-testid="stMetricValue"] * {color: var(--teal-dark) !important; font-weight:700;}
[data-testid="stMetricLabel"] *, [data-testid="stMetricValue"] * {white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; overflow-wrap: anywhere; line-height: 1.25 !important;}
[data-testid="stMetricValue"] {font-size: clamp(20px, 2vw, 28px) !important;}
[data-testid="stRadio"] label p, [data-testid="stToggle"] label p {white-space: normal;}
[data-testid="stHorizontalBlock"] {gap: 0.9rem;}
[data-testid="stElementContainer"] {max-width: 100%;}
.dl-hero {clear: both;}
.stButton > button {background: var(--teal); color:#fff !important; border:1px solid var(--teal); border-radius:7px; font-weight:600; min-height:40px;}
.stButton > button:hover {filter: brightness(.92); color:#fff !important;}
.stButton > button p {color:#fff !important;}
.stDownloadButton > button {background: var(--surface); color: var(--teal-dark) !important; border:1px solid var(--input-border); border-radius:7px; font-weight:600;}
.stDownloadButton > button p {color: var(--teal-dark) !important;}
input, textarea {background: var(--surface) !important; color: var(--ink) !important;}
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="base-input"] {background: var(--surface) !important; border-color: var(--input-border) !important;}
div[data-baseweb="select"] * {color: var(--ink) !important;}
div[data-baseweb="popover"], div[data-baseweb="popover"] ul, div[data-baseweb="menu"], div[data-baseweb="popover"] > div {background: var(--surface) !important;}
div[data-baseweb="popover"] li, div[data-baseweb="popover"] li *, div[data-baseweb="popover"] [role="menuitem"] * {color: var(--ink) !important; background: var(--surface) !important;}
div[data-baseweb="popover"] li:hover, div[data-baseweb="popover"] li[aria-selected="true"] {background: var(--soft) !important;}
[data-testid="stVerticalBlockBorderWrapper"] {background: var(--surface);}
[data-testid="stExpander"] {background: var(--surface); border:1px solid var(--line); border-radius:8px;}
hr {border-color: var(--line);}
.dl-hero {background: var(--surface); border:1px solid var(--line); border-left:5px solid var(--teal); padding:22px 26px; border-radius:9px;
  margin-bottom:20px; box-shadow:0 1px 3px rgba(25,45,55,.035);}
.dl-hero h1 {font-size:30px; margin:0 0 4px 0; color: var(--ink) !important;}
.dl-hero p {color: var(--muted) !important; font-size:15px; margin:0;}
.dl-tag {display:inline-block; padding:4px 9px; background: var(--info-bg); border:1px solid var(--info-bd); color: var(--info-fg);
  border-radius:4px; font-size:11px; font-weight:700; letter-spacing:.6px; margin-bottom:10px;}
.dl-panel {background: var(--surface); border:1px solid var(--line); border-radius:9px; padding:16px 18px; margin-bottom:12px;
  box-shadow:0 1px 2px rgba(25,45,55,.025);}
.dl-panel h3, .dl-panel h4 {color: var(--teal-dark) !important; margin-top:0;}
.dl-muted {color: var(--muted); font-size:13px;}
.dl-step {font-weight:700; color: var(--teal-dark); font-size:12px; letter-spacing:.07em; text-transform:uppercase; margin:6px 0 6px 0;}
.dl-pill {display:inline-block; padding:4px 12px; border-radius:999px; font-weight:700; font-size:14px;}
.dl-notice {border-radius:8px; padding:10px 14px; margin:8px 0; font-size:14px; border:1px solid; line-height:1.45;}
.dl-notice.info {background: var(--info-bg); border-color: var(--info-bd); color: var(--info-fg);}
.dl-notice.warn {background: var(--warn-bg); border-color: var(--warn-bd); color: var(--warn-fg);}
.dl-notice.error {background: var(--error-bg); border-color: var(--error-bd); color: var(--error-fg);}
.dl-notice.ok {background: var(--ok-bg); border-color: var(--ok-bd); color: var(--ok-fg);}
.dl-notice b {color: inherit;}
.agent-node {background: var(--surface); border:1px solid var(--line); border-top:3px solid var(--teal); border-radius:8px; padding:14px 10px; text-align:center; min-height:130px;}
.agent-node.failed {border-top-color:#b54747;}
.agent-node.waiting {border-top-color: var(--line);}
.agent-number {font-size:23px; color: var(--teal-dark); font-weight:700;}
.agent-title {font-size:13px; color: var(--ink); font-weight:700;}
.agent-status {font-size:12px; margin-top:6px; color: var(--teal-dark);}
.agent-node.failed .agent-status {color:#b54747;} .agent-node.waiting .agent-status {color: var(--muted);}
table.dl-table {width:100%; border-collapse:collapse; font-size:14px; background: var(--surface); border:1px solid var(--line);}
table.dl-table th {background:#1E293B; color:#fff; text-align:left; padding:8px 10px; font-weight:600; font-size:13px;}
table.dl-table td {padding:7px 10px; border-top:1px solid var(--line); color: var(--ink);}
table.dl-table tr:nth-child(even) td {background: var(--table-even);}
.dl-footer {color: var(--muted); font-size:12px; text-align:center; padding:22px 10px 4px 10px; line-height:1.7;}
.dl-brand {font-size:20px; font-weight:700; color: var(--teal-dark); margin-bottom:2px;}
</style>
"""


def css(dark=False):
    """Stylesheet for the light (default) or dark appearance."""
    vars_ = DARK_VARS if dark else LIGHT_VARS
    block = "{" + ";".join(f"--{k}:{v}" for k, v in vars_.items()) + "}"
    return CSS_TEMPLATE.replace("__VARS__", block)



def esc(value):
    return html.escape("" if value is None else str(value))


def pill(text, level=None, color=None, bg=None):
    color = color or LEVEL_COLORS.get(level, "#475569")
    bg = bg or LEVEL_BG.get(level, "#E2E8F0")
    return f'<span class="dl-pill" style="color:{color};background:{bg}">{esc(text)}</span>'


def notice(kind, text, bold=None):
    """HTML callout (kind: info | warn | error | ok). `text` is escaped."""
    lead = f"<b>{esc(bold)}</b> " if bold else ""
    return f'<div class="dl-notice {kind}">{lead}{esc(text)}</div>'


def step_label(number, text):
    return f'<div class="dl-step">Step {number} &middot; {esc(text)}</div>'


def hero(title, subtitle, tag="DISASTER INTELLIGENCE CENTRE"):
    return (f'<div class="dl-hero"><span class="dl-tag">{esc(tag)}</span><h1>{esc(title)}</h1>'
            f'<p>{esc(subtitle)}</p></div>')


def html_table(rows, columns=None):
    """Light-themed table from a list of dicts (dark-mode safe, unlike st.dataframe)."""
    if not rows:
        return ""
    columns = columns or list(rows[0].keys())
    head = "".join(f"<th>{esc(c)}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{esc('' if r.get(c) is None else r.get(c))}</td>" for c in columns) + "</tr>"
                   for r in rows)
    return f'<table class="dl-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def agent_node(number, title, status, detail=""):
    cls = {"completed": "", "failed": "failed"}.get(status, "waiting")
    label = {"completed": "● Completed", "failed": "● Failed"}.get(status, "○ Waiting")
    return (f'<div class="agent-node {cls}"><div class="agent-number">{number}</div>'
            f'<div class="agent-title">{esc(title)}</div><div class="agent-status">{label}</div>'
            f'<div class="dl-muted">{esc(detail)}</div></div>')
