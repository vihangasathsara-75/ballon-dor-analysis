"""Build a league-only stats table for the top 15 of every award year.

Why league-only? The main analysis uses all-competition totals from a compiled
extract, but that extract has gaps before 2016 (no shots, many missing assists)
and nothing at all for 2025 and 2026. FBref's domestic-league tables are the one
source with the same definition in every year, so the robustness check in
notebook section 12 uses those instead.

Sources (downloaded at run time, not committed; see data/README.md):

* worldfootballR_data release ``fb_big5_advanced_season_stats`` (FBref Big-5
  leagues, season ending 2010 to 2026): standard + shooting tables.
  That release was last updated in September 2025, so its "2026" season is only
  a few matches long. It is ignored; award year 2026 comes from the Kaggle file below.
* Kaggle ``hubertsidorowicz/football-players-stats-2025-2026`` (FBref Big-5 league
  stats, full 2025-26 season) for award year 2026, matched on name and club.
* Kaggle ``siddhrajthakor/ballon-dor-2025-nominees-players-standard-stats`` (FBref
  league stats for the 2025 nominees) only to fill 2025 players outside the Big-5
  (Gyökeres at Sporting). It has no shots columns.
* Optional: ``data/external/soccerdata_fbref_big5_0708_0809.csv``, made by
  ``src/fetch_fbref_2008_2009.py`` for the 2007-08 and 2008-09 league seasons
  (award years 2008 and 2009).

Rules:

* A season's stats are matched on the FBref player id (``data/raw/fbref_player_ids.csv``)
  so that two players with the same name (e.g. the two Vitinhas) cannot be mixed up.
* If a player moved club inside the Big-5 leagues, the rows are summed.
* Players who played outside the Big-5 that season (MLS, Portugal, Brazil...)
  stay as NaN with ``coverage = "not_in_big5_files"``. Nothing is estimated or imputed.
* Shots are only recorded by FBref from 2015-16, so ``shots`` is NaN before that.

Example:
    python src/build_league_stats.py
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pyreadr
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.preprocessing import fold_key  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "data" / "external" / "worldfootballR"
OUTPUT_PATH = REPO_ROOT / "data" / "external" / "league_stats_2008_2026.csv"
SOCCERDATA_PATH = REPO_ROOT / "data" / "external" / "soccerdata_fbref_big5_0708_0809.csv"
IDS_PATH = REPO_ROOT / "data" / "raw" / "fbref_player_ids.csv"
BASE_URL = "https://github.com/JaseZiv/worldfootballR_data/releases/download/fb_big5_advanced_season_stats/"
FILES = {"standard": "big5_player_standard.rds", "shooting": "big5_player_shooting.rds"}
POSITION_NAMES = {"FW": "Forward", "MF": "Midfielder", "DF": "Defender", "GK": "Goalkeeper"}
KAGGLE_URL = "https://www.kaggle.com/api/v1/datasets/download/"
KAGGLE_2026 = ("hubertsidorowicz/football-players-stats-2025-2026", "players_data-2025_2026.csv")
KAGGLE_2025 = (
    "siddhrajthakor/ballon-dor-2025-nominees-players-standard-stats",
    "ballondor_2025_nominees_dataset.csv",
)
NAME_ALIASES = {"Fabián Ruiz": "Fabián Ruiz Peña"}  # name used by FBref in 2025-26
TOP_N = 15


def download_rds(name: str) -> pd.DataFrame:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / name
    if not path.exists():
        print(f"Downloading {name} …", flush=True)
        response = requests.get(BASE_URL + name, timeout=120)
        response.raise_for_status()
        path.write_bytes(response.content)
    return pyreadr.read_r(str(path))[None]


def download_kaggle(dataset: str, filename: str) -> pd.DataFrame:
    """Download a public Kaggle dataset (no login needed) and cache the one CSV."""
    path = CACHE_DIR.parent / "kaggle" / filename
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {dataset} …", flush=True)
        response = requests.get(KAGGLE_URL + dataset, timeout=120)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            path.write_bytes(archive.read(filename))
    return pd.read_csv(path)


def normalise_name_source(frame: pd.DataFrame, minutes: str, matches: str, shots: str | None,
                          sot: str | None, comp: str | None) -> pd.DataFrame:
    """Rename a name-keyed FBref copy to the column names used in this module."""
    out = pd.DataFrame({
        "key": frame["Player"].map(fold_key),
        "squad_key": frame["Squad"].map(fold_key),
        "league_matches": frame[matches], "minutes": frame[minutes],
        "goals": frame["Gls"], "assists": frame["Ast"],
        "shots": frame[shots] if shots else pd.NA,
        "shots_on_target": frame[sot] if sot else pd.NA,
        "pos": frame["Pos"], "league": frame[comp] if comp else "",
        "born": pd.to_numeric(frame["Born"], errors="coerce"),
        "league_clubs": frame["Squad"],
    })
    return out


def load_big5() -> pd.DataFrame:
    standard = download_rds(FILES["standard"])
    shooting = download_rds(FILES["shooting"])
    standard["fbref_id"] = standard["Url"].str.extract(r"/players/([0-9a-f]{8})/")
    shooting["fbref_id"] = shooting["Url"].str.extract(r"/players/([0-9a-f]{8})/")
    keys = ["Season_End_Year", "Squad", "Comp", "fbref_id"]
    merged = standard.merge(
        shooting[keys + ["Sh_Standard", "SoT_Standard"]], on=keys, how="left"
    )
    merged["year"] = merged["Season_End_Year"].astype(int)
    return merged[merged["year"] <= 2025]


def load_top15() -> pd.DataFrame:
    main = pd.read_csv(REPO_ROOT / "data" / "raw" / "ballon_dor_voting.csv")
    extra = pd.read_csv(REPO_ROOT / "data" / "raw" / "ballon_dor_voting_extended.csv")
    both = pd.concat([main, extra], ignore_index=True)
    top = both[both["rank"] <= TOP_N].copy()
    ids = pd.read_csv(IDS_PATH)[["player", "fbref_id", "born_year"]]
    top = top.merge(ids, on="player", how="left")
    if top["fbref_id"].isna().any():
        missing = top.loc[top["fbref_id"].isna(), "player"].unique()
        raise RuntimeError(f"No FBref id for: {list(missing)}")
    top["voting_system"] = top["voting_system"].fillna("France Football (points)")
    return top.sort_values(["year", "rank"]).reset_index(drop=True)


def summarise_big5(rows: pd.DataFrame) -> pd.Series:
    """Combine a player's rows for one season (a mid-season move gives two rows)."""
    pos = rows["Pos"].dropna().iloc[0].split(",")[0] if rows["Pos"].notna().any() else None
    return pd.Series({
        "league_matches": rows["MP_Playing"].sum(min_count=1),
        "minutes": rows["Min_Playing"].sum(min_count=1),
        "goals": rows["Gls"].sum(min_count=1),
        "assists": rows["Ast"].sum(min_count=1),
        "shots": rows["Sh_Standard"].sum(min_count=1),
        "shots_on_target": rows["SoT_Standard"].sum(min_count=1),
        "fbref_position": POSITION_NAMES.get(pos),
        "league": " / ".join(sorted(rows["Comp"].dropna().unique())),
        "league_clubs": " / ".join(rows["Squad"].dropna().unique()),
    })


