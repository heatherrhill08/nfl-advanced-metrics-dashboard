"""
Advanced Team Metrics Dashboard — main entry point.
"""

import streamlit as st

from utils.data import (
    load_team_metrics,
    load_teams,
    get_available_seasons
)

st.set_page_config(
    page_title="Advanced Team Metrics",
    page_icon="🏈",
    layout="wide",
)

st.title("🏈 Advanced Team Metrics Dashboard")
st.markdown("EPA/play, Success Rate, and more — powered by nflverse data via nflreadpy.")

# Sidebar controls
st.sidebar.header("Filters")
seasons = get_available_seasons()
season = st.sidebar.selectbox("Season", seasons, index=0)

season_type = st.sidebar.radio(
    "Season type",
    ["REG", "POST", "REG+POST"],
    index=0,
    horizontal=True,
)

# Optional week range
with st.sidebar.expander("Week range (optional)"):
    use_weeks = st.checkbox("Filter by week")
    min_week = max_week = None
    if use_weeks:
        col1, col2 = st.columns(2)
        min_week = col1.number_input("Min week", min_value=1, max_value=22, value=1)
        max_week = col2.number_input("Max week", min_value=1, max_value=22, value=18)

# Load data
with st.spinner("Calculating team metrics..."):
    df = load_team_metrics(
        season=season,
        season_type=season_type,
        min_week=min_week,
        max_week=max_week,
    )

if df.empty:
    st.warning("No data available for the selected filters.")
    st.stop()

# Enrich with team info if available
teams = load_teams()
if not teams.empty:
    df = df.merge(teams, on="team", how="left")

st.subheader(f"{season} Season Team Rankings ({season_type})")

fmt = {
    "epa_per_play": "{:.3f}",
    "success_rate": "{:.1%}",
    "pass_epa": "{:.3f}",
    "rush_epa": "{:.3f}",
    "def_epa_per_play": "{:.3f}",
    "def_success_rate": "{:.1%}",
    "def_pass_epa": "{:.3f}",
    "def_rush_epa": "{:.3f}",
}

display_cols = [
    "rank", "team", "plays",
    "epa_per_play", "success_rate",
    "pass_epa", "rush_epa",
    "def_epa_per_play", "def_success_rate",
]

if "team_name" in df.columns:
    display_cols.insert(2, "team_name")

display_cols = [
    "rank", "team", "plays",
    "epa_per_play", "success_rate",
    "pass_epa", "rush_epa",
    "def_epa_per_play", "def_success_rate",
    "def_pass_epa", "def_rush_epa",   # added
]

if "team_name" in df.columns:
    display_cols.insert(2, "team_name")

st.dataframe(
    df[display_cols].style.format(fmt, na_rep="—").background_gradient(
        subset=["epa_per_play", "pass_epa", "rush_epa"],
        cmap="RdYlGn",
    ).background_gradient(
        subset=["def_epa_per_play", "def_pass_epa", "def_rush_epa"],
        cmap="RdYlGn_r",
    ),
    width="stretch",          # updated (old use_container_width is deprecated)
    hide_index=True,
)

st.caption(
    "Offense metrics: higher is better. Defense metrics: lower EPA allowed is better. "
    "Success rate is the percentage of plays with positive EPA."
)
