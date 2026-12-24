"""Evaluate frozen NBA models, score today's slate with live injuries and odds, write data.json for the dashboard."""
import pandas as pd, numpy as np, json, pickle, re, sys, datetime as dt
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
DATA = _os.environ.get('NBA_DATA', _os.path.join(_ROOT, 'data'))
RAW = _os.path.join(DATA, 'raw'); JSONDIR = _os.path.join(DATA, 'json')
WORK = _os.environ.get('NBA_WORK', _os.path.join(DATA, 'work')); _os.makedirs(WORK, exist_ok=True)
import warnings; warnings.filterwarnings('ignore')
sys.argv = ['x']
exec(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'train.py')).read().split("if __name__")[0])
d, done, models, rm, scm, rt, sct, tcols, resid_sd, valid, best, trf = run()
S = pickle.load(open(WORK + '/players_state.pkl', 'rb')); P, REPL, ROSTER, GI = S['P'], S['REPL'], S['roster'], S['gi']
teams = pd.read_parquet(RAW + '/team_box_2027.parquet')[['team_id','team_abbreviation','team_display_name','team_color','team_alternate_color']].drop_duplicates('team_id')
teams['team_id'] = teams.team_id.astype(str)
ABBR = {'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}
T = {r.team_id: {'ab': ABBR.get(r.team_abbreviation, r.team_abbreviation), 'espn': r.team_abbreviation, 'name': r.team_display_name, 'col': '#' + str(r.team_color), 'nick': r.team_display_name.split()[-1]} for r in teams.itertuples()}
byespn = {v['espn']: k for k, v in T.items()}; bynick = {v['nick']: k for k, v in T.items()}
import os
LIVE_DATES = os.environ.get('LIVE_DATES', '2026-12-17,2026-12-18').split(',')
NOW = LIVE_DATES[0]
INJ = os.environ['INJ']
ODDS = os.environ['ODDS']
INJ_PULL = os.environ.get('INJ_PULL', '2026-12-17 21:15 UTC (4:15 PM ET)')

def imp(m):
    if m is None or (isinstance(m, float) and np.isnan(m)): return None
    m = float(str(m).replace('+', '')); return -m/(-m+100) if m < 0 else 100/(m+100)
def payout(m):
    m = float(str(m).replace('+', '')); return 100/(-m) if m < 0 else m/100

# ---------- market for history ----------
O = pd.read_csv(WORK + '/odds_refs.csv', dtype={'game_id': str}).dropna(subset=['home_ml','away_ml'])
O['mkt'] = [imp(h)/(imp(h)+imp(a)) for h, a in zip(O.home_ml, O.away_ml)]
d = d.merge(O[['game_id','mkt','spread','total','home_ml','away_ml','ref1','ref2','ref3']].rename(columns={'total': 'total_line'}), on='game_id', how='left')
done = d[d.y.notna()]
for k, m in models.items(): d[k] = m.p(d)
d['pred_margin'] = rm.predict(scm.transform(d[SETS['E']].fillna(0)))
d2 = d.assign(missum=d.h_miss_val + d.a_miss_val)
d['pred_total'] = rt.predict(sct.transform(d2[tcols].fillna(0)))
d['elo_p'] = 1/(1 + 10**(-((d.h_elo - d.a_elo) + 70*(1-d.neutral))/400))
done = d[d.y.notna()]
ho = done[done.season >= 2025].copy()
hm = ho[ho.mkt.notna()].copy()

def boot_gap(p, q, y, n=2000, seed=1):
    r = np.random.default_rng(seed); a = (p - y)**2 - (q - y)**2; idx = r.integers(0, len(a), (n, len(a)))
    g = a[idx].mean(1); return float(a.mean()), float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))
