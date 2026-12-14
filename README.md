# Ballon d'Or Voting Analysis

## Overview

This project investigates the relationship between player performance, team achievements, and Ballon d'Or voting outcomes.

The goal is to explore which measurable factors are associated with Ballon d'Or voting results and to investigate whether historical voting outcomes can be modelled using player and team performance data.

## Research Question

What measurable individual and team-performance factors are associated with Ballon d'Or voting outcomes?

## Objectives

- Collect and combine historical Ballon d'Or voting and player performance data.
- Clean and prepare the data for analysis.
- Explore patterns and relationships between player performance and voting outcomes.
- Identify factors associated with higher Ballon d'Or voting points.
- Develop machine learning models to investigate whether voting outcomes can be predicted.
- Evaluate and interpret the results.

## Technologies

- Python
- Pandas
- NumPy
- Matplotlib
- Seaborn
- Scikit-learn
- Jupyter Notebook
- Git
- GitHub

## Project Status

Complete. The notebook has been run with its outputs saved, and section 11 records the conclusions.

## Setup

From the repository root, create a virtual environment and install the packages in `requirements.txt`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate with `.venv\Scripts\activate`.

## Usage

Run all commands from the repository root.

The analysis notebook is `notebooks/01_ballon_dor_analysis.ipynb`. It loads the voting table, downloads the performance extract if needed, and runs the exploratory analysis and starter models:

```bash
jupyter notebook notebooks/01_ballon_dor_analysis.ipynb
```

To reprint the leave-one-year-out model scores from the command line:

```bash
python -m src.modeling
```

Useful supporting commands:

```bash
# Download the compiled performance extract (also happens automatically on first load)
python src/download_performance_data.py

# Rebuild or check the voting table
python src/collect_voting_data.py
python src/validate_voting_data.py
```

The labelled SYNTHETIC sample in `data/sample/` is for pipeline tests only. Do not present it as real statistics. Point the loader at it with `--performance-path` or `PERFORMANCE_PATH` if you need that test path.

## Data sources

More detail, including validation notes, lives in [`data/README.md`](data/README.md).

