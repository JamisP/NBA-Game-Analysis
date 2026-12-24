"""Pull today's NBA odds (ESPN scoreboard, DraftKings) and the ESPN injury report.

Writes live/odds_<first date>.json and live/injuries_<first date>.txt in the formats build_data.py reads:
  odds:     {"pulled_utc", "source", "games": [[id, start_utc, away, home, provider, details, total, home_spread, home_ml, away_ml, home_spread_odds, away_spread_odds], ...]}
  injuries: team nickname|player|status|short comment (first 45 characters)

Usage: python refresh/fetch_live.py 2026-12-21,2026-12-22
"""
import os, sys, json, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import LIVE, get_json  # noqa: E402

SB = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}'
INJ = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'


def ml(o, side):
    """Moneyline as a string like '+104'. Handles ESPN's newer moneyline block and the older team-odds field."""
    try:
        v = o['moneyline'][side]['close']['odds']
        if v not in (None, '', 'OFF'):
            return str(v)
    except (KeyError, TypeError):
        pass
    v = (o.get(f'{side}TeamOdds') or {}).get('moneyLine')
    if v is None:
        return None
    return f'+{int(v)}' if int(v) > 0 else str(int(v))


def spread_odds(o, side):
    """Price of that side's spread, like '-110', or None when ESPN doesn't send one."""
    try:
        v = o['pointSpread'][side]['close']['odds']
        if v not in (None, '', 'OFF'):
            return str(v)
    except (KeyError, TypeError):
        pass
    v = (o.get(f'{side}TeamOdds') or {}).get('spreadOdds')
    return None if v is None else str(int(v))


def game_row(e):
    c = e['competitions'][0]
    t = {x['homeAway']: x['team']['abbreviation'] for x in c['competitors']}
    row = [str(e['id']), e['date'], t['away'], t['home']]
    o = (c.get('odds') or [None])[0]
    if not o or ml(o, 'home') is None or ml(o, 'away') is None:
        return row + [None] * 8
    return row + [o.get('provider', {}).get('name'), o.get('details'), o.get('overUnder'), o.get('spread'), ml(o, 'home'), ml(o, 'away'),
                  spread_odds(o, 'home'), spread_odds(o, 'away')]


def pull(dates):
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    games = []
    for d in dates:
        for e in get_json(SB.format(d.replace('-', '')))['events']:
            if e['status']['type']['state'] == 'pre':
                games.append(game_row(e))
    lines = []
    for team in get_json(INJ)['injuries']:
        nick = team['displayName'].split()[-1]
        for i in team['injuries']:
            cm = (i.get('shortComment') or '').replace('|', '/').replace('\n', ' ')[:45]
            lines.append(f"{nick}|{i['athlete']['displayName']}|{i['status']}|{cm}")
    d1 = dates[0]
    op, ip = os.path.join(LIVE, f'odds_{d1}.json'), os.path.join(LIVE, f'injuries_{d1}.txt')
    with open(op, 'w') as f:
        f.write('{"pulled_utc":%s,"source":"ESPN scoreboard (DraftKings)","games":[\n' % json.dumps(now))
        f.write(',\n'.join(json.dumps(g) for g in games) + ']}\n')
    with open(ip, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    priced = sum(1 for g in games if g[8])
    print(f'{len(games)} upcoming games ({priced} with a line), {len(lines)} injury entries, pulled {now}')
    return op, ip, now


if __name__ == '__main__':
    pull(sys.argv[1].split(','))