hold = []
for k in ['A','B','C','D','E','mkt']:
    p = hm[k].values; y = hm.y.values
    r = {'key': k, 'model': NAMES[k], 'n': len(hm), 'wins': int(((p > .5) == y).sum()), 'losses': int(((p > .5) != y).sum()), 'acc': float(((p > .5) == y).mean()), 'brier': brier(p, y), 'logloss': logloss(p, y)}
    if k != 'mkt':
        g, lo, hi = boot_gap(p, hm.mkt.values, y); r.update(gap=g, gap_lo=lo, gap_hi=hi)
        dis = (p > .5) != (hm.mkt.values > .5); r['disagree'] = int(dis.sum()); r['disagree_model_right'] = int(((p > .5) == y)[dis].sum())
    hold.append(r)

# ---------- records ----------
last_day = done.date.max()
def rec(df, k):
    if not len(df): return {'w': 0, 'l': 0, 'brier': None}
    p = df[k].values; y = df.y.values; ok = ~np.isnan(p.astype(float))
    p, y = p[ok], y[ok]
    return {'w': int(((p > .5) == y).sum()), 'l': int(((p > .5) != y).sum()), 'brier': brier(p, y) if len(p) else None}
records = []
s27 = done[done.season == 2027]; s26 = done[done.season == 2026]
wk = s27[pd.to_datetime(s27.date) > pd.Timestamp(last_day) - pd.Timedelta(days=7)]
ld = s27[s27.date == last_day]
for k in ['A','B','C','D','E','mkt']:
    records.append({'key': k, 'model': NAMES[k], 's2027': rec(s27, k), 'last7': rec(wk, k), 'lastday': rec(ld, k), 's2026': rec(s26, k), 'mkt_games_2027': int(s27.mkt.notna().sum())})

# ---------- season-by-season ----------
seasons = []
for s in [2025, 2026, 2027]:
    x = done[done.season == s]
    for k in ['A','B','C','D','E','mkt']:
        xx = x[x[k].notna()]
        seasons.append({'season': s, 'key': k, 'n': len(xx), 'acc': float(((xx[k] > .5) == xx.y).mean()) if len(xx) else None, 'brier': brier(xx[k].values, xx.y.values) if len(xx) else None})

# ---------- calibration (E, holdout) ----------
calib = []
fp = np.where(ho.E >= .5, ho.E, 1-ho.E); fy = np.where(ho.E >= .5, ho.y, 1-ho.y)
for lo_, hi_ in [(.5,.55),(.55,.6),(.6,.65),(.65,.7),(.7,.75),(.75,.8),(.8,.9),(.9,1.01)]:
    m_ = (fp >= lo_) & (fp < hi_)
    if m_.sum(): calib.append({'bin': f'{int(lo_*100)}–{min(int(hi_*100),100)}%', 'n': int(m_.sum()), 'pred': float(fp[m_].mean()), 'actual': float(fy[m_].mean())})

# ---------- ATS & paper bets ----------
hs = hm[hm.spread.notna()].copy()
hs['edge_pts'] = hs.pred_margin + hs.spread
hs['cover'] = hs.margin + hs.spread
ats = []
for th in [0, 2, 4, 6]:
    x = hs[(hs.edge_pts.abs() >= th) & (hs.cover != 0)]
    w = int(((x.edge_pts > 0) == (x.cover > 0)).sum()); ats.append({'threshold': th, 'n': len(x), 'w': w, 'l': len(x)-w, 'pct': w/len(x) if len(x) else None})
bets = {'w': 0, 'l': 0, 'n': 0, 'profit': 0.0}
for r in hm.itertuples():
    e = r.E - r.mkt
    if abs(e) < .03: continue
    home = e > 0; price = r.home_ml if home else r.away_ml
    won = (r.y == 1) if home else (r.y == 0)
    bets['n'] += 1
    if won: bets['w'] += 1; bets['profit'] += payout(price)
    else: bets['l'] += 1; bets['profit'] -= 1
