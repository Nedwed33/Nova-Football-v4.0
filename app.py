# app.py  (NovaFootball — Streamlit UI: Dark 2025, readable, no code-codes shown)
import os
import sys
import subprocess
from datetime import datetime
import pandas as pd
import streamlit as st


PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")
REPORT_XLSX = os.path.join(OUT_DIR, "WEEKEND_REPORT.xlsx")

MARKET_LABEL_TO_CODE = {
    "1st Half – Over 0.5 Goals": "O05_1H",
    "2nd Half – Over 1.5 Goals": "O15_2H",
    "Both Teams To Score": "BTTS",
}
CODE_TO_MARKET_LABEL = {v: k for k, v in MARKET_LABEL_TO_CODE.items()}

PRETTY_HEADERS = {
    "league": "League",
    "date": "Match Date",
    "home": "Home Team",
    "away": "Away Team",
    "RECOMMENDATION": "Recommendation",
    "prob_%": "Probability (%)",
    "score": "Signal Strength (1–5)",
    "note": "Comment",

    "home_S1H_%": "Home scores 1H (%)",
    "home_C1H_%": "Home concedes 1H (%)",
    "away_S1H_%": "Away scores 1H (%)",
    "away_C1H_%": "Away concedes 1H (%)",

    "home_S2H_%": "Home scores 2H (%)",
    "home_C2H_%": "Home concedes 2H (%)",
    "away_S2H_%": "Away scores 2H (%)",
    "away_C2H_%": "Away concedes 2H (%)",

    "home_GS_%": "Home scored FT (%)",
    "home_GC_%": "Home conceded FT (%)",
    "away_GS_%": "Away scored FT (%)",
    "away_GC_%": "Away conceded FT (%)",
}

SIMPLE_COLS = ["league", "date", "home", "away", "RECOMMENDATION", "prob_%", "score", "note"]