def lookup_by_name(
    frame: pd.DataFrame, player: str, club: str | None, born_year: float | None = None
) -> pd.Series | None:
    """Find a player in a name-keyed source.

    Same-name players are told apart by birth year first (when the source has it)
    and then by club. If it is still ambiguous the result is empty, not a guess.
    """
    rows = frame[frame["key"] == fold_key(NAME_ALIASES.get(player, player))]
    if born_year is not None and pd.notna(born_year) and rows["born"].notna().any():
        # +/-1 year, because sources sometimes disagree on the birth year by one.
        # If that still leaves two different birth years, they are different players
        # (e.g. Kaká of Milan, born 1982, and the Hertha BSC defender Kaká, born 1981),
        # so keep only the exact birth year.
        near = rows[(rows["born"] - born_year).abs() <= 1]
        if near["born"].nunique() > 1:
            near = near[near["born"] == born_year]
        rows = near
    if len(rows) > 1 and club:
        club_key = fold_key(str(club).split(" / ")[-1])
        narrowed = rows[rows["squad_key"] == club_key]
        rows = narrowed if not narrowed.empty else rows
    if rows.empty or (rows["key"].nunique() > 1):
        return None
    if len(rows) > 1 and rows["squad_key"].nunique() > 1 and club:
        # still ambiguous (e.g. two different players with one name): leave empty
        if rows["squad_key"].eq(fold_key(str(club))).sum() != len(rows):
            return None
    first_pos = str(rows["pos"].dropna().iloc[0]).split(",")[0] if rows["pos"].notna().any() else None
    return pd.Series({
        "league_matches": rows["league_matches"].sum(min_count=1),
        "minutes": rows["minutes"].sum(min_count=1),
        "goals": rows["goals"].sum(min_count=1),
        "assists": rows["assists"].sum(min_count=1),
        "shots": pd.to_numeric(rows["shots"], errors="coerce").sum(min_count=1),
        "shots_on_target": pd.to_numeric(rows["shots_on_target"], errors="coerce").sum(min_count=1),
        "fbref_position": POSITION_NAMES.get(first_pos),
        "league": " / ".join(sorted(set(rows["league"].astype(str)))),
        "league_clubs": " / ".join(rows["league_clubs"].astype(str).unique()),
    })


