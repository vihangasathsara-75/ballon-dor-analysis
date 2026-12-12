"""Optional: fetch FBref league stats for the 2007-08 and 2008-09 seasons.

The worldfootballR files used by ``build_league_stats.py`` start at 2009-10, so
award years 2008 and 2009 need another source. This uses the ``soccerdata``
package to read the five big leagues' standard and shooting tables from FBref.

It is kept separate and optional because it is slow (soccerdata drives a real
browser and waits between requests, about 20 pages in total) and needs an extra
install::

    pip install soccerdata

The output goes to ``data/external/`` (gitignored, like the other third-party
data). If the file is missing, ``build_league_stats.py`` simply leaves 2008 and
2009 as NaN.

Example:
    python src/fetch_fbref_2008_2009.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import soccerdata as sd

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / "data" / "external" / "soccerdata_fbref_big5_0708_0809.csv"
LEAGUES = ["ENG-Premier League", "ESP-La Liga", "ITA-Serie A", "GER-Bundesliga", "FRA-Ligue 1"]
SEASONS = ["0708", "0809"]


def flatten(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame.columns = [
        "_".join(str(part) for part in col if part) if isinstance(col, tuple) else col
        for col in frame.columns
    ]
    return frame.reset_index()


def main() -> int:
    parts = []
    for season in SEASONS:
        fbref = sd.FBref(leagues=LEAGUES, seasons=season)
        standard = flatten(fbref.read_player_season_stats(stat_type="standard"))
        shooting = flatten(fbref.read_player_season_stats(stat_type="shooting"))
        keys = ["league", "season", "team", "player"]
        merged = standard.merge(
            shooting[keys + ["Standard_Sh", "Standard_SoT"]], on=keys, how="left"
        )
        parts.append(merged)
        print(season, merged.shape, flush=True)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(parts).to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