# blended bets (70% market / 30% model) - NHL lesson
bl = {'w': 0, 'l': 0, 'n': 0, 'profit': 0.0}
for r in hm.itertuples():
    pb = .7*r.mkt + .3*r.E; e = pb - r.mkt
    if abs(e) < .015: continue
    home = e > 0; price = r.home_ml if home else r.away_ml
    won = (r.y == 1) if home else (r.y == 0)
    bl['n'] += 1
    if won: bl['w'] += 1; bl['profit'] += payout(price)
    else: bl['l'] += 1; bl['profit'] -= 1

# ---------- factor value (alone gain, drop cost) on holdout ----------
GROUPS = {
 'Elo rating': ['elo_d'], 'Win % and recent margin': ['wpct_d','l10_d'], 'Opponent-adjusted net rating': ['net_d'],
 'Four factors (shooting, turnovers, rebounding, free throws)': ['efg_d','tov_d','reb_d','ftr_d'],
 'Player availability (who is out)': ['avail_d','miss_d','lostmin_d','top3_d'],
 'Rest and back-to-backs': ['rest_d','b2b_h','b2b_a','dens_d','g7_d','ot_d'],
 'Travel and time zones': ['travel_a','travel_h','tz_a','tz_east_a'], 'Altitude (Denver, Utah)': ['alt_a'], 'Road trip / homestand length': ['trip_a','stand_h']}
PRIOR = {'Elo rating': 'High', 'Win % and recent margin': 'High', 'Opponent-adjusted net rating': 'Very high', 'Four factors (shooting, turnovers, rebounding, free throws)': 'High',
         'Player availability (who is out)': 'Very high', 'Rest and back-to-backs': 'Medium–high', 'Travel and time zones': 'Medium–high', 'Altitude (Denver, Utah)': 'Not ranked', 'Road trip / homestand length': 'Not ranked'}
trf_ = done[(done.season <= 2024)]
base = M(['hfa'], 1.0).fit(trf_); bb = brier(base.p(ho), ho.y.values)
fullb = brier(ho.E.values, ho.y.values)
factors = []
for g, cols in GROUPS.items():
    a_ = M(['hfa'] + cols, best['E']*3).fit(trf_); ab = brier(a_.p(ho), ho.y.values)
    dr = M([c for c in SETS['E'] if c not in cols], best['E']).fit(trf_); db = brier(dr.p(ho), ho.y.values)
    factors.append({'factor': g, 'prior': PRIOR[g], 'alone_gain': bb - ab, 'drop_cost': db - fullb})

# lock-time availability test
def with_avail(df, mode):
    x = df.copy()
    if mode == 'lag':
        x['miss_d'] = x.misslag_d; x['avail_d'] = (x.h_roster_val - x.h_miss_lag) - (x.a_roster_val - x.a_miss_lag)
        x['lostmin_d'] = 0
    elif mode == 'none':
        x['miss_d'] = 0; x['avail_d'] = x.h_roster_val - x.a_roster_val; x['lostmin_d'] = 0
    return x
avail_test = []
for mode, label in [('actual', 'Actual absences (what a final injury report gives)'), ('lag', 'Only players who also missed the previous game'), ('none', 'Assume everyone plays')]:
    x = with_avail(hm, mode); p = models['E'].p(x)
    avail_test.append({'label': label, 'brier': brier(p, hm.y.values), 'acc': float(((p > .5) == hm.y.values).mean()), 'gap': brier(p, hm.y.values) - brier(hm.mkt.values, hm.y.values)})

# home court by season
hca = [{'season': int(s), 'home_win': float(x.y[x.neutral == 0].mean()), 'n': int((x.neutral == 0).sum())} for s, x in done[done.season >= 2015].groupby('season')]

