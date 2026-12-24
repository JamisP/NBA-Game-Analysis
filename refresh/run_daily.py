"""One-command daily NBA refresh. No Claude needed.

  python refresh/run_daily.py              # today and tomorrow (Eastern)
  python refresh/run_daily.py --date 2026-12-21

Steps: download new data -> pull ESPN odds and injuries -> rebuild features -> score the slate ->
write site/data.json -> append tonight's forecasts to locks/forecast_locks.csv (append-only).
Exits without changes when there are no games today or tomorrow.
"""
import os, sys, argparse, shutil, subprocess, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, WORK, RAW, LOCKS, SITE, ET, today_et  # noqa: E402
import fetch_data, fetch_live  # noqa: E402

PIPE = os.path.join(ROOT, 'pipeline')


def run(script, env=None):
    e = dict(os.environ, **(env or {}))
    subprocess.run([sys.executable, '-I', os.path.join(PIPE, script)], check=True, env=e, cwd=WORK)


def has_games(season, dates):
    import pandas as pd
    s = pd.read_parquet(os.path.join(RAW, f'nba_schedule_{season}.parquet'))
    ts = pd.to_datetime(s.game_date_time if 'game_date_time' in s else s.date, utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
    return bool(ts.isin(dates).any())


def betting_plan():
    """Grade past picks and add new ones inside the $50 allowance; site/betplan.json is the page's data and the ledger."""
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'betting', 'plan.py'), os.path.join(SITE, 'data.json'), os.path.join(SITE, 'betplan.json')], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='first slate date, YYYY-MM-DD (default: today in Eastern time)')
    ap.add_argument('--season', type=int, default=2027)
    ap.add_argument('--skip-download', action='store_true', help='reuse data already in data/ (for re-runs)')
    a = ap.parse_args()
    d1 = dt.date.fromisoformat(a.date) if a.date else today_et()
    dates = [str(d1), str(d1 + dt.timedelta(days=1))]
    if not a.skip_download:
        fetch_data.season_files(a.season)
    if not has_games(a.season, dates):
        print('No NBA games on', ' or '.join(dates)); return
    if not a.skip_download:
        fetch_data.odds_refs(a.season)
    _, _, pulled = fetch_live.pull(dates)
    et = dt.datetime.fromisoformat(pulled.replace('Z', '+00:00')).astimezone(ET)
    label = f"{pulled[:10]} {pulled[11:16]} UTC ({et.strftime('%-I:%M %p') if os.name != 'nt' else et.strftime('%#I:%M %p')} ET)"
    run('features.py')
    run('build_data.py', {'LIVE_DATES': ','.join(dates), 'INJ': os.path.join(ROOT, 'live', f'injuries_{dates[0]}.txt'),
                          'ODDS': os.path.join(ROOT, 'live', f'odds_{dates[0]}.json'), 'INJ_PULL': label, 'LOCKDIR': LOCKS})
    shutil.copy(os.path.join(WORK, 'data.json'), os.path.join(SITE, 'data.json'))
    betting_plan()
    print('site/data.json updated; forecasts appended to locks/forecast_locks.csv')


if __name__ == '__main__':
    main()
