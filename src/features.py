"""Feature engineering for the Ballon d'Or analysis table.

Builds on ``preprocessing.build_analysis_dataset``: adds per-90 rates,
team-success features, and within-year ranks so players can be compared
fairly across seasons. Metrics that are missing in the source (for example
xG in 2016-2017) stay missing; nothing is imputed here.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .preprocessing import build_analysis_dataset
except ImportError:
    from preprocessing import build_analysis_dataset

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_PATH = REPO_ROOT / "data" / "processed" / "analysis_features.csv"

# Minimum minutes before a per-90 rate is reported, to avoid tiny-sample noise.
MIN_MINUTES_FOR_RATES = 450

PER_90_SOURCES = (
    "goals",
    "assists",
    "shots",
    "shots_on_target",
    "xg",
    "xag",
    "sca",
    "gca",
    "tackles",
    "interceptions",
)

# Features ranked within each award year (higher value = rank 1).
YEAR_RANKED_FEATURES = (
    "goal_contributions",
    "goal_contributions_per_90",
    "xg_plus_xag_per_90",
    "win_rate",
    "minutes",
)


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denominator = denominator.astype("Float64")
    result = numerator.astype("Float64") / denominator.where(denominator != 0)
    return result.astype("Float64")


def add_per_90_rates(
    frame: pd.DataFrame, min_minutes: int = MIN_MINUTES_FOR_RATES
) -> pd.DataFrame:
    """Add ``<metric>_per_90`` columns; rates below ``min_minutes`` are missing."""
    out = frame.copy()
    if "minutes" not in out.columns:
        return out
    nineties = out["minutes"].astype("Float64") / 90
    enough = out["minutes"].astype("Float64") >= min_minutes
    for metric in PER_90_SOURCES:
        if metric in out.columns:
            rate = _safe_divide(out[metric], nineties)
            out[f"{metric}_per_90"] = rate.where(enough)
    return out


def add_output_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Goal contributions, non-penalty goals, finishing and expected output."""
    out = frame.copy()
    if {"goals", "assists"} <= set(out.columns):
        out["goal_contributions"] = out["goals"] + out["assists"]
        if "minutes" in out.columns:
            nineties = out["minutes"].astype("Float64") / 90
            enough = out["minutes"].astype("Float64") >= MIN_MINUTES_FOR_RATES
            out["goal_contributions_per_90"] = _safe_divide(
                out["goal_contributions"], nineties
            ).where(enough)
    if {"goals", "penalty_goals"} <= set(out.columns):
        out["non_penalty_goals"] = out["goals"] - out["penalty_goals"]
    if {"goals", "xg"} <= set(out.columns):
        # Positive = scored more than expected. Missing when xG is missing.
        out["goals_minus_xg"] = out["goals"] - out["xg"]
    if {"shots_on_target", "shots"} <= set(out.columns):
        out["shot_accuracy"] = _safe_divide(out["shots_on_target"], out["shots"])
    if {"xg_per_90", "xag_per_90"} <= set(out.columns):
        out["xg_plus_xag_per_90"] = out["xg_per_90"] + out["xag_per_90"]
    return out


def add_team_success_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Win rate and points-per-game from the parsed W-D-L record."""
    out = frame.copy()
    if {"wins", "draws", "losses"} <= set(out.columns):
        games = out["wins"] + out["draws"] + out["losses"]
        out["matches_with_result"] = games
        out["win_rate"] = _safe_divide(out["wins"], games)
        out["points_per_game"] = _safe_divide(3 * out["wins"] + out["draws"], games)
    return out


def add_within_year_ranks(
    frame: pd.DataFrame, features: tuple[str, ...] = YEAR_RANKED_FEATURES
) -> pd.DataFrame:
    """Rank each feature inside its award year (1 = best, ties share the min)."""
    out = frame.copy()
    for feature in features:
        if feature in out.columns:
            out[f"{feature}_year_rank"] = (
                out.groupby("year")[feature]
                .rank(ascending=False, method="min")
                .astype("Int64")
            )
    return out


def add_year_standardised_points(frame: pd.DataFrame) -> pd.DataFrame:
    """Put voting points on a comparable scale across award years.

    The points scale changed between editions (2024 used a different jury
    size and scoring), so raw points are not comparable year to year.
    Adds a within-year z-score of points and points as a share of that
    year's winner. ``points_share`` from preprocessing is left as is.
    """
    out = frame.copy()
    if "points" not in out.columns:
        return out
    grouped = out.groupby("year")["points"]
    std = grouped.transform("std").replace(0, np.nan)
    out["points_z_in_year"] = (out["points"] - grouped.transform("mean")) / std
    out["points_pct_of_winner"] = _safe_divide(out["points"], grouped.transform("max"))
    return out


def build_feature_table(dataset: pd.DataFrame | None = None, **build_kwargs) -> pd.DataFrame:
    """Return the analysis table with all engineered features.

    ``is_synthetic`` and ``data_label`` from preprocessing are kept, so any
    saved output still says whether a row came from real or sample data.
    """
    base = dataset if dataset is not None else build_analysis_dataset(**build_kwargs)
    out = add_per_90_rates(base)
    out = add_output_features(out)
    out = add_team_success_features(out)
    out = add_within_year_ranks(out)
    out = add_year_standardised_points(out)
    return out


def feature_vote_correlations(
    features: pd.DataFrame,
    target: str = "points_share",
    candidates: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Spearman correlation of each numeric feature with the vote target.

    Rows with a missing feature are dropped per feature, and ``n`` says how
    many rows each correlation used.
    """
    numeric = features.select_dtypes(include=[np.number, "Float64", "Int64"])
    columns = candidates or tuple(
        column
        for column in numeric.columns
        if column != target
        and not column.startswith("points")
        and column not in {"rank", "year"}
        and not column.endswith("_year_rank")
    )
    rows = []
    for column in columns:
        pair = features[[column, target]].dropna()
        if len(pair) < 10 or pair[column].nunique() < 2:
            continue
        rho = pair[column].astype(float).corr(pair[target].astype(float), method="spearman")
        rows.append({"feature": column, "spearman_rho": rho, "n": len(pair)})
    result = pd.DataFrame(rows, columns=["feature", "spearman_rho", "n"])
    return result.sort_values("spearman_rho", key=lambda s: s.abs(), ascending=False).reset_index(drop=True)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--performance-path", type=Path, default=None)
    args = parser.parse_args()

    table = build_feature_table(performance_path=args.performance_path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output, index=False)
    synthetic = int(table["is_synthetic"].sum()) if "is_synthetic" in table.columns else 0
    print(f"Wrote {len(table)} rows x {table.shape[1]} columns to {args.output}")
    print(f"Synthetic rows: {synthetic} / {len(table)}")
    print(feature_vote_correlations(table).head(10).to_string(index=False))


if __name__ == "__main__":
    main()