# context research: effect of b2b, rest, altitude on margin vs expectation (residual of model without context)
ctx = []
nc = M([c for c in SETS['E'] if c not in GROUPS['Rest and back-to-backs'] + GROUPS['Travel and time zones'] + GROUPS['Altitude (Denver, Utah)'] + GROUPS['Road trip / homestand length']], best['E']).fit(trf_)
allg = done[done.season >= 2015].copy(); allg['p_nc'] = nc.p(allg); allg['res'] = allg.y - allg.p_nc
for lab, m_ in [('Away team on 2nd night of back-to-back', allg.a_b2b == 1), ('Home team on 2nd night of back-to-back', allg.h_b2b == 1), ('Away team 3rd game in 4 nights', allg.a_3in4 == 1),
                ('Away team at Denver or Utah altitude', allg.alt_a == 1), ('Away team crossed 2+ time zones', allg.a_tz.abs() >= 2), ('Away team 5th+ game of road trip', allg.a_trip >= 5),
                ('Home team rested 2+ days more', allg.rest_d >= 2), ('Away team traveled 2,000+ km', allg.a_travel >= 2000)]:
    x = allg[m_]
    if len(x) > 30: ctx.append({'label': lab, 'n': int(len(x)), 'home_win': float(x.y.mean()), 'expected': float(x.p_nc.mean()), 'diff': float(x.res.mean()), 'se': float(x.res.std()/np.sqrt(len(x)))})

coefs = {c: float(v) for c, v in zip(models['E'].cols, models['E'].m.coef_[0])}

# ---------- LIVE: injuries ----------
def player_rating(s):
    k = s['wmin'] / (s['wmin'] + 250.0)
    return k*s['gs36'] + (1-k)*9.0 + 0.35*(k*s['pm36'] + (1-k)*(-1.0))
def norm(s): return re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', s.lower()))
inj = []
for line in open(INJ):
    nick, name, st, cm = line.rstrip('\n').split('|')
    inj.append({'team': bynick.get(nick), 'name': name, 'status': st, 'comment': cm})
injn = {norm(i['name']): i for i in inj}
def p_play(st, comment):
    if st == 'Out': return 0.0
    c = comment.lower()
    if 'probable' in c: return 0.85
    if 'questionable' in c: return 0.5
    if 'doubtful' in c: return 0.15
    return 0.5
def team_avail(t):
    gi = GI[t]; out = []
    for pid, lg in ROSTER[t].items():
        s = P.get(pid)
        if not s or s.get('team') != t or gi - lg > 12: continue
        r_ = player_rating(s); v = max(r_ - REPL, 0)*s['mpg']/48
        i = injn.get(norm(s['name']))
        pp = 1.0; status = None; note = ''
        if i:
            status = i['status']; note = i['comment']
            pp = p_play(i['status'], i['comment'])
            if i['team'] and i['team'] != t: pp = 0.0; status = 'Traded'; note = 'Listed with ' + T[i['team']]['ab'] + ': ' + i['comment']
        out.append({'pid': pid, 'name': s['name'], 'pos': s.get('pos'), 'rating': r_, 'val': v, 'mpg': s['mpg'], 'pts': s['pts'], 'reb': s['reb'], 'ast': s['ast'], 'fg3': s['fg3'],
                    'stl': s['stl'], 'blk': s['blk'], 'p_play': pp, 'status': status, 'note': note, 'last_missed': bool(s.get('missed_last')), 'games_ago': gi - lg})
    return sorted(out, key=lambda x: -x['val'])
AV = {t: team_avail(t) for t in T}

def project_players(t):
    ps = AV[t]; exp_min = sum(p['mpg']*p['p_play'] for p in ps)
    scale = min(240/exp_min, 1.25) if exp_min > 0 else 1
    out = []
    for p in ps:
        if p['p_play'] <= 0 or p['mpg'] < 8: continue
        m_ = min(p['mpg']*scale, 40); f = m_/p['mpg']
        out.append({'name': p['name'], 'pos': p['pos'], 'min': m_, 'pts': p['pts']*f, 'reb': p['reb']*f, 'ast': p['ast']*f, 'fg3': p['fg3']*f, 'p_play': p['p_play'], 'status': p['status']})
    return sorted(out, key=lambda x: -x['min'])[:10]