def run_script(script_name: str) -> tuple[bool, str]:
    py = sys.executable
    r = subprocess.run(
        [py, script_name],
        cwd=PROJECT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return (r.returncode == 0, r.stdout)


def ensure_reports(auto: bool = True) -> tuple[bool, str]:
    """
    Auto-generate WEEKEND_REPORT.xlsx if missing.
    Returns (ok, combined_log).
    """
    if os.path.exists(REPORT_XLSX):
        return True, "Report exists."

    if not auto:
        return False, "Report missing and auto=False."

    ok1, out1 = run_script("main.py")
    if not ok1:
        return False, "main.py failed:\n" + out1

    ok2, out2 = run_script("build_weekend_report.py")
    if not ok2:
        return False, "build_weekend_report.py failed:\n" + out2

    return True, "Pipeline OK:\n" + out1 + "\n" + out2


def list_leagues_from_report(xlsx_path: str) -> list[str]:
    xl = pd.ExcelFile(xlsx_path)
    leagues = set()
    for s in xl.sheet_names:
        for suf in ("_O05_1H", "_O15_2H", "_BTTS"):
            if s.endswith(suf) and len(s) > len(suf):
                leagues.add(s[:-len(suf)])
    return sorted(leagues)


def sheet_name(league: str, market_code: str, view_all: str) -> str:
    """
    league == "ALL" -> TOP5/TOP10/GLOBAL
    league != "ALL" -> "{league}_{market_code}"
    """
    if league and league != "ALL":
        return f"{league}_{market_code}"

    if view_all == "TOP5":
        return f"TOP5_{market_code}"
    if view_all == "TOP10":
        return f"TOP10_{market_code}"
    return f"GLOBAL_{market_code}"


def normalize_types(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if "prob_%" in df.columns:
        df["prob_%"] = pd.to_numeric(df["prob_%"], errors="coerce")
    if "score" in df.columns:
        df["score"] = pd.to_numeric(df["score"], errors="coerce")
    return df


def humanize(df: pd.DataFrame, advanced: bool) -> pd.DataFrame:
    df = df.copy()
    if not advanced:
        cols = [c for c in SIMPLE_COLS if c in df.columns]
        df = df[cols].copy()
    df = df.rename(columns={c: PRETTY_HEADERS.get(c, c) for c in df.columns})
    return df


def apply_filters(df: pd.DataFrame, q: str, recos: list[str]) -> pd.DataFrame:
    df = df.copy()

    if "RECOMMENDATION" in df.columns and recos:
        df = df[df["RECOMMENDATION"].isin(recos)].copy()

    q = (q or "").strip().lower()
    if q:
        cols = [c for c in ["league", "home", "away"] if c in df.columns]
        if cols:
            mask = False
            for c in cols:
                mask = mask | df[c].astype(str).str.lower().str.contains(q, na=False)
            df = df[mask].copy()

    # default sort
    if "prob_%" in df.columns and "date" in df.columns:
        df = df.sort_values(["prob_%", "date"], ascending=[False, True], na_position="last")
    elif "prob_%" in df.columns:
        df = df.sort_values(["prob_%"], ascending=[False], na_position="last")
    elif "date" in df.columns:
        df = df.sort_values(["date"], ascending=[True], na_position="last")

    return df.reset_index(drop=True)


def style_df_dark(df: pd.DataFrame) -> "pd.io.formats.style.Styler":
    """
    Dark table with readable contrast.
    """
    sty = df.style

    # base
    sty = sty.set_table_styles([
        {"selector": "table", "props": [
            ("background-color", "#0b1220"),
            ("color", "#e6edf3"),
            ("border-collapse", "collapse"),
            ("border", "1px solid rgba(255,255,255,0.10)"),
        ]},
        {"selector": "thead th", "props": [
            ("background-color", "#0f1b2e"),
            ("color", "#e6edf3"),
            ("border-bottom", "1px solid rgba(255,255,255,0.12)"),
            ("font-weight", "700"),
            ("text-align", "center"),
        ]},
        {"selector": "tbody td", "props": [
            ("border-top", "1px solid rgba(255,255,255,0.08)"),
            ("text-align", "center"),
        ]},
        {"selector": "tbody tr:hover", "props": [
            ("background-color", "rgba(255,255,255,0.06)"),
        ]},
    ])

    return sty


# ---------------------------
# PAGE CONFIG + DARK THEME CSS
# ---------------------------
st.set_page_config(
    page_title="NovaFootball — Weekend Recommendations",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      /* =====================================================
         GLOBAL DARK BASE
         ===================================================== */
      html, body, [class*="css"]  {
        font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, "Noto Sans", "Liberation Sans", sans-serif;
      }

      .stApp {
        background:
          radial-gradient(1200px 600px at 20% 0%, rgba(60,90,160,0.25), transparent 55%),
          radial-gradient(900px 500px at 80% 10%, rgba(160,70,140,0.18), transparent 60%),
          #070b14;
        color: #e6edf3;
      }

      /* =====================================================
         TOP BAR (HEADER)
         ===================================================== */
      header[data-testid="stHeader"] {
        background: linear-gradient(
          180deg,
          rgba(15,20,35,0.95),
          rgba(10,15,30,0.92)
        ) !important;
        border-bottom: 1px solid rgba(255,255,255,0.12) !important;
      }

      header[data-testid="stHeader"] * {
        background: transparent !important;
        color: #ffffff !important;
      }

      header[data-testid="stHeader"] svg {
        fill: #ffffff !important;
      }

      /* =====================================================
         SIDEBAR
         ===================================================== */
      section[data-testid="stSidebar"] {
        background: linear-gradient(
          180deg,
          rgba(255,255,255,0.04),
          rgba(255,255,255,0.02)
        );
        border-right: 1px solid rgba(255,255,255,0.08);
      }

      section[data-testid="stSidebar"] > div {
        padding-top: 1.1rem;
      }

      section[data-testid="stSidebar"] p,
      section[data-testid="stSidebar"] span,
      section[data-testid="stSidebar"] label {
        color: #e6edf3 !important;
      }

      /* =====================================================
         TITLES
         ===================================================== */
      .nf-title {
        font-size: 1.55rem;
        font-weight: 850;
        letter-spacing: -0.02em;
        color: #ffffff;
      }

      .nf-sub {
        opacity: 0.85;
        margin-top: 0.2rem;
        color: #e6edf3;
      }

      /* =====================================================
         INFO / METRIC CARDS (THE ONES YOU POINTED AT)
         ===================================================== */
      div[data-testid="stMetric"] {
        background: rgba(255,255,255,0.10);
        border-radius: 18px;
        padding: 14px 16px;
        border: 1px solid rgba(255,255,255,0.35);
        color: #ffffff;
      }

      div[data-testid="stMetric"] * {
        color: #ffffff !important;
      }

      /* =====================================================
         GENERIC CARDS
         ===================================================== */
      .nf-card {
        background: rgba(255,255,255,0.10);
        border-radius: 18px;
        padding: 14px 16px;
        border: 1px solid rgba(255,255,255,0.30);
        backdrop-filter: blur(10px);
        color: #ffffff;
      }

      .nf-chip {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 999px;
        border: 1px solid rgba(255,255,255,0.30);
        background: rgba(255,255,255,0.12);
        font-size: 0.85rem;
        margin-right: 6px;
        color: #ffffff;
      }

      /* =====================================================
         INPUTS
         ===================================================== */
      div[data-baseweb="select"] > div,
      div[data-baseweb="input"] > div {
        background-color: rgba(255,255,255,0.08) !important;
        border-color: rgba(255,255,255,0.25) !important;
        color: #ffffff !important;
      }

      /* =====================================================
         BUTTONS
         ===================================================== */
      .stButton > button {
        background: rgba(255,255,255,0.10);
        color: #ffffff;
        border: 1px solid rgba(255,255,255,0.25);
        border-radius: 12px;
      }

      .stButton > button:hover {
        background: rgba(255,255,255,0.16);
        border-color: rgba(255,255,255,0.35);
      }

      /* DOWNLOAD BUTTON – ALWAYS DARK */
      div.stDownloadButton > button {
        background: rgba(255,255,255,0.10) !important;
        color: #ffffff !important;
        border: 1px solid rgba(255,255,255,0.30) !important;
        border-radius: 12px !important;
      }

      div.stDownloadButton > button:hover {
        background: rgba(255,255,255,0.16) !important;
      }

      /* =====================================================
         TABLE — KEEP LIGHT (AS REQUESTED)
         ===================================================== */
      .stDataFrame {
        background: #ffffff;
        border-radius: 14px;
        overflow: hidden;
      }

      .stDataFrame table {
        color: #111111;
      }

      /* =====================================================
         SPACING
         ===================================================== */
      .block-container {
        padding-top: 1.0rem;
        padding-bottom: 1.2rem;
      }
    </style>
    """,
    unsafe_allow_html=True
)

# ---------------------------
# Pipeline / Report
# ---------------------------
if "pipeline_log" not in st.session_state:
    st.session_state.pipeline_log = ""

ok, logtxt = ensure_reports(auto=True)
st.session_state.pipeline_log = logtxt

if not ok:
    st.error("Pipeline failed. Check logs below.")
    with st.expander("Pipeline status / logs", expanded=True):
        st.code(st.session_state.pipeline_log)
    st.stop()

if not os.path.exists(REPORT_XLSX):
    st.error("Missing output/WEEKEND_REPORT.xlsx")
    with st.expander("Pipeline status / logs", expanded=True):
        st.code(st.session_state.pipeline_log)
    st.stop()

leagues = ["ALL"] + list_leagues_from_report(REPORT_XLSX)

# ---------------------------
# Sidebar controls
# ---------------------------
with st.sidebar:
    st.markdown('<div class="nf-title">NovaFootball</div>', unsafe_allow_html=True)
    st.markdown('<div class="nf-sub">Weekend recommendations • dark UI</div>', unsafe_allow_html=True)
    st.write("")

    market_label = st.selectbox("Market", list(MARKET_LABEL_TO_CODE.keys()), index=1)
    market_code = MARKET_LABEL_TO_CODE[market_label]

    league = st.selectbox("League", leagues, index=0)

    view_all = st.selectbox(
        "View (ALL only)",
        ["TOP5", "TOP10", "GLOBAL"],
        index=1,
        disabled=(league != "ALL"),
    )

    advanced = st.toggle("Advanced details", value=False)

    recos = st.multiselect(
        "Recommendation filter",
        ["STRONG", "OK", "WATCH", "SKIP"],
        default=["STRONG", "OK", "WATCH"],
    )

    q = st.text_input("Search (league/home/away)", value="")

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Refresh (recalc)", use_container_width=True):
            ok1, out1 = run_script("main.py")
            ok2, out2 = (False, "")
            if ok1:
                ok2, out2 = run_script("build_weekend_report.py")
            st.session_state.pipeline_log = out1 + "\n" + out2
            if not ok1 or not ok2:
                st.error("Recalc failed. Open logs.")
            else:
                st.success("Recalculated.")
            st.rerun()

    with c2:
        if st.button("Reload report", use_container_width=True):
            st.rerun()

    st.write("")
    st.markdown("**How to read**")
    st.markdown(
        """
        <div class="nf-card">
          <div class="nf-chip">Probability (%)</div> estimated chance for selected market.<br/>
          <div class="nf-chip">Signal Strength</div> 1–5 (5 = very strong).<br/>
          <div class="nf-chip">Recommendation</div> STRONG / OK / WATCH / SKIP
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------
# Main content
# ---------------------------
sheet = sheet_name(league, market_code, view_all)

st.markdown(f"## {market_label}")
st.caption(f"Source: output/WEEKEND_REPORT.xlsx • Sheet: {sheet}")

with st.expander("Pipeline status / logs", expanded=False):
    st.code(st.session_state.pipeline_log)

xl = pd.ExcelFile(REPORT_XLSX)
if sheet not in xl.sheet_names:
    st.error(f"Missing sheet in report: {sheet}")
    st.stop()

df = pd.read_excel(REPORT_XLSX, sheet_name=sheet)
df = normalize_types(df)

df_f = apply_filters(df, q=q, recos=recos)

best = None
if "prob_%" in df_f.columns:
    s = df_f["prob_%"].dropna()
    best = float(s.max()) if len(s) else None

# Metrics (no internal codes!)
m1, m2, m3, m4 = st.columns([1, 1, 1, 1])
with m1:
    st.metric("League", league)
with m2:
    st.metric("Market", market_label)
with m3:
    st.metric("Visible rows", len(df_f))
with m4:
    st.metric("Best Probability (%)", f"{best:.1f}" if best is not None else "-")

# Prepare display df
df_show = df_f.copy()

if "date" in df_show.columns:
    df_show["date"] = pd.to_datetime(df_show["date"], errors="coerce")
    df_show["date"] = df_show["date"].dt.strftime("%Y-%m-%d %H:%M")

df_show = humanize(df_show, advanced=advanced)

# Dark table via Styler
st.write("")
st.dataframe(
    style_df_dark(df_show),
    use_container_width=True,
    hide_index=True,
)

# Download button (dark)
st.download_button(
    "Download current view (CSV)",
    data=df_show.to_csv(index=False).encode("utf-8"),
    file_name=f"NovaFootball_{league}_{market_code}.csv",
    mime="text/csv",
)
