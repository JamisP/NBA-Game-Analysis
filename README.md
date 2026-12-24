# NBA Game Intelligence

NBA game prediction model and dashboard, the basketball counterpart of [NHL-Daily-Game-Analysis](https://github.com/JamisP/NHL-Daily-Game-Analysis) and [NFL-Game-Analysis](https://github.com/JamisP/NFL-Game-Analysis). It uses only free data: ESPN schedules and box scores from [sportsdataverse / hoopR](https://github.com/sportsdataverse/sportsdataverse-data/releases), per-game DraftKings lines and referee crews from [hoopR-nba-raw](https://github.com/sportsdataverse/hoopR-nba-raw), and ESPN's injury report and scoreboard odds for live games.

## Models
- **A: Traditional.** Margin-of-victory Elo, win % and last-10 margin.
- **B: Efficiency.** Opponent-adjusted offensive/defensive rating per 100 possessions and the four factors.
- **C: Players & availability.** Box-score + plus-minus player ratings, talent available, talent missing, rotation minutes lost, top-3 strength.
- **D: Context.** Rest, back-to-backs, 3-in-4, games in 7 days, travel, time zones, altitude, road-trip / homestand length.
- **E: Ensemble (main).** Every input above, regularised logistic regression.

Trained 2014-15 to 2021-22, regularisation chosen on 2022-23 and 2023-24, refit through 2023-24 and frozen. Holdout 2024-25 to Dec 16, 2026: 3,039 games, E 67.7% right. On the 1,461 games with a line, E Brier 0.2066 vs 0.2006 for the no-vig market (market clearly better). Historical absences are the ones that actually happened; live forecasts use the injury report.

## Run
The simplest way is the standalone refresh: `python refresh/run_daily.py` (see [refresh/README.md](refresh/README.md)). The older manual steps:
```
pip install -r requirements.txt
# first run downloads ~15 MB of season files plus per-game summaries
sh pipeline/daily_refresh.sh 2026-12-17,2026-12-18 "pull time label"
```
`daily_refresh.sh` expects `live/injuries_<date>.txt` (team nickname|player|status|note) and `live/odds_<date>.json` pulled from site.api.espn.com beforehand (the cloud workspace can't reach ESPN, so these are pulled through a browser). It rebuilds features (`features.py`, walk-forward, pregame only), trains/evaluates (`train.py`, `build_data.py`), writes `site/data.json` and appends to `locks/forecast_locks.csv`.

Pipeline scripts keep downloads and working files in `data/` inside the repo (set `NBA_DATA` or `NBA_WORK` to move them). `daily_refresh.sh` is the older Claude-workspace version and still uses `/mnt/project-files/nba`.

`locks/` holds timestamped pregame forecasts. They are never edited after tip-off.

## Dashboard (Beta layout, Dec 2026)
`site/index.html` is the Beta layout of the dashboard:
- **Today:** each game's win chance with the three things pushing the model hardest, a scorecard of forecasts locked before tip-off against the betting market, player scenarios (how the odds move if a listed player sits or plays), and a test of which factors really help.
- **Game page** (`#game-<id>`): a one-paragraph verdict and the top 3 reasons, the other side's case, then the detailed tabs.
- **How the model works** (`#how-<tab>`): every accuracy, method and data tab from v1.0.

It is built from the files in `site/beta/` (`python3 site/beta/build.py`) and reads `site/data.json`, so the daily refresh only needs to publish `data.json`.

## Betting plan ($50 per day)
`python betting/plan.py site/data.json site/betplan.json` grades earlier picks and adds paper bets for today's games, plus tomorrow's that tip before 5 PM ET: moneylines and spreads, giving or taking points. The rules match the NHL plan: win chance = 50% model E + 50% no-vig market, 3% minimum edge, prices from -200 to +200, one bet per game, quarter Kelly on a $500 bankroll, $15 maximum, never more than $50 per day. When a feed has no spread price, -110 is assumed and marked with * on the page.

`site/betplan.json` is the ledger as well as the page's data, so always run the script on the latest copy. Picks are never changed once written. `refresh/run_daily.py` runs this step. On past games these rules lost money (-8.6% on $4,630 staked, Nov 24, 2025 to Dec 22, 2026); the Betting plan tab shows the breakdown.