# ---------- LIVE: slate ----------
lo = json.load(open(ODDS))
LO = {g[0]: g for g in lo['games']}
sl = d[d.date.isin(LIVE_DATES)].copy()
for side, pre in (('h', 'home'), ('a', 'away')):
    tcol = 'home' if side == 'h' else 'away'
    sl[f'{side}_miss_val'] = [sum((1-p['p_play'])*p['val'] for p in AV[t]) for t in sl[tcol]]
    sl[f'{side}_avail_val'] = [sum(p['p_play']*p['val'] for p in AV[t]) for t in sl[tcol]]
    sl[f'{side}_roster_val'] = [sum(p['val'] for p in AV[t]) for t in sl[tcol]]
    sl[f'{side}_lostmin'] = [sum((1-p['p_play'])*p['mpg'] for p in AV[t]) for t in sl[tcol]]
    sl[f'{side}_top3'] = [sum(sorted([p['val'] for p in AV[t]], reverse=True)[:3]) for t in sl[tcol]]
sl = sl.drop(columns=[c for c in ['avail_d','miss_d','lostmin_d','top3_d'] if c in sl.columns])
sl['avail_d'] = sl.h_avail_val - sl.a_avail_val; sl['miss_d'] = sl.h_miss_val - sl.a_miss_val
sl['lostmin_d'] = (sl.h_lostmin - sl.a_lostmin)/48; sl['top3_d'] = sl.h_top3 - sl.a_top3
for k, m in models.items(): sl[k] = m.p(sl)
sl['pred_margin'] = rm.predict(scm.transform(sl[SETS['E']].fillna(0)))
sl2 = sl.assign(missum=sl.h_miss_val + sl.a_miss_val); sl['pred_total'] = rt.predict(sct.transform(sl2[tcols].fillna(0)))
WHY = {'Home court': ['hfa'], 'Elo & record': ['elo_d','wpct_d','l10_d'], 'Net rating': ['net_d'], 'Four factors': ['efg_d','tov_d','reb_d','ftr_d'],
       'Player availability': ['avail_d','miss_d','lostmin_d','top3_d'], 'Rest & schedule': ['rest_d','b2b_h','b2b_a','dens_d','g7_d','ot_d','trip_a','stand_h'], 'Travel & altitude': ['travel_a','travel_h','tz_a','tz_east_a','alt_a']}
mE = models['E']; parts = mE.logit_parts(sl); ci = {c: i for i, c in enumerate(mE.cols)}
slate = []
for j, r in enumerate(sl.itertuples()):
    why = {}
    for g, cols in WHY.items():
        why[g] = float(sum(parts[j, ci[c]] for c in cols))
    why['Home court'] += float(mE.m.intercept_[0])
    lg = LO.get(r.game_id)
    mk = spread = tl = hml = aml = hso = aso = None; prov = None
    if lg and lg[8]:
        hml, aml = lg[8], lg[9]; ph, pa = imp(hml), imp(aml); mk = ph/(ph+pa); spread = lg[7]; tl = lg[6]; prov = lg[4]
        if len(lg) > 11: hso, aso = lg[10], lg[11]  # spread prices, only used by the betting plan
    ts = pd.Timestamp(r.ts).tz_convert('America/New_York')
    hm_, am_ = r.pred_total/2 + r.pred_margin/2, r.pred_total/2 - r.pred_margin/2
    side = {}
    for sd, t in (('h', r.home), ('a', r.away)):
        side[sd] = {k_: getattr(r, f'{sd}_{k_}') for k_ in ['ortg','drtg','net','pace','elo','wpct','l10_margin','rest','b2b','3in4' if False else 'g7','travel','tz','trip','prev_ot','gp','efg','o_efg','tovr','o_tovr','orbr','drbr','ftr','o_ftr','tpar','miss_val','avail_val','roster_val','lostmin']}
        side[sd]['b2b3'] = int(getattr(r, f'{sd}_3in4'))
        side[sd]['out'] = [{'name': p['name'], 'status': p['status'], 'p': p['p_play'], 'val': p['val'], 'mpg': p['mpg'], 'note': p['note']} for p in AV[t] if p['p_play'] < 1]
        side[sd]['proj'] = project_players(t)
    slate.append({'id': r.game_id, 'date': r.date, 'time': ts.strftime('%-I:%M %p'), 'home': T[r.home]['ab'], 'away': T[r.away]['ab'], 'hid': r.home, 'aid': r.away,
                  'A': r.A, 'B': r.B, 'C': r.C, 'D': r.D, 'E': r.E, 'elo': r.elo_p, 'mkt': mk, 'spread': spread, 'total_line': tl, 'home_ml': hml, 'away_ml': aml, 'home_spread_odds': hso, 'away_spread_odds': aso, 'provider': prov,
                  'margin': r.pred_margin, 'total': r.pred_total, 'hp': round(hm_), 'ap': round(am_), 'why': why, 'venue': r.venue_city, 'neutral': int(r.neutral),
                  'alt_a': int(r.alt_a), 'side': side})

