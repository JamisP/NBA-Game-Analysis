# Standalone daily refresh

Runs the whole NBA refresh with plain Python on any computer (Windows, Mac, Linux) or in GitHub Actions. No Claude needed.

```
pip install -r requirements.txt
python refresh/run_daily.py                 # slate for today and tomorrow, Eastern time
python refresh/run_daily.py --date 2026-12-21
python refresh/run_daily.py --skip-download # re-run with data already downloaded
```

What it does:
1. `fetch_data.py` downloads the sportsdataverse season files (2014 on; older seasons only once) and the hoopR game summaries for newly completed games, and merges their DraftKings lines and referees into `models/v1_0/odds_refs.csv`.
2. If there are no games today or tomorrow it stops there.
3. `fetch_live.py` pulls the ESPN scoreboard (DraftKings odds) and the ESPN injury report into `live/odds_<date>.json` and `live/injuries_<date>.txt`.
4. `pipeline/features.py` and `pipeline/build_data.py` rebuild the features, score the slate, write `site/data.json` and append tonight's forecasts to `locks/forecast_locks.csv` (append-only, never edited).

Downloaded data goes in `data/` (git-ignored, about 15 MB plus game summaries). Set `NBA_DATA` to put it elsewhere.

## One-time setup
Two files are kept up to date in Claude's project storage by the old scheduled refresh. Copy them into the repo once before switching over:
- `models/v1_0/odds_refs.csv`: historical DraftKings lines and referees for 2014 on (the model's market history). Not in the repo yet; the refresh stops with a message until it is.
- `locks/forecast_locks.csv`: every forecast locked before tip-off. The repo copy is behind the live one.

Each season, raise `SEASONS` in `pipeline/features.py` and pass `--season` for the new ESPN season year.