- **Voting points and ranks.** France Football is the organiser and the source of record. The tables in `data/raw/ballon_dor_voting.csv` are a structured copy collected from the English Wikipedia year pages, which cite France Football. Wikipedia text is licensed under [CC BY-SA](https://en.wikipedia.org/wiki/Wikipedia:Text_of_the_Creative_Commons_Attribution-ShareAlike_4.0_International_License). The 2020 Ballon d'Or was not awarded and is omitted.
- **Season performance.** The default analysis uses a compiled extract of top-15 player-season statistics from [kxnoun/ballondor-predictor](https://github.com/kxnoun/ballondor-predictor) (`data/final_combined_stats.csv`). That repository states no license and does not name its original statistics source. The file is downloaded at runtime into `data/external/` and is not committed.

The merged analysis set is the top 15 finishers in each award year from 2016 to 2019 and 2021 to 2024: 120 rows, all real (`is_synthetic` is False).

## Results

Starter models predict `points_z_in_year` (voting points standardised within each award year, so the 2024 points scale does not dominate the error). Inputs are season performance only; vote-derived columns are left out. Evaluation is leave-one-year-out on the 120-row set.

Pooled out-of-fold scores:

| Model            | MAE  | R²    |
| ---------------- | ---- | ----- |
| Mean baseline    | 0.733 | 0.000 |
| Ridge regression | 0.689 | 0.125 |
| Random forest    | 0.702 | 0.055 |

Attacking volume is the clearest signal: `shots_per_90` and `goal_contributions` lead both models (leave-one-year-out mean ridge coefficients 0.34 and 0.27; random-forest importances 0.20 and 0.18). Ridge placed the actual winner first in 4 of 8 held-out years and in the top 3 in 5 of 8; the forest did so in 2 and 4 of 8. Errors were largest when 2024 was held out (forest MAE 0.868, worse than the baseline 0.746).

Season stats alone therefore explain only a small share of the vote. Typical misses are midfielders and defenders who finish at the top, and high-scoring forwards the models overrate. The sample is small (eight years), the award is a journalists' vote, and trophies and international tournaments are not in the table. Treat these scores as rough. The notebook contains the full interpretation and limitations, and section 11 summarises the conclusions.

**A limitation we found in the 2008–2026 check.** League-only stats cannot see team trophies. In the league-only ridge ranking, Messi is 2nd in 2011 and 2015, behind Ronaldo, because Ronaldo had more league goals and shots on target: in 2010-11 Messi had 31 goals and 19 assists and Ronaldo 40 goals and 9 assists; in 2014-15 Messi had 43 goals and 18 assists and Ronaldo 48 goals and 16 assists. Both Messi wins came with Barcelona winning the Champions League (Messi was top scorer), and 2014-15 was the treble. When trophies are added (see the end of the robustness check section below), Messi moves to 1st in both years.

## Robustness check over 2008–2026

The results above only cover 2016–2024. To see whether they depend on those years, notebook section 12 repeats the leave-one-year-out comparison on 18 award years (2008–2026, no 2020; 246 outfield player-seasons) using **league-only** FBref numbers, which are defined the same way in every year: goals, assists, goal contributions, shots on target per 90 and minutes. Shots and win rate are left out because they are not available for every year. The main 2016–2024 model above is unchanged.

| Data (league-only features) | Ridge R² | Random forest R² | Mean baseline MAE | Ridge MAE |
| --- | --- | --- | --- | --- |
| All years 2008–2026 | 0.161 | 0.129 | 0.765 | 0.702 |
| 2008–2015 only | 0.362 | 0.467 | 0.735 | 0.606 |
| 2016–2024 only | 0.029 | 0.002 | 0.778 | 0.738 |

- Attacking output is weakly linked to the vote in every period, and weakest in 2016–2024. It is stronger in 2008–2015, but those are only 8 years and a different voting system (FIFA, vote percentages).
- Over the 18 years where the winner has league stats, ridge ranks the real winner first in 8 (44%) and in the top 3 in 13 (72%); the forest manages 5 and 12. A no-model rule (most goals plus assists) gets 8 and 14.
- Midfielders get slightly more of the vote than their numbers predict (+0.09 on the z-score scale, standard error 0.09), but that is within noise, so the "midfielders are under-rewarded" idea is only weakly supported.

The extra years, how the league table is built, the voting-system differences and every gap are described in [`data/README.md`](data/README.md). To rebuild: `python src/collect_voting_data.py --extended`, then `python src/build_league_stats.py` (the optional 2008–2009 league seasons need `pip install soccerdata` and `python src/fetch_fbref_2008_2009.py`). The project is tested on Python 3.13.5 (see `.python-version`).

**Trophies.** The robustness check was repeated with team trophies added (`data/raw/trophies.csv`). The tier weights of `trophy_score` (World Cup 5, treble 5, Champions League 3, Euros / Copa América / AFCON 3, league title 2, minor trophies 1) are our own choice. Ridge, leave-one-year-out over 18 award years:

| Features | MAE | R² | Winner ranked 1st | Winner in top 3 |
| --- | --- | --- | --- | --- |
| League only | 0.702 | 0.161 | 8 of 18 | 13 of 18 |
| League + trophy_score | 0.638 | 0.290 | 11 of 18 | 16 of 18 |
| League + separate trophy flags | 0.625 | 0.361 | 10 of 18 | 15 of 18 |

Trophies help: Messi moves from 2nd to 1st in 2011 and 2015, and Rodri (2024) from 11th to 4th. Modrić (2018) stays low (13th with `trophy_score`, 7th with separate flags), so trophies do not explain his win by themselves. The fit is still modest, and the notebook subsection in section 12 has the per-year table.

**Creative stats for 2016–2026.** The models above reward finishing and shots, so playmakers such as Modrić, De Bruyne and Rodri are under-rated (in 2009 the league-only model even picked Henry and Eto'o over Messi). I left 2008–2015 as the older-era result and added FBref league passing stats (key passes, expected assists, progressive passes, passes into the final third and the penalty area, plus per-90 versions) for 2016–2026. FBref has no advanced data before 2017-18 and the bulk files only have a few matches of 2025-26, so 2016, 2017 and 2026 have 0% coverage and fall under the 60% rule; they are listed in the coverage table in the notebook and left out of the evaluation. Shot-creating actions are not in the bulk files, so they are missing. Over the 7 remaining years (94 player-seasons, ridge, leave-one-year-out):

| Features | MAE | R² | Winner ranked 1st | Winner in top 3 |
| --- | --- | --- | --- | --- |
| League + trophy_score | 0.690 | 0.183 | 4 of 7 | 6 of 7 |
| League + trophy_score + creative | 0.650 | 0.253 | 5 of 7 | 6 of 7 |

Rodri (2024) goes from 2nd to 1st, Modrić (2018) from 13th to 9th and De Bruyne gains 2 to 4 places in four of his five seasons. Across all midfielders the creative stats gain 1.5 places on average, while forwards lose 0.6. The random forest does not improve (R² 0.179 to 0.094), and 2025 gets worse (Vitinha becomes the pick ahead of Dembélé), so with seven years this is only a small supporting result. The notebook has the per-year table.

**Bug fix (Kaká 2009).** In the 2009 row, Kaká of Milan had been merged with the Hertha BSC defender also called Kaká (born 1981), because the name lookup allowed birth years one year apart. The builder now keeps only the exact birth year when two different birth years are left, so the row uses only Milan's 2008-09 Serie A stats (31 matches, 2,558 minutes instead of 43 matches and 3,471 minutes; goals 16 and assists 9 are unchanged). This changes a few robustness numbers slightly. League-only ridge over 2008–2026: MAE 0.702 to 0.703, R² 0.161 to 0.160, winner in the top 3 in 14 of 18 years instead of 13 (Ronaldo 2016 moves from 4th to 3rd). The random forest ranks the winner first in 6 of 18 years instead of 5. The trophy results for ridge and the creative-stats results are unchanged, and 2009 itself is unchanged (Messi 2nd league-only, 3rd with `trophy_score`). The `voting_position` column of the league table, which held the player's position and not the finishing place, is now called `player_position`.

## Next steps

Useful follow-ups are to add trophy and major-tournament indicators, try a smaller feature set that drops redundant totals and rates, and sit a top-3 or winner classifier alongside the z-score regression. If a reliable shortlist or full voting-share file becomes available, the analysis should move beyond the top 15.

## Repository layout

```
├── README.md
├── LICENSE
├── requirements.txt
├── data/
│   ├── README.md
│   ├── raw/                 # voting table and podium reference
│   ├── sample/              # SYNTHETIC performance sample (tests only)
│   ├── external/            # downloaded extract (gitignored)
│   └── processed/           # generated tables (gitignored)
├── notebooks/
│   └── 01_ballon_dor_analysis.ipynb
└── src/                     # collection, loading, features, and models
```

## License

The code and documentation in this repository are released under the MIT License. See [LICENSE](LICENSE).

That license does not cover the third-party data:

- Voting tables collected from Wikipedia should be treated as a CC BY-SA reuse of that structured copy. France Football remains the source of record for the results.
- The player-performance extract comes from [kxnoun/ballondor-predictor](https://github.com/kxnoun/ballondor-predictor), which states no license. It is downloaded at runtime and is not committed here.

## Author

Vihanga Sathsara — [vihangasathsara-75](https://github.com/vihangasathsara-75)