# ---------- teams ----------
cur = d[d.date == LIVE_DATES[0]]
trow = {}
for r in d[(d.season == 2027)].sort_values('date').itertuples():
    for sd, t in (('h', r.home), ('a', r.away)):
        if r.date <= NOW: trow[t] = r, sd
tm = []
st27 = done[done.season == 2027]
for t, (r, sd) in trow.items():
    g_ = st27[(st27.home == t) | (st27.away == t)]
    w_ = int(((g_.home == t) & (g_.y == 1)).sum() + ((g_.away == t) & (g_.y == 0)).sum())
    l10 = g_.tail(10); w10 = int(((l10.home == t) & (l10.y == 1)).sum() + ((l10.away == t) & (l10.y == 0)).sum())
    g = lambda k: float(getattr(r, f'{sd}_{k}'))
    tm.append({'id': t, 'team': T[t]['ab'], 'name': T[t]['name'], 'w': w_, 'l': len(g_) - w_, 'l10': f'{w10}-{len(l10)-w10}', 'ortg': g('ortg'), 'drtg': g('drtg'), 'net': g('net'), 'pace': g('pace'),
               'elo': g('elo'), 'efg': g('efg'), 'o_efg': g('o_efg'), 'tovr': g('tovr'), 'o_tovr': g('o_tovr'), 'orbr': g('orbr'), 'drbr': g('drbr'), 'ftr': g('ftr'), 'tpar': g('tpar'),
               'roster_val': sum(p['val'] for p in AV[t]), 'miss_val': sum((1-p['p_play'])*p['val'] for p in AV[t]), 'out_n': sum(1 for p in AV[t] if p['p_play'] < 1 and p['val'] > .3)})
for k, asc in [('net', False), ('ortg', False), ('drtg', True), ('pace', False), ('elo', False), ('efg', False), ('o_efg', True), ('tovr', True), ('orbr', False), ('drbr', False)]:
    order = sorted(tm, key=lambda x: x[k] if asc else -x[k])
    for i, x in enumerate(order): x[k + '_rk'] = i + 1

# ---------- players ----------
pl = []
for t in T:
    for p in AV[t]:
        if p['mpg'] >= 12 and p['games_ago'] <= 12:
            pl.append({'name': p['name'], 'team': T[t]['ab'], 'pos': p['pos'], 'rating': p['rating'], 'val': p['val'], 'mpg': p['mpg'], 'pts': p['pts'], 'reb': p['reb'], 'ast': p['ast'], 'fg3': p['fg3'],
                       'stl': p['stl'], 'blk': p['blk'], 'status': p['status'], 'p_play': p['p_play']})
pl = sorted(pl, key=lambda x: -x['val'])

# ---------- history ----------
hist = []
for r in ho.sort_values('date', ascending=False).itertuples():
    hist.append({'date': r.date, 'season': int(r.season), 'away': T[r.away]['ab'], 'home': T[r.home]['ab'], 'as_': int(r.away_score), 'hs': int(r.home_score), 'E': round(float(r.E), 4),
                 'mkt': None if pd.isna(r.mkt) else round(float(r.mkt), 4), 'po': int(r.stype != 2)})

