"""Build league creative stats (passing table) for the top 15 of every award year.

The league-only model in ``build_league_stats.py`` only sees goals, assists and
shots, so it under-rates playmakers. This adds the FBref passing numbers that
describe chance creation:

* key passes (``KP``)
* expected assists (``xA`` up to 2021-22, ``xAG`` from 2022-23; see data/README.md)
* progressive passes (``Prog`` up to 2021-22, ``PrgP`` from 2022-23)
* passes into the final third (``Final_Third``)
* passes into the penalty area (``PPA``)

Source: the worldfootballR_data release ``fb_big5_advanced_season_stats``,
file ``big5_player_passing.rds`` (FBref Big-5 league tables). Its first season is
2017-18, because FBref has no advanced data before that, so award years 2016 and
2017 stay NaN. The file's "2026" season was scraped in September 2025 and only
holds a few matches, so award year 2026 is NaN too.

Shot-creating actions are not here: the release only has a team-level gca table.

Rules (same as the league table): rows are matched on the FBref player id, a
mid-season move is summed over the clubs, and nothing is estimated. Players who
played outside the Big-5 leagues stay NaN.

Example:
    python src/build_creative_stats.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.build_league_stats import REPO_ROOT, download_rds, load_top15  # noqa: E402

OUTPUT_PATH = REPO_ROOT / "data" / "external" / "creative_stats_2016_2026.csv"
PASSING_FILE = "big5_player_passing.rds"
FIRST_PASSING_YEAR = 2018   # season 2017-18
LAST_FULL_YEAR = 2025       # the release's 2026 season is only a few matches long


def sum_or_nan(values: pd.Series) -> float:
    return values.sum(min_count=1)


def summarise_passing(rows: pd.DataFrame) -> pd.Series:
    """Combine one player's passing rows for a season (a move gives two rows)."""
    # xA was renamed xAG and Prog became PrgP, so take whichever name the season has.
    xag = sum_or_nan(rows["xAG"]) if rows["xAG"].notna().any() else sum_or_nan(rows["xA"])
    prog = sum_or_nan(rows["PrgP"]) if rows["PrgP"].notna().any() else sum_or_nan(rows["Prog"])
    return pd.Series({
        "passing_90s": sum_or_nan(rows["Mins_Per_90"]),
        "key_passes": sum_or_nan(rows["KP"]),
        "xag": xag,
        "xag_source": "xAG" if rows["xAG"].notna().any() else "xA",
        "prog_passes": prog,
        "passes_final_third": sum_or_nan(rows["Final_Third"]),
        "passes_penalty_area": sum_or_nan(rows["PPA"]),
    })


def build() -> pd.DataFrame:
    passing = download_rds(PASSING_FILE)
    passing["fbref_id"] = passing["Url"].str.extract(r"/players/([0-9a-f]{8})/")
    passing["year"] = passing["Season_End_Year"].astype(int)
    top = load_top15()

    records = []
    for row in top.itertuples():
        record = {"year": row.year, "rank": row.rank, "player": row.player, "fbref_id": row.fbref_id}
        if row.year < FIRST_PASSING_YEAR:
            record["coverage"] = "no_fbref_advanced_data"
        elif row.year > LAST_FULL_YEAR:
            record["coverage"] = "season_not_in_bulk_files"
        else:
            rows = passing[(passing["fbref_id"] == row.fbref_id) & (passing["year"] == row.year)]
            if rows.empty:
                record["coverage"] = "not_in_big5_files"
            else:
                record.update(summarise_passing(rows).to_dict())
                record["coverage"] = "big5_league"
        records.append(record)
    return pd.DataFrame(records)


def main() -> int:
    table = build()
    table = table[table["year"] >= 2016]
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {len(table)} rows to {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(table.groupby("year")["coverage"].value_counts().unstack(fill_value=0).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
