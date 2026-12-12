"""Reusable plotting helpers for the Ballon d'Or analysis.

Every helper takes the feature table from ``features.build_feature_table``
and returns a matplotlib Figure, so notebooks can display it and scripts
can save it. Plots built from synthetic rows get a visible label.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

# Use the non-interactive Agg backend for scripts, but leave a notebook's inline
# backend alone, otherwise later plt.show() calls draw nothing in the notebook.
try:
    from IPython import get_ipython

    _shell = get_ipython()
except ImportError:
    _shell = None
if _shell is None or _shell.__class__.__name__ != "ZMQInteractiveShell":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIGURE_DIR = REPO_ROOT / "figures"

sns.set_theme(style="whitegrid", context="notebook")


def _synthetic_note(ax: plt.Axes, frame: pd.DataFrame) -> None:
    if "is_synthetic" in frame.columns and bool(frame["is_synthetic"].any()):
        ax.text(
            0.99,
            0.01,
            "Includes SYNTHETIC sample data",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=8,
            color="crimson",
        )


def plot_points_share_by_year(frame: pd.DataFrame, top_n: int = 5) -> plt.Figure:
    """Stacked view of how concentrated the vote was each year."""
    data = frame[frame["rank"] <= top_n].copy()
    pivot = data.pivot_table(index="year", columns="rank", values="points_share", aggfunc="sum")
    fig, ax = plt.subplots(figsize=(9, 5))
    pivot.plot(kind="bar", stacked=True, ax=ax, colormap="viridis", width=0.8)
    ax.set_title(f"Share of total points taken by the top {top_n} finishers")
    ax.set_xlabel("Award year")
    ax.set_ylabel("Share of points")
    ax.legend(title="Rank", bbox_to_anchor=(1.01, 1), loc="upper left")
    _synthetic_note(ax, data)
    fig.tight_layout()
    return fig


def plot_winner_margin(frame: pd.DataFrame) -> plt.Figure:
    """Points gap between first and second place each year."""
    top2 = frame[frame["rank"] <= 2].sort_values(["year", "rank"])
    margins = top2.groupby("year")["points"].agg(lambda s: s.iloc[0] - s.iloc[1] if len(s) == 2 else pd.NA)
    winners = top2[top2["rank"] == 1].set_index("year")["player"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(margins.index.astype(str), margins.values, color="goldenrod")
    for bar, year in zip(bars, margins.index):
        ax.annotate(
            winners.get(year, ""),
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            ha="center",
            va="bottom",
            fontsize=8,
            rotation=20,
        )
    ax.set_title("Winning margin over runner-up (points)")
    ax.set_xlabel("Award year")
    ax.set_ylabel("Points gap")
    _synthetic_note(ax, top2)
    fig.tight_layout()
    return fig


def plot_feature_vs_votes(
    frame: pd.DataFrame,
    feature: str = "goal_contributions",
    target: str = "points_share",
    label_top: int = 1,
) -> plt.Figure:
    """Scatter of a performance feature against vote share, coloured by year."""
    data = frame.dropna(subset=[feature, target])
    fig, ax = plt.subplots(figsize=(8, 5.5))
    sns.scatterplot(data=data, x=feature, y=target, hue="year", palette="tab10", s=60, ax=ax)
    for _, row in data[data["rank"] <= label_top].iterrows():
        ax.annotate(
            f"{row['player']} ({row['year']})",
            (row[feature], row[target]),
            fontsize=7,
            xytext=(4, 4),
            textcoords="offset points",
        )
    ax.set_title(f"{feature.replace('_', ' ').title()} vs {target.replace('_', ' ')}")
    ax.set_xlabel(feature.replace("_", " "))
    ax.set_ylabel(target.replace("_", " "))
    ax.legend(title="Year", bbox_to_anchor=(1.01, 1), loc="upper left")
    _synthetic_note(ax, data)
    fig.tight_layout()
    return fig


def plot_correlation_bars(correlations: pd.DataFrame, top: int = 12) -> plt.Figure:
    """Horizontal bars from ``features.feature_vote_correlations``."""
    data = correlations.head(top).iloc[::-1]
    colours = ["seagreen" if value >= 0 else "indianred" for value in data["spearman_rho"]]
    fig, ax = plt.subplots(figsize=(8, 0.4 * len(data) + 1.5))
    ax.barh(data["feature"], data["spearman_rho"], color=colours)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("Spearman correlation with vote share")
    ax.set_xlabel("rho")
    fig.tight_layout()
    return fig


def plot_feature_by_finish(frame: pd.DataFrame, feature: str = "win_rate") -> plt.Figure:
    """Box plot comparing winners, other podium places, and the rest of the top 15."""
    data = frame.dropna(subset=[feature]).copy()
    data["finish"] = pd.cut(data["rank"], bins=[0, 1, 3, 99], labels=["Winner", "2nd-3rd", "4th+"])
    fig, ax = plt.subplots(figsize=(7, 5))
    sns.boxplot(data=data, x="finish", y=feature, hue="finish", palette="Set2", legend=False, ax=ax)
    sns.stripplot(data=data, x="finish", y=feature, color="black", size=3, alpha=0.5, ax=ax)
    ax.set_title(f"{feature.replace('_', ' ').title()} by finishing position")
    ax.set_xlabel("")
    _synthetic_note(ax, data)
    fig.tight_layout()
    return fig


def save_figure(fig: plt.Figure, name: str, directory: Path = DEFAULT_FIGURE_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    try:
        from .features import build_feature_table, feature_vote_correlations
    except ImportError:
        from features import build_feature_table, feature_vote_correlations

    table = build_feature_table()
    figures = {
        "points_share_by_year": plot_points_share_by_year(table),
        "winner_margin": plot_winner_margin(table),
        "goal_contributions_vs_votes": plot_feature_vs_votes(table),
        "vote_correlations": plot_correlation_bars(feature_vote_correlations(table)),
        "win_rate_by_finish": plot_feature_by_finish(table),
    }
    for name, fig in figures.items():
        print(save_figure(fig, name))


if __name__ == "__main__":
    main()