# ---------- grade live locks (last lock per game made before tip) ----------
live_locks = None
lockpath = os.environ.get('LOCKDIR', _os.path.join(_ROOT, 'locks')) + '/forecast_locks.csv'
if os.path.exists(lockpath):
    L = pd.read_csv(lockpath, dtype={'game_id': str})
    L = L.sort_values('locked_utc').groupby('game_id').tail(1)
    R = done[['game_id','y','ts']].copy(); R['ts'] = pd.to_datetime(R.ts, utc=True)
    L = L.merge(R, on='game_id')
    L = L[pd.to_datetime(L.locked_utc.str.replace(' UTC', '+00:00'), utc=True) < L.ts]
    if len(L):
        lm = L[L.market_novig.notna()]
        live_locks = {'n': int(len(L)), 'E_w': int(((L.E > .5) == L.y).sum()), 'E_brier': brier(L.E.values, L.y.values),
                      'n_mkt': int(len(lm)), 'mkt_w': int(((lm.market_novig > .5) == lm.y).sum()) if len(lm) else 0,
                      'mkt_brier': brier(lm.market_novig.values, lm.y.values) if len(lm) else None, 'E_brier_mktgames': brier(lm.E.values, lm.y.values) if len(lm) else None}
stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
out = {'stamp': stamp, 'data_through': str(last_day), 'injury_pull': INJ_PULL, 'live_locks': live_locks, 'odds_pull': lo['pulled_utc'],
       'n_train': int(len(trf)), 'resid_sd': resid_sd, 'records': records, 'holdout': hold, 'seasons': seasons, 'valid': valid, 'calib': calib, 'ats': ats, 'bets': bets, 'bets_blend': bl,
       'factors': factors, 'avail_test': avail_test, 'hca': hca, 'ctx': ctx, 'coefs': coefs, 'slate': slate, 'teams': tm, 'players': pl[:220], 'history': hist,
       'colors': {T[t]['ab']: T[t]['col'] for t in T}, 'names': {T[t]['ab']: T[t]['name'] for t in T}, 'live_dates': LIVE_DATES,
       'n_holdout': int(len(ho)), 'n_mkt': int(len(hm)), 'best_C': best, 'repl': REPL}
def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)): return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, np.integer): return int(o)
    return o
json.dump(clean(out), open(WORK + '/data.json', 'w'), separators=(',', ':'))
# append-only lock file
import os
LOCKDIR = os.environ.get('LOCKDIR', _os.path.join(_ROOT, 'locks')); os.makedirs(LOCKDIR, exist_ok=True)
lockf = LOCKDIR + '/forecast_locks.csv'
new = not os.path.exists(lockf)
with open(lockf, 'a') as f:
    if new: f.write('locked_utc,model_version,game_id,tip_et,away,home,A,B,C,D,E,market_novig,spread,total_line,proj_margin,proj_total\n')
    for g in slate:
        f.write(f"{stamp},v1.0,{g['id']},{g['date']} {g['time']},{g['away']},{g['home']},{g['A']:.4f},{g['B']:.4f},{g['C']:.4f},{g['D']:.4f},{g['E']:.4f},{'' if g['mkt'] is None else round(g['mkt'],4)},{'' if g['spread'] is None else g['spread']},{'' if g['total_line'] is None else g['total_line']},{g['margin']:.2f},{g['total']:.1f}\n")
print('ok', len(slate), 'slate', len(hist), 'hist', os.path.getsize(WORK + '/data.json'))
print(json.dumps(hold, indent=0)[:1500])
for g in slate: print(g['away'], '@', g['home'], round(g['E'], 3), g['mkt'] and round(g['mkt'], 3), round(g['margin'], 1), g['spread'], round(g['total'], 1), g['total_line'])
print(avail_test); print(factors); print(ctx); print(ats, bets, bl)
