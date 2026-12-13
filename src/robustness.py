"""Robustness check over award years 2008-2026 using league-only features.

The main analysis (2016-2024) uses all-competition totals. Those do not exist
for most other years, so this module repeats the leave-one-year-out comparison
on league-only numbers that are available in every year: goals, assists, shots
on target and minutes (win rate is not available, see data/README.md).

It reuses the models from ``src/modeling.py`` unchanged. Nothing here edits
the main feature table.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .features import add_per_90_rates
from .modeling import evaluate_leave_one_year_out, make_models, out_of_fold_predictions

REPO_ROOT = Path(__file__).resolve().parents[1]
LEAGUE_STATS_PATH = REPO_ROOT / "data" / "external" / "league_stats_2008_2026.csv"
TROPHIES_PATH = REPO_ROOT / "data" / "raw" / "trophies.csv"
CREATIVE_PATH = REPO_ROOT / "data" / "external" / "creative_stats_2016_2026.csv"

# Shots are left out on purpose: FBref only has them from 2015-16.
ROBUST_FEATURES = [
    "goals",
    "assists",
    "goal_contributions",
    "goals_per_90",
    "assists_per_90",
    "goal_contributions_per_90",
    "shots_on_target_per_90",
    "minutes",
]
TARGET = "score_z_in_year"

# Trophy columns from data/raw/trophies.csv (see data/README.md).
# "Separate flags" lets the model learn its own weights; trophy_score uses our own tier weights.
TROPHY_FLAGS = [
    "league_title",
    "domestic_cup",
    "ucl_title",
    "europa_league",
    "uefa_super_cup",
    "club_world_cup",
    "world_cup",
    "continental_title",
    "nations_league",
    "treble",
]
TROPHY_SCORE = ["trophy_score"]

# Creative (passing) stats from data/external/creative_stats_2016_2026.csv.
CREATIVE_TOTALS = ["key_passes", "xag", "prog_passes", "passes_final_third", "passes_penalty_area"]
CREATIVE_RATES = [f"{c}_per_90" for c in CREATIVE_TOTALS]
CREATIVE_FEATURES = CREATIVE_TOTALS + CREATIVE_RATES
MIN_COVERAGE = 0.6
MIN_MINUTES = 450  # same cut-off as src/features.py for per-90 rates


def load_league_table(path: Path = LEAGUE_STATS_PATH) -> pd.DataFrame:
    """Read the league-only table and add the within-year target.

    ``score`` is points in the points years and the vote percentage in the FIFA
    years. The z-score is taken inside each year over all 15 listed players, so
    the two scales become comparable and the target does not depend on how many
    players have stats.
    """
    table = pd.read_csv(path)
    table["score"] = table["points"].fillna(table["vote_share_pct"])
    grouped = table.groupby("year")["score"]
    table[TARGET] = (table["score"] - grouped.transform("mean")) / grouped.transform("std")
    return table


def prepare_robustness_frame(table: pd.DataFrame) -> pd.DataFrame:
    """Keep outfield players that have real league stats, and add per-90 rates."""
    frame = table[table["minutes"].notna() & (table["position"] != "Goalkeeper")].copy()
    frame["goal_contributions"] = frame["goals"] + frame["assists"]
    frame = add_per_90_rates(frame)
    frame["goal_contributions_per_90"] = frame["goals_per_90"] + frame["assists_per_90"]
    frame["era"] = pd.cut(
        frame["year"], [2000, 2015, 2024, 2030], labels=["2008-2015 (FIFA era mostly)", "2016-2024", "2025-2026"]
    )
    return frame.reset_index(drop=True)


def coverage_table(table: pd.DataFrame, frame: pd.DataFrame) -> pd.DataFrame:
    """Per year: how many of the 15 have stats and how many are used (outfield)."""
    out = pd.DataFrame({
        "listed": table.groupby("year").size(),
        "with_stats": table[table["minutes"].notna()].groupby("year").size(),
        "outfield_used": frame.groupby("year").size(),
        "assists_known": table[table["assists"].notna()].groupby("year").size(),
        "shots_known": table[table["shots"].notna()].groupby("year").size(),
        "SoT_known": table[table["shots_on_target"].notna()].groupby("year").size(),
    }).fillna(0).astype(int)
    out["voting_system"] = table.groupby("year")["voting_system"].first().str.replace(" \\(.*", "", regex=True)
    return out


def winner_hits(frame: pd.DataFrame, model_name: str, features: list[str] | None = None) -> pd.DataFrame:
    """Out-of-fold winner check, one row per year where the winner has stats."""
    oof = out_of_fold_predictions(frame, model_name=model_name, features=features or ROBUST_FEATURES, target=TARGET)
    rows = []
    for year, group in oof.groupby("year"):
        winner = group[group["rank"] == 1]
        if winner.empty:
            continue  # the real winner has no league stats this year
        rows.append({
            "year": year,
            "winner": winner["player"].iloc[0],
            "players_ranked": len(group),
            "predicted_rank": int(winner["predicted_rank"].iloc[0]),
        })
    return pd.DataFrame(rows)


def naive_goal_contribution_pick(frame: pd.DataFrame) -> pd.DataFrame:
    """Simple rule with no model: pick the player with the most goals + assists."""
    rows = []
    for year, group in frame.groupby("year"):
        winner = group[group["rank"] == 1]
        if winner.empty:
            continue
        ranks = group["goal_contributions"].rank(ascending=False, method="first")
        rows.append({"year": year, "rule_rank_of_winner": int(ranks[winner.index[0]])})
    return pd.DataFrame(rows)


def hit_rates(hits: pd.DataFrame, column: str) -> dict[str, float]:
    n = len(hits)
    return {
        "years": n,
        "first": int((hits[column] == 1).sum()),
        "top3": int((hits[column] <= 3).sum()),
        "first_rate": float((hits[column] == 1).mean()) if n else np.nan,
        "top3_rate": float((hits[column] <= 3).mean()) if n else np.nan,
    }


def residuals_by_position(frame: pd.DataFrame, model_name: str = "Ridge regression") -> pd.DataFrame:
    """Mean (actual - predicted) vote z-score by position, out of fold.

    Positive means the players got more of the vote than their league numbers
    predict, so the numbers under-rate them. Negative means they got less than
    the numbers predict.
    """
    oof = out_of_fold_predictions(frame, model_name=model_name, features=ROBUST_FEATURES, target=TARGET)
    oof = oof.join(frame[["position"]])
    oof["residual"] = oof["actual"] - oof["predicted"]
    summary = oof.groupby("position")["residual"].agg(["count", "mean", "std"])
    summary["std_error"] = summary["std"] / np.sqrt(summary["count"])
    return summary.drop(columns="std").round(3)


def run_summary(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave-one-year-out scores for the three starter models on this frame."""
    return evaluate_leave_one_year_out(frame, features=ROBUST_FEATURES, target=TARGET, models=make_models())