def build() -> pd.DataFrame:
    big5 = load_big5()
    top = load_top15()
    by_name: dict[str, pd.DataFrame] = {}
    if SOCCERDATA_PATH.exists():
        sd = pd.read_csv(SOCCERDATA_PATH)
        sd = sd.rename(columns={"player": "Player", "team": "Squad"})
        by_name["soccerdata"] = normalise_name_source(
            sd.assign(Pos=sd["pos"], Born=sd["born"], Gls=sd["Performance_Gls"], Ast=sd["Performance_Ast"]), "Playing Time_Min", "Playing Time_MP",
            "Standard_Sh", "Standard_SoT", "league")
        by_name["soccerdata"]["season"] = sd["season"].values
    kaggle_2026 = download_kaggle(*KAGGLE_2026)
    by_name["kaggle_2026"] = normalise_name_source(kaggle_2026, "Min", "MP", "Sh", "SoT", "Comp")
    kaggle_2025 = download_kaggle(*KAGGLE_2025)
    by_name["kaggle_2025"] = normalise_name_source(kaggle_2025, "Min", "MP", None, None, "League")

    records = []
    for row in top.itertuples():
        rows = big5[(big5["fbref_id"] == row.fbref_id) & (big5["year"] == row.year)]
        stats, coverage = None, "not_in_big5_files"
        if not rows.empty:
            stats, coverage = summarise_big5(rows), "big5_league"
        elif row.year in (2008, 2009) and "soccerdata" in by_name:
            frame = by_name["soccerdata"]
            frame = frame[frame["season"] == {2008: 708, 2009: 809}[row.year]]
            stats = lookup_by_name(frame, row.player, None, row.born_year)
            coverage = "soccerdata_fbref_league" if stats is not None else coverage
        elif row.year == 2026:
            stats = lookup_by_name(by_name["kaggle_2026"], row.player, row.club, row.born_year)
            coverage = "kaggle_fbref_big5_league" if stats is not None else coverage
        elif row.year == 2025:
            stats = lookup_by_name(by_name["kaggle_2025"], row.player, row.club, row.born_year)
            coverage = "kaggle_fbref_league" if stats is not None else coverage
        record = {
            "year": row.year, "rank": row.rank, "player": row.player,
            "club": row.club, "voting_system": row.voting_system,
            "points": row.points, "vote_share_pct": row.vote_share_pct,
            "voting_position": row.position, "fbref_id": row.fbref_id,
            "coverage": coverage,
        }
        if stats is not None:
            record.update(stats.to_dict())
        records.append(record)

    table = pd.DataFrame(records)
    table["position"] = table["fbref_position"].fillna(table["voting_position"])
    table["position"] = table["position"].fillna("Unknown")
    return table


def main() -> int:
    table = build()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {len(table)} rows to {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(table.groupby("year")["coverage"].value_counts().unstack(fill_value=0).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
