"""Download the free historical and current-season NBA data the model needs.

- sportsdataverse ESPN season files (schedules, team and player box scores), 2014 to the current season.
  Older seasons are downloaded once; the current season is downloaded again every run.
- hoopR-nba-raw per-game summaries for completed current-season games (DraftKings line and referee crew),
  merged into data/work/odds_refs.csv.

Usage: python refresh/fetch_data.py [--season 2027]
"""
import os, sys, argparse, subprocess
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, JSONDIR, WORK, MODEL, ROOT, download  # noqa: E402

B = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download'
KINDS = [('espn_nba_team_boxscores', 'team_box'), ('espn_nba_schedules', 'nba_schedule'), ('espn_nba_player_boxscores', 'player_box')]
HOOPR = 'https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-raw/main/nba/json/raw/{}.json'


def season_files(cur):
    for s in range(2014, cur + 1):
        for folder, stem in KINDS:
            p = os.path.join(RAW, f'{stem}_{s}.parquet')
            if s == cur or not os.path.exists(p) or os.path.getsize(p) == 0:
                ok = download(f'{B}/{folder}/{stem}_{s}.parquet', p)
                print(('ok  ' if ok else 'FAIL'), os.path.basename(p), flush=True)
                if not ok and s < cur:
                    sys.exit(f'Could not download {stem}_{s}; the model needs every season from 2014.')


def odds_refs(cur):
    ref = os.path.join(WORK, 'odds_refs.csv')
    if not os.path.exists(ref):
        seed = os.path.join(MODEL, 'odds_refs.csv')
        if not os.path.exists(seed):
            sys.exit(f'Missing {seed}: the historical lines file. Copy it into the repo once (see refresh/README.md).')
        pd.read_csv(seed, dtype={'game_id': str}).to_csv(ref, index=False)
    old = pd.read_csv(ref, dtype={'game_id': str})
    sch = pd.read_parquet(os.path.join(RAW, f'nba_schedule_{cur}.parquet'))
    sch = sch[sch.status_type_completed.astype(bool)]
    new_ids = [g for g in sch.game_id.astype(str) if g not in set(old.game_id)]
    todo = [g for g in new_ids if not os.path.exists(os.path.join(JSONDIR, g + '.json'))]
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(lambda g: download(HOOPR.format(g), os.path.join(JSONDIR, g + '.json'), timeout=60), todo))
    print(f'game summaries: {len(new_ids)} new completed games, {sum(res)} downloaded, {len(todo) - sum(res)} not posted yet')
    if not any(os.scandir(JSONDIR)):
        return
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'pipeline', 'extract_odds.py')], check=True)  # rewrites odds_refs.csv from json present
    new = pd.read_csv(ref, dtype={'game_id': str})
    m = pd.concat([new, old[~old.game_id.isin(new.game_id)]])
    m.to_csv(ref, index=False)
    m.to_csv(os.path.join(MODEL, 'odds_refs.csv'), index=False)  # keep the repo copy current
    print('odds rows', len(m))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, default=2027, help='ESPN season year of the current season (2026-27 = 2027)')
    a = ap.parse_args()
    season_files(a.season)
    odds_refs(a.season)
