"""
Data loading and metric calculation for the Advanced Team Metrics Dashboard.

Uses nflreadpy (Polars) + Streamlit caching.
Computes team-level EPA/play and success rate for offense and defense.
"""

# Lazy eval on typstrings for faster loading
from __future__ import annotations

import streamlit as st
import nflreadpy as nfl
import polars as pl
import pandas as pd

@st.cache_data(
    ttl=3600,
    show_spinner="Fetching play-by-play data..."
)
def _load_raw_pbp(season: int) -> pl.DataFrame:
    """Load raw play-by-play data for a season (cached)"""
    try:
        pbp = nfl.load_pbp(seasons=[season])
        if pbp is None or pbp.height == 0:
            return pl.DataFrame()
        return pbp
    except Exception as e:
        st.error(f"Failed to load play-by-play for {season}: {e}")
        return pl.DataFrame()


@st.cache_data(
    ttl=3600,
    show_spinner=False
)
def load_team_metrics(
    season: int,
    season_type: str = "REG",
    min_week: int | None = None,
    max_week: int | None = None,
) -> pd.DataFrame:
    """
    Compute team-level advanced metrics for a season.

    Parameters
    ----------
    season : int
        NFL season year (e.g. 2024, 2025).
    season_type : str
        "REG" (regular season), "POST", or "REG+POST". Default "REG".
    min_week, max_week : int | None
        Optional week range filter (inclusive).

    Returns
    -------
    pd.DataFrame
        Ranked team metrics with offense and defense stats.
        Columns include rank, team, plays, epa_per_play, success_rate,
        pass_epa, rush_epa, and defensive counterparts.
    """
    pbp = _load_raw_pbp(season)

    # Build filter expressions
    filters = [
        pl.col("epa").is_not_null(),
        pl.col("play_type").is_in(["pass", "run"]),
        pl.col("posteam").is_not_null(),
        pl.col("defteam").is_not_null(),
    ]

    if season_type == "REG":
        filters.append(pl.col("season_type") == "REG")
    elif season_type == "POST":
        filters.append(pl.col("season_type") == "POST")
    # "REG+POST" means no season_type filter

    if min_week is not None:
        filters.append(pl.col("week") >= min_week)
    if max_week is not None:
        filters.append(pl.col("week") <= max_week)

    plays = pbp.filter(*filters)

    if plays.height == 0:
        st.warning(f"No qualifying plays found for season {season}.")
        return pd.DataFrame()

    # Offense metrics
    offense = (
        plays.group_by("posteam")
        .agg(
            plays=pl.len(),
            epa_per_play=pl.col("epa").mean(),
            success_rate=pl.col("success").mean(),
            pass_epa=pl.col("epa").filter(pl.col("play_type") == "pass").mean(),
            rush_epa=pl.col("epa").filter(pl.col("play_type") == "run").mean(),
            pass_plays=pl.col("play_type").filter(
                pl.col("play_type") == "pass").len(),
            rush_plays=pl.col("play_type").filter(
                pl.col("play_type") == "run").len(),
        )
        .rename({"posteam": "team"})
        )

    # Defense metrics (EPA allowed)
    defense = (
        plays.group_by("defteam")
        .agg(
            def_plays=pl.len(),
            def_epa_per_play=pl.col("epa").mean(),  # higher = worse for defense
            def_success_rate=pl.col("success").mean(),
            def_pass_epa=pl.col("epa").filter(pl.col("play_type") == "pass").mean(),
            def_rush_epa=pl.col("epa").filter(pl.col("play_type") == "run").mean(),
        )
        .rename({"defteam": "team"})
    )

    # Join offense + defense
    metrics = offense.join(defense, on="team", how="full", coalesce=True)

    # Fill missing teams (rare) and sort
    metrics = (
        metrics
        .with_columns(
            pl.col("plays").fill_null(0),
            pl.col("def_plays").fill_null(0),
        )
        .sort("epa_per_play", descending=True, nulls_last=True)
        .with_row_index("rank", offset=1)
        .select(
            "rank",
            "team",
            "plays",
            "epa_per_play",
            "success_rate",
            "pass_epa",
            "rush_epa",
            "pass_plays",
            "rush_plays",
            "def_plays",
            "def_epa_per_play",
            "def_success_rate",
            "def_pass_epa",
            "def_rush_epa",
        )
    )

    return metrics.to_pandas()

@st.cache_data(ttl=86400)  # Team info changes rarely
def load_teams() -> pd.DataFrame:
    """Load team metadata (names, logos, colors) for display enrichment."""
    try:
        teams = nfl.load_teams()
        if hasattr(teams, "to_pandas"):
            teams = teams.to_pandas()
        # Keep useful columns
        keep = [
            c for c in [
                "team_abbr", "team_name", "team_nick", "team_logo_espn",
                "team_color", "team_color2", "team_wordmark"
            ] if c in teams.columns
        ]
        return teams[keep].rename(columns={"team_abbr": "team"})
    except Exception:
        return pd.DataFrame()


def get_available_seasons(lookback: int = 6) -> list[int]:
    """Return a list of recent seasons for the selector (current first)."""
    try:
        current = nfl.get_current_season()
    except Exception:
        current = datetime.now().year
    return list(range(current, current - lookback, -1))