def add_trophies(frame: pd.DataFrame, path: Path = TROPHIES_PATH) -> pd.DataFrame:
    """Join the trophy flags onto the robustness frame by year and player."""
    trophies = pd.read_csv(path)
    cols = ["year", "player", "ucl_final"] + TROPHY_FLAGS + TROPHY_SCORE
    out = frame.merge(trophies[cols], on=["year", "player"], how="left")
    missing = out[TROPHY_FLAGS + TROPHY_SCORE].isna().any(axis=1).sum()
    if missing:
        print(f"{missing} rows have no trophy record")
    return out


def compare_feature_sets(
    frame: pd.DataFrame,
    feature_sets: dict[str, list[str]],
    model_name: str = "Ridge regression",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Leave-one-year-out comparison of several feature sets with one model.

    Returns (summary, winner_ranks). summary has MAE, R2 and how often the real
    winner is ranked first or in the top 3. winner_ranks has one row per year.
    """
    summary_rows, rank_tables = [], []
    for label, feats in feature_sets.items():
        scores, _ = evaluate_leave_one_year_out(frame, features=feats, target=TARGET)
        hits = winner_hits(frame, model_name, features=feats)
        rates = hit_rates(hits, "predicted_rank")
        summary_rows.append({
            "features": label,
            "MAE": scores.loc[model_name, "mae"],
            "R2": scores.loc[model_name, "r2"],
            "winner_first": rates["first"],
            "winner_top3": rates["top3"],
            "years": rates["years"],
        })
        rank_tables.append(hits.set_index(["year", "winner"])["predicted_rank"].rename(label))
    summary = pd.DataFrame(summary_rows).set_index("features")
    winner_ranks = pd.concat(rank_tables, axis=1).reset_index()
    return summary, winner_ranks


def add_creative_stats(frame: pd.DataFrame, path: Path = CREATIVE_PATH) -> pd.DataFrame:
    """Join the passing totals by year and player and add per-90 versions.

    The per-90 rate is missing when the player has under 450 league minutes,
    like the other per-90 columns.
    """
    creative = pd.read_csv(path)[["year", "player"] + CREATIVE_TOTALS]
    out = frame.merge(creative, on=["year", "player"], how="left")
    nineties = out["minutes"] / 90
    for col in CREATIVE_TOTALS:
        out[f"{col}_per_90"] = (out[col] / nineties).where(out["minutes"] >= MIN_MINUTES)
    return out


def creative_coverage(table: pd.DataFrame, creative: pd.DataFrame, min_share: float = MIN_COVERAGE) -> pd.DataFrame:
    """Share of each year's top-15 outfield players that have creative stats.

    ``table`` is the full league table (so players outside the Big-5 count as
    missing), ``creative`` is the creative stats file. Years under ``min_share``
    are flagged and left out of the creative model's evaluation.
    """
    outfield = table[(table["position"] != "Goalkeeper") & (table["year"] >= 2016)]
    have = outfield.merge(creative[["year", "player"] + CREATIVE_TOTALS], on=["year", "player"], how="left")
    have["has_creative"] = have[CREATIVE_TOTALS].notna().all(axis=1)
    out = have.groupby("year").agg(outfield_players=("player", "size"), with_creative=("has_creative", "sum"))
    out["share"] = out["with_creative"] / out["outfield_players"]
    out["flagged"] = out["share"] < min_share
    return out


def per_year_picks(frame: pd.DataFrame, feature_sets: dict[str, list[str]], model_name: str = "Ridge regression") -> pd.DataFrame:
    """Per year: real winner, each model's #1 pick, that pick's real vote rank and the winner's model rank.

    The real vote rank comes from the ``rank`` column (1 = winner).
    """
    parts = []
    for label, feats in feature_sets.items():
        oof = out_of_fold_predictions(frame, model_name=model_name, features=feats, target=TARGET)
        rows = []
        for year, group in oof.groupby("year"):
            pick = group[group["predicted_rank"] == 1].iloc[0]
            winner = group[group["rank"] == 1]
            rows.append({
                "year": year,
                "real_winner": winner["player"].iloc[0] if len(winner) else None,
                f"{label}: pick": pick["player"],
                f"{label}: pick real rank": int(pick["rank"]),
                f"{label}: winner rank": int(winner["predicted_rank"].iloc[0]) if len(winner) else None,
            })
        parts.append(pd.DataFrame(rows).set_index(["year", "real_winner"]))
    return pd.concat(parts, axis=1).reset_index()


def player_ranks(frame: pd.DataFrame, feature_sets: dict[str, list[str]], players: list[tuple[str, int]], model_name: str = "Ridge regression") -> pd.DataFrame:
    """Real vote rank and each model's rank for chosen (player, year) pairs."""
    table = None
    for label, feats in feature_sets.items():
        oof = out_of_fold_predictions(frame, model_name=model_name, features=feats, target=TARGET)
        oof = oof.set_index(["player", "year"])
        col = oof["predicted_rank"].rename(f"{label}: rank")
        table = oof[["rank"]].rename(columns={"rank": "real rank"}).join(col) if table is None else table.join(col)
    return table.reindex(players).reset_index()
