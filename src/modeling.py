"""Starter models for predicting Ballon d'Or voting outcomes.

The target defaults to ``points_z_in_year`` (points standardised within each award
year), because raw points are not comparable across editions: the 2024 vote gave out
far more points in total than earlier years.

Evaluation uses leave-one-year-out cross-validation. Each award year is held out in
turn, so a model never sees other players from the same vote it is scored on.
With only 8 years x 15 players, treat every score here as rough.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

# Season performance only. Anything derived from votes (points, rank, shares,
# is_winner, is_top3) is excluded to avoid leaking the answer into the inputs.
DEFAULT_FEATURES: list[str] = [
    "goals",
    "assists",
    "goal_contributions",
    "goals_per_90",
    "assists_per_90",
    "goal_contributions_per_90",
    "shots_on_target_per_90",
    "shots_per_90",
    "xg_plus_xag_per_90",
    "minutes",
    "appearances",
    "win_rate",
    "is_goalkeeper",
]

DEFAULT_TARGET = "points_z_in_year"
RANDOM_STATE = 42


def make_models(random_state: int = RANDOM_STATE) -> dict[str, Pipeline]:
    """Return the three starter models, each with median imputation built in."""
    return {
        "Mean baseline": make_pipeline(SimpleImputer(strategy="median"), DummyRegressor()),
        "Ridge regression": make_pipeline(
            SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=1.0)
        ),
        "Random forest": make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestRegressor(
                n_estimators=500, min_samples_leaf=3, random_state=random_state, n_jobs=-1
            ),
        ),
    }


def prepare_xy(
    frame: pd.DataFrame,
    features: list[str] | None = None,
    target: str = DEFAULT_TARGET,
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Return (X, y, groups) with numeric features, dropping rows with no target."""
    features = [c for c in (features or DEFAULT_FEATURES) if c in frame.columns]
    data = frame.dropna(subset=[target])
    X = data[features].astype(float)
    # Columns that are entirely empty would break the imputer; drop them.
    X = X.loc[:, X.notna().any()]
    return X, data[target].astype(float), data["year"]


def evaluate_leave_one_year_out(
    frame: pd.DataFrame,
    features: list[str] | None = None,
    target: str = DEFAULT_TARGET,
    models: dict[str, Pipeline] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Score each model with leave-one-year-out CV.

    Returns ``(summary, per_year)``. ``summary`` has pooled MAE and R² over all
    out-of-fold predictions; ``per_year`` has the MAE for each held-out year.
    """
    X, y, groups = prepare_xy(frame, features, target)
    models = models or make_models()
    summary_rows, per_year_rows = [], []

    for name, model in models.items():
        preds = pd.Series(np.nan, index=y.index)
        for train_idx, test_idx in LeaveOneGroupOut().split(X, y, groups):
            model.fit(X.iloc[train_idx], y.iloc[train_idx])
            preds.iloc[test_idx] = model.predict(X.iloc[test_idx])
            year = int(groups.iloc[test_idx].iloc[0])
            per_year_rows.append({
                "model": name,
                "held_out_year": year,
                "mae": mean_absolute_error(y.iloc[test_idx], preds.iloc[test_idx]),
            })
        summary_rows.append({
            "model": name,
            "mae": mean_absolute_error(y, preds),
            "r2": r2_score(y, preds),
            "n_rows": len(y),
            "n_features": X.shape[1],
        })

    summary = pd.DataFrame(summary_rows).set_index("model")
    per_year = pd.DataFrame(per_year_rows).pivot(index="held_out_year", columns="model", values="mae")
    return summary, per_year


def out_of_fold_predictions(
    frame: pd.DataFrame,
    model_name: str = "Random forest",
    features: list[str] | None = None,
    target: str = DEFAULT_TARGET,
) -> pd.DataFrame:
    """Leave-one-year-out predictions for one model, with player, year and actual rank."""
    X, y, groups = prepare_xy(frame, features, target)
    model = make_models()[model_name]
    preds = pd.Series(np.nan, index=y.index)
    for train_idx, test_idx in LeaveOneGroupOut().split(X, y, groups):
        model.fit(X.iloc[train_idx], y.iloc[train_idx])
        preds.iloc[test_idx] = model.predict(X.iloc[test_idx])
    out = frame.loc[y.index, ["year", "player", "rank"]].copy()
    out["actual"] = y
    out["predicted"] = preds
    out["predicted_rank"] = out.groupby("year")["predicted"].rank(ascending=False, method="first").astype(int)
    return out.sort_values(["year", "rank"])


def fold_feature_importances(
    frame: pd.DataFrame,
    features: list[str] | None = None,
    target: str = DEFAULT_TARGET,
) -> pd.DataFrame:
    """Average ridge coefficients and random-forest importances across LOYO folds.

    Importances come from the same leave-one-year-out splits used in
    ``evaluate_leave_one_year_out``, not from a single fit on all rows.
    Ridge coefficients are on the standardised feature scale, so their sizes
    are comparable. They can still flip sign when features are highly
    correlated (totals and per-90 rates move together).
    """
    X, y, groups = prepare_xy(frame, features, target)
    ridge_rows, forest_rows = [], []

    for train_idx, test_idx in LeaveOneGroupOut().split(X, y, groups):
        year = int(groups.iloc[test_idx].iloc[0])
        models = make_models()

        ridge = models["Ridge regression"]
        ridge.fit(X.iloc[train_idx], y.iloc[train_idx])
        ridge_rows.append(pd.Series(
            ridge.named_steps["ridge"].coef_, index=X.columns, name=year,
        ))

        forest = models["Random forest"]
        forest.fit(X.iloc[train_idx], y.iloc[train_idx])
        forest_rows.append(pd.Series(
            forest.named_steps["randomforestregressor"].feature_importances_,
            index=X.columns,
            name=year,
        ))

    ridge = pd.concat(ridge_rows, axis=1)
    forest = pd.concat(forest_rows, axis=1)
    out = pd.DataFrame({
        "ridge_coef_mean": ridge.mean(axis=1),
        "ridge_coef_std": ridge.std(axis=1),
        "rf_importance_mean": forest.mean(axis=1),
        "rf_importance_std": forest.std(axis=1),
    })
    return out.sort_values("rf_importance_mean", ascending=False)


def main() -> None:
    from src.features import add_year_standardised_points, build_feature_table

    features = add_year_standardised_points(build_feature_table())
    summary, per_year = evaluate_leave_one_year_out(features)
    print(summary.round(3))
    print()
    print(per_year.round(3))


if __name__ == "__main__":
    main()
