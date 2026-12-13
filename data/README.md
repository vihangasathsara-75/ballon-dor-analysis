# Data

This folder holds the project's raw, sample, and processed datasets.

## Voting results: source of record

**France Football is the organiser and the primary source of record** for Ballon d'Or voting results. Official announcements are published on [francefootball.fr](https://www.francefootball.fr/) and, for recent editions, the official [Ballon d'Or](https://ballondor.com/) site. L'Équipe (same publisher group) also carries official ranking write-ups.

**Wikipedia is used only as a convenient structured copy** of those published rankings. The collection script (`src/collect_voting_data.py`) reads the English Wikipedia year pages, which cite France Football. Wikipedia text is licensed under [CC BY-SA](https://en.wikipedia.org/wiki/Wikipedia:Text_of_the_Creative_Commons_Attribution-ShareAlike_4.0_International_License); attribution is given through the `source_url` column on each row.

The 2020 Ballon d'Or was **not awarded** because of the COVID-19 pandemic, so that year is omitted.

## Files in `data/raw`

- `ballon_dor_voting.csv` — men's Ballon d'Or nominees for 2016–2019 and 2021–2024 (30 players per year). Columns include `year`, `rank`, `player`, `nationality`, `club`, `points`, `position` (when the Wikipedia table provides it), `source_url`, and `source`. Rebuild it with `python src/collect_voting_data.py`.
- `ballon_dor_voting_extended.csv` — extra award years used only for the robustness check (notebook section 12): 2008, 2009, 2025 and 2026 (France Football points, 30 players each) and 2010–2015 (FIFA Ballon d'Or, top 23 listed). Build it with `python src/collect_voting_data.py --extended`. The main 2016–2024 file above is not touched.
- `fbref_player_ids.csv` — FBref player id for every top-15 finisher (looked up through Wikidata) and birth year. It is used to match stats rows by id instead of name, so same-name players are not mixed up.
- `podium_reference.csv` — top-three point totals that were actually read from official France Football or Ballon d'Or pages, plus a `status` of `verified` or `unverified`. If an official page could not be reached or did not publish points, the reference value is left blank. No official figure is invented.

## Extended years (2008–2015, 2025, 2026)

The extended file has a `voting_system` column because the vote is not the same in every year:

- **France Football (points)** — 2008, 2009, 2025, 2026. Same format as 2016–2024: a points total, `points` filled in.
- **FIFA Ballon d'Or (% of votes)** — 2010–2015, when the award was merged with the FIFA World Player of the Year. Only the share of the vote is published (`vote_share_pct`), and only for the top 23. `points` is empty. 2013 also has a raw `votes` count. The voters were national team captains, coaches and selected journalists, so the electorate is different from the other years.

Percentages and points can't be compared directly, so the robustness check only compares players **within the same year** (a within-year z-score of whichever score the year has). 2008 and 2009 come from the same Wikipedia table layout as the main years. The 2010–2015 pages split the ranking into a podium table and a table for ranks 4–23, which is why `parse_fifa_ranking` exists.

As with the main file, Wikipedia is only a structured copy. These extra years have **not** been checked against France Football or FIFA pages.

## League-only stats for the robustness check

`src/build_league_stats.py` builds `data/external/league_stats_2008_2026.csv` (gitignored, like the other third-party data) with one row per top-15 finisher in every award year (2008–2026, no 2020). It is **league only**, not all competitions, because FBref's domestic-league tables are the only source with the same definition in every year.

| Years | Source | Notes |
|---|---|---|
| 2010–2025 | [worldfootballR_data](https://github.com/JaseZiv/worldfootballR_data) release `fb_big5_advanced_season_stats` (FBref Big-5 leagues) | matched on the FBref player id in `raw/fbref_player_ids.csv`; a mid-season move inside the Big-5 is summed |
| 2026 | Kaggle `hubertsidorowicz/football-players-stats-2025-2026` (FBref Big-5, full season) | matched on name and club. The worldfootballR "2026" season is ignored: that release is from Sep 2025 so it only has a few matches |
| 2025, outside the Big-5 | Kaggle `siddhrajthakor/ballon-dor-2025-nominees-players-standard-stats` | only Gyökeres (Sporting); no shots |
| 2008–2009 | optional, `src/fetch_fbref_2008_2009.py` (soccerdata reading FBref) | 2007-08 and 2008-09 league seasons |

Things to know:

- **Season = the league season that ends in the award year**, the same convention as the main extract (award year 2016 = 2015-16).
- **Gaps are left as NaN**, with a `coverage` column saying where each row came from (`big5_league`, `kaggle_fbref_big5_league`, `kaggle_fbref_league`, `soccerdata_fbref_league` or `not_in_big5_files`). Players who played outside the covered leagues that season (Neymar at Santos, Messi at Inter Miami, Ajax players, ...) have no stats. Nothing is estimated.
- **Shots are NaN before 2016** because FBref did not record them before 2015-16. Shots on target are available much earlier.
- **Both Vitinhas exist in the source.** The ids file uses the Paris Saint-Germain player (FBref id `3b029691`), not the Genoa one.
- There is no win rate here. League results by player are not in these files and I did not scrape them.
- FBref data is Opta-based; check FBref's terms before redistributing it. That is why the table is built locally and not committed.

## Validation

`python src/validate_voting_data.py` compares the collected top-three points for each year with `podium_reference.csv`.

Results recorded on 23 November 2026 (Asia/Colombo):

- **2016** — verified against the official France Football complete ranking. Points match: Ronaldo 745, Messi 316, Griezmann 198.
- **2017** — verified against official France Football winner, second-place, and third-place articles. Points match: Ronaldo 946, Messi 670, Neymar 361.
- **2018** — unverified. The official France Football final ranking page lists the order (Modrić, Ronaldo, Griezmann) but does not publish point totals.
- **2019** — verified against the official France Football recap. Points match: Messi 686, van Dijk 679, Ronaldo 476.
- **2021** — unverified. The France Football winner URL was reachable but no longer had an article body; L'Équipe ranking articles returned HTTP 403.
- **2022** — unverified. The France Football winner URL was reachable but no longer had an article body.
- **2023** — unverified. The L'Équipe official ranking page returned HTTP 403; the official Ballon d'Or rankings page lists names but not points.
- **2024** — rechecked 23 November 2026. A 2026 official-site article about Harry Kane was withdrawn as a 2024 source (it is not the contemporaneous announcement). The proper official-family ranking with published points is L'Équipe's complete 2024 ranking article (8/12 November 2024), but that page returned HTTP 403 and could not be read. [ballondor.com 2024 rankings](https://ballondor.com/fr/all-rankings?year=2024) list the order of finish but not point totals. All three 2024 podium totals are therefore **unverified**.

Re-run the validator after refreshing the voting file. Any mismatch should be reported rather than silently corrected.

## Player performance data

The default analysis uses a **real compiled extract** of player-season statistics, narrowed to the **top 15 finishers in each award year** (2016–2019 and 2021–2024: 120 rows). Every one of those 120 rows is an exact `year` + player-name match to the voting table. The merged dataset is therefore all real (`is_synthetic` is False). Year-standardised voting columns (`points_share`, `points_year_z`, `points_year_minmax`) are computed on this top-15 set.

### Source and licensing

The extract is taken from the public project [kxnoun/ballondor-predictor](https://github.com/kxnoun/ballondor-predictor), file `data/final_combined_stats.csv` ([raw URL](https://raw.githubusercontent.com/kxnoun/ballondor-predictor/main/data/final_combined_stats.csv)).

That repository **states no license** and **does not name the original statistics source**. Column names and the `W-D-L` `Result` field resemble FBref (Opta), but that origin is not confirmed here. Treat the file as a third-party compilation, not as an official FBref or Transfermarkt dump.

### How the file is obtained

`src/download_performance_data.py` downloads the CSV at runtime, keeps only the analysis years, and writes `data/external/player_performance.csv`. That folder is gitignored; **do not commit the CSV**. `src/data_loading.py` uses this path by default and will run the download if the file is missing.

`Min` is parsed from a comma-thousands string into numeric minutes. `Result` (`W-D-L`) is parsed into `wins`, `draws`, and `losses`; appearances are the sum of those three.

### Missing metrics

Where a metric is clearly unavailable, placeholder zeros are treated as missing (`NaN`), not as true zeros. In this extract, `xG`, `xAG`, `SCA`, and `GCA` are 0.0 for every top-15 player in **2016 and 2017**, so those four metrics are recoded to missing for those two years. From 2018 they have genuine variation and zeros are left as recorded (for example a goalkeeper with no expected goals).

The extract has no playing-position column, so positions in the merged table come only from the Wikipedia voting table; many top-15 rows therefore have `position` missing.

The extract does **not** lack `Sh`, `SoT`, `Int`, or `Tkl` in 2016–2017: those columns contain real-looking non-zero values for outfield players and are kept. Goalkeeper-only fields (`SoTA`, `GA`, `Saves`, `Save%`, `CS`) are populated for goalkeepers and are missing for outfield players, as expected.

`src/collect_player_performance.py` remains the planned collector for official FBref (Opta) tables. On 23 November 2026 those pages returned HTTP 403, so this project does not yet have a first-party official extract.

### SYNTHETIC sample (tests only)

The labelled SYNTHETIC sample is **no longer the default**. It is kept only so the pipeline can be tested without the download:

- `data/sample/synthetic_player_season_stats.csv` — 240 nominee rows. The filename, `data_label`, and `source` all say SYNTHETIC.
- Rebuild it with `python src/generate_sample_data.py` (fixed seed 42).
- Point the loader at it with `--performance-path` or `PERFORMANCE_PATH`. Do not mix these simulated figures into the voting file or present them as real statistics.

## Licensing note

Voting ranks and points originate with France Football. The structured tables in this repository were collected from Wikipedia and should be treated as a CC BY-SA reuse of that structured copy, with links back to the Wikipedia year pages and, where checked, to the official announcements used for validation.

The player-performance extract is downloaded from [kxnoun/ballondor-predictor](https://github.com/kxnoun/ballondor-predictor), which states no license. It is not committed in this repository.

## Trophies for the robustness check

`raw/trophies.csv` has one row per outfield top-15 player-season that is used in notebook section 12 (246 rows). It records which team trophies that player won in the award window, as 0/1 flags, plus a weighted `trophy_score`.

Columns: `league_title`, `domestic_cup`, `ucl_title`, `ucl_final` (reached the final, winners included), `europa_league`, `uefa_super_cup`, `club_world_cup`, `world_cup`, `continental_title` (Euros, Copa América or AFCON), `nations_league`, `international_title` (any of World Cup / continental), `treble`, `trophy_score`. `clubs` is the club (or clubs) the player played for in that league season, and `international_tournament` names the tournament when there is one.

**Award window.** Award year Y uses the club season (Y-1)–Y, the same as the league stats. International tournaments are counted in the award year whose voting happened after them:

- World Cup 2022 (December 2022) counts for the **2023** award, because the 2022 award was decided before it.
- Euro 2020 (played in 2021) and Copa América 2021 count for the **2021** award.
- AFCON 2021 (played January–February 2022) counts for the **2022** award.
- World Cup 2026 counts for the **2026** award.
- UEFA Super Cup and Club World Cup are counted for the award year of the season they belong to (for example the August 2025 Super Cup and the summer 2025 Club World Cup count for 2026 and 2025).

**Sources (Wikipedia).** Club titles and finals come from the "List of ..." pages: European Cup and Champions League finals, the champions lists for England, Spain, Italy, Germany, France and Portugal, the FA Cup, Copa del Rey, Coppa Italia, DFB-Pokal, Coupe de France and Taça de Portugal finals, Europa League finals, UEFA Super Cup matches and FIFA Club World Cup finals. International winners come from the lists of World Cup, European Championship, Copa América and Africa Cup of Nations finals, and the Nations League finals list. Squad membership was checked on the Wikipedia squads pages of each tournament (for example `2010 FIFA World Cup squads`, `UEFA Euro 2024 squads`, `2021 Copa América squads`, `2025 UEFA Nations League Finals squads`). The 2022 Finalissima was won by Argentina, but no Argentine player is in the 2022 top 15 used here, so it changes nothing. The 2026 Finalissima was cancelled.

**trophy_score weights.** The tiers are **our own choice**, not something from the data:

| Trophy | Weight |
| --- | --- |
| World Cup win | 5 |
| Treble (league + Champions League + domestic cup in the same season) | 5 in total, replacing the three separate parts (2 + 3 + 1 = 6) |
| Champions League | 3 |
| Euros / Copa América / AFCON | 3 |
| Top-flight league title | 2 |
| Minor trophies: Europa League, Nations League, domestic cup, UEFA Super Cup, Club World Cup | 1 each |

Choices I made that are worth knowing:

- Each minor trophy counts 1, so two minor trophies give 2.
- A treble replaces league, Champions League and domestic cup only. Other trophies in the same season (Super Cup, Club World Cup) are still added.
- Reaching the Champions League final without winning it is recorded in `ucl_final` but gets no points.
- Sporting CP's Portuguese league title (Gyökeres, 2025) is counted as a top-flight league title (2), although Portugal is not one of the five big leagues.
- Finalissima, domestic Super Cups and the Conference League are not counted. No player in this table won them, except the 2022 Finalissima case above.
- League and cup titles are credited if the player played for the winning club at some point in that league season. For a mid-season move this can be generous: Kvaratskhelia (Napoli then PSG, 2025) gets the Serie A title that Napoli won, and also PSG's trophies.
- Suárez (2011) is recorded with Liverpool only, so Ajax's 2010-11 Dutch title is not counted for him.

Every row could be checked, so there are no NaN values in this file. Players with no league stats are not in it, because they are not used in section 12 either.

## Creative stats for 2016–2026

`external/creative_stats_2016_2026.csv` (gitignored, rebuilt with `python src/build_creative_stats.py`) has the FBref league passing numbers for the top 15 of each award year from 2016. It is used in the creative-stats subsection of notebook section 12. The 2008–2015 years are not part of it.

**Source.** The `big5_player_passing.rds` file of the worldfootballR_data release `fb_big5_advanced_season_stats` (FBref, Big-5 leagues, season-end year 2018 onwards). Players are matched on the FBref player id, a mid-season move is summed over the clubs, and the same season mapping is used as in the league table (award year Y = season (Y-1)–Y).

Columns: `key_passes` (KP), `xag`, `prog_passes`, `passes_final_third` (Final_Third) and `passes_penalty_area` (PPA). The per-90 versions are made in `src/robustness.py` from the league minutes and are missing under 450 minutes, like the other per-90 rates.

- `xag` is `xA` for 2017-18 to 2021-22 and `xAG` from 2022-23 (FBref renamed it). `prog_passes` is `Prog` up to 2021-22 and `PrgP` from 2022-23. The names changed together with the data provider, and in 2022-23 the two xA versions are not identical (correlation 0.95, `xA` is a bit higher on average), so the notebook also checks a model with only key passes, final-third passes and penalty-area passes, which kept the same name and meaning throughout.
- **Shot-creating actions are not used.** The release only has a team-level `gca` table, and the compiled extract used for the main model has SCA only for all competitions and only up to 2024, so mixing it in would change the scope.
- Players outside the Big-5 leagues (for example Ajax in 2018-19 and Sporting in 2024-25) stay `NaN`, with `coverage = "not_in_big5_files"`. Nothing is estimated.

**Coverage and the 60% rule.** For each award year the notebook computes the share of top-15 outfield players with creative stats. A year under 60% is flagged and left out of the evaluation of the creative model (it is still listed in the coverage table):

| Year | Share with creative stats | Flagged |
| --- | --- | --- |
| 2016, 2017 | 0% (no FBref advanced data before 2017-18) | yes |
| 2018 | 14 of 14 | no |
| 2019 | 12 of 14 (86%; De Jong and De Ligt were at Ajax) | no |
| 2021 | 14 of 14 | no |
| 2022 | 13 of 14 | no |
| 2023 | 13 of 13 | no |
| 2024 | 15 of 15 | no |
| 2025 | 13 of 14 (Gyökeres at Sporting) | no |
| 2026 | 0% (the release's 2025-26 season is only a few matches long; the Kaggle 2025-26 file has no passing columns) | yes |

Goalkeepers are excluded from these shares, as in the rest of section 12. The 60% limit is our own choice. Both models in the comparison use exactly the same rows (players with creative stats in the unflagged years).
