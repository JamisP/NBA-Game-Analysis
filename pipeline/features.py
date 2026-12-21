"""NBA Game Intelligence v1.0 - pregame feature builder.
Every feature for a game uses only games completed before that game's date."""
import pandas as pd, numpy as np, math, json, sys
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
DATA = _os.environ.get('NBA_DATA', _os.path.join(_ROOT, 'data'))
RAW = _os.path.join(DATA, 'raw'); JSONDIR = _os.path.join(DATA, 'json')
WORK = _os.environ.get('NBA_WORK', _os.path.join(DATA, 'work')); _os.makedirs(WORK, exist_ok=True)
SEASONS = range(2014, 2028)

CITY = {  # lat, lon, UTC offset (standard time), altitude m
 'Atlanta':(33.757,-84.396,-5,320),'Austin':(30.27,-97.74,-6,150),'Berlin':(52.50,13.40,1,40),'Boston':(42.366,-71.062,-5,5),
 'Brooklyn':(40.683,-73.976,-5,10),'Charlotte':(35.225,-80.839,-5,230),'Chicago':(41.881,-87.674,-6,180),'Cleveland':(41.496,-81.688,-5,200),
 'Dallas':(32.790,-96.810,-6,140),'Denver':(39.749,-105.008,-7,1609),'Detroit':(42.341,-83.055,-5,190),'Houston':(29.751,-95.362,-6,15),
 'Indianapolis':(39.764,-86.155,-5,220),'Inglewood':(33.945,-118.343,-8,30),'Lake Buena Vista':(28.37,-81.55,-5,30),'Las Vegas':(36.10,-115.17,-8,610),
 'London':(51.50,0.00,0,10),'Los Angeles':(34.043,-118.267,-8,90),'Manchester':(53.48,-2.24,0,40),'Memphis':(35.138,-90.051,-6,80),
 'Mexico City':(19.40,-99.10,-6,2240),'Miami':(25.781,-80.188,-5,2),'Milwaukee':(43.045,-87.917,-6,190),'Minneapolis':(44.979,-93.276,-6,260),
 'New Orleans':(29.949,-90.082,-6,2),'New York':(40.751,-73.993,-5,10),'Oakland':(37.750,-122.203,-8,5),'Oklahoma City':(35.463,-97.515,-6,370),
 'Orlando':(28.539,-81.384,-5,30),'Paris':(48.84,2.37,1,40),'Philadelphia':(39.901,-75.172,-5,10),'Phoenix':(33.446,-112.071,-7,330),
 'Portland':(45.532,-122.667,-8,15),'Sacramento':(38.580,-121.500,-8,10),'Salt Lake City':(40.768,-111.901,-7,1288),'San Antonio':(29.427,-98.438,-6,200),
 'San Francisco':(37.768,-122.388,-8,5),'Tampa':(27.943,-82.452,-5,5),'Toronto':(43.643,-79.379,-5,80),'Washington':(38.898,-77.021,-5,10)}
ABBR = {'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}

def hav(a, b):
    la1, lo1 = map(math.radians, a[:2]); la2, lo2 = map(math.radians, b[:2])
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 6371*2*math.asin(math.sqrt(h))

def load():
    sch = pd.concat([pd.read_parquet(f'{RAW}/nba_schedule_{y}.parquet') for y in SEASONS], ignore_index=True)
    tb = pd.concat([pd.read_parquet(f'{RAW}/team_box_{y}.parquet') for y in SEASONS], ignore_index=True)
    pb = pd.concat([pd.read_parquet(f'{RAW}/player_box_{y}.parquet', columns=['game_id','season','game_date','athlete_id','athlete_display_name','team_id','minutes','field_goals_made','field_goals_attempted','three_point_field_goals_made','three_point_field_goals_attempted','free_throws_made','free_throws_attempted','offensive_rebounds','defensive_rebounds','rebounds','assists','steals','blocks','turnovers','fouls','plus_minus','points','starter','athlete_position_abbreviation']) for y in SEASONS], ignore_index=True)
    teams = pd.read_parquet(f'{RAW}/team_box_2027.parquet')[['team_id','team_abbreviation','team_display_name','team_color','team_alternate_color']].drop_duplicates('team_id')
    tid = set(teams.team_id.astype(str))
    sch = sch[sch.season_type.isin([2,3,5])].copy()
    for c in ['game_id','home_id','away_id']: sch[c] = sch[c].astype(str)
    sch = sch[sch.home_id.isin(tid) & sch.away_id.isin(tid)].drop_duplicates('game_id')
    sch['ts'] = pd.to_datetime(sch.game_date_time if 'game_date_time' in sch else sch.date, utc=True)
    sch['gdate'] = sch.ts.dt.tz_convert('America/New_York').dt.date
    sch['completed'] = sch.status_type_completed.astype(bool)
    tb['game_id'] = tb.game_id.astype(str); tb['team_id'] = tb.team_id.astype(str)
    pb['game_id'] = pb.game_id.astype(str); pb['team_id'] = pb.team_id.astype(str); pb['athlete_id'] = pb.athlete_id.astype(str)
    return sch.sort_values('ts').reset_index(drop=True), tb, pb, teams

def team_game_table(tb):
    t = tb.copy()
    num = lambda c: pd.to_numeric(t[c], errors='coerce')
    t['pts'] = num('team_score'); t['fga'] = num('field_goals_attempted'); t['fgm'] = num('field_goals_made')
    t['fg3a'] = num('three_point_field_goals_attempted'); t['fg3m'] = num('three_point_field_goals_made')
    t['fta'] = num('free_throws_attempted'); t['ftm'] = num('free_throws_made'); t['oreb'] = num('offensive_rebounds'); t['dreb'] = num('defensive_rebounds')
    tov = num('total_turnovers'); t['tov'] = tov.fillna(num('turnovers'))
    t = t[['game_id','team_id','pts','fga','fgm','fg3a','fg3m','fta','ftm','oreb','dreb','tov']].dropna(subset=['pts','fga'])
    o = t.rename(columns={c: 'o_'+c for c in t.columns if c not in ('game_id',)})
    m = t.merge(o, on='game_id'); m = m[m.team_id != m.o_team_id]
    m['poss'] = 0.5*((m.fga - m.oreb + m.tov + 0.44*m.fta) + (m.o_fga - m.o_oreb + m.o_tov + 0.44*m.o_fta))
    m['ortg'] = 100*m.pts/m.poss; m['drtg'] = 100*m.o_pts/m.poss
    m['efg'] = (m.fgm + .5*m.fg3m)/m.fga; m['o_efg'] = (m.o_fgm + .5*m.o_fg3m)/m.o_fga
    m['tovr'] = m.tov/m.poss; m['o_tovr'] = m.o_tov/m.poss
    m['orbr'] = m.oreb/(m.oreb + m.o_dreb); m['drbr'] = m.dreb/(m.dreb + m.o_oreb)
    m['ftr'] = m.ftm/m.fga; m['o_ftr'] = m.o_ftm/m.o_fga
    m['tpar'] = m.fg3a/m.fga; m['o_tpar'] = m.o_fg3a/m.o_fga
    return m

def gamescore(p):
    g = lambda c: pd.to_numeric(p[c], errors='coerce').fillna(0)
    return (g('points') + .4*g('field_goals_made') - .7*g('field_goals_attempted') - .4*(g('free_throws_attempted')-g('free_throws_made'))
            + .7*g('offensive_rebounds') + .3*g('defensive_rebounds') + g('steals') + .7*g('assists') + .7*g('blocks') - .4*g('fouls') - g('turnovers'))

def build(verbose=True):
    sch, tb, pb, teams = load()
    tg = team_game_table(tb)
    tg = tg.merge(sch[['game_id','ts','gdate','season','home_id']], on='game_id')
    tg['home'] = (tg.team_id == tg.home_id).astype(int)
    tg = tg.sort_values('ts')
    # home cities
    hc = sch[sch.completed].groupby('home_id').venue_address_city.agg(lambda x: x.value_counts().index[0]).to_dict()
    homecities = sch[sch.completed].groupby('home_id').venue_address_city.agg(lambda x: set(x.value_counts()[x.value_counts() > 60].index)).to_dict()
    # current home city per team = most recent season's mode
    cur = sch[sch.season == sch.season.max()].groupby('home_id').venue_address_city.agg(lambda x: x.value_counts().index[0]).to_dict()
    for k, v in cur.items(): hc[k] = v
    sch['venue_city'] = sch.venue_address_city.fillna(sch.home_id.map(hc))
    sch.loc[~sch.venue_city.isin(CITY.keys()), 'venue_city'] = sch.home_id.map(hc)
    sch['neutral'] = [int(c not in homecities.get(h, {c}) and c not in ('Inglewood','Los Angeles','San Francisco','Oakland','Brooklyn','New York')) for c, h in zip(sch.venue_city, sch.home_id)]
    sch.loc[sch.neutral_site.astype(bool), 'neutral'] = 1

    # ---------- player game table ----------
    pb = pb.copy(); pb['min'] = pd.to_numeric(pb.minutes, errors='coerce').fillna(0)
    pb = pb[pb['min'] > 0]
    pb['gs'] = gamescore(pb)
    pb['pm'] = pd.to_numeric(pb.plus_minus.astype(str).str.replace('+','',regex=False), errors='coerce').fillna(0)
    for c in ['points','rebounds','assists','three_point_field_goals_made','steals','blocks','turnovers']: pb[c] = pd.to_numeric(pb[c], errors='coerce').fillna(0)
    pb = pb.merge(sch[['game_id','ts']], on='game_id').sort_values('ts')
    played = pb.groupby(['game_id','team_id']).athlete_id.apply(set).to_dict()

    # ---------- sequential pass ----------
    tids = sorted(teams.team_id.astype(str)); ti = {t: i for i, t in enumerate(tids)}; NT = len(tids)
    elo = {t: 1500.0 for t in tids}
    last = {}   # team -> dict(ts, city, season, home, streak)
    hist = {t: [] for t in tids}  # list of (ts, season)
    gamesrows = tg.copy()
    tg_by_date = {d: g for d, g in tg.groupby('gdate')}
    pb_by_game = {g: d for g, d in pb.groupby('game_id')}
    # player EW state: id -> dict
    P = {}
    PH, PM_W = 18.0, 0.0  # player half-life in games
    team_roster = {t: {} for t in tids}  # team -> athlete -> last team-game index played
    team_gi = {t: 0 for t in tids}
    out = []
    dates = sorted(sch.gdate.unique())
    past = []  # rows for ridge: (ts_days, season, off_idx, def_idx, home, ortg, poss, weight base)
    past_arr = None
    ff_cols = ['efg','tovr','orbr','ftr','o_efg','o_tovr','drbr','o_ftr','tpar','o_tpar']
    cur_season = None
    REPL = None
    FF = {}
    for d in dates:
        day = sch[sch.gdate == d]
        dnum = (pd.Timestamp(d) - pd.Timestamp('2000-01-01')).days
        season = int(day.season.iloc[0])
        # ----- team ratings from past games (weighted ridge) -----
        if past:
            A = np.array(past)
            age = dnum - A[:, 0]
            w = 0.5 ** (age/40.0) * np.where(A[:, 1] < season, 0.6, 1.0)
            keep = w > 0.003; A = A[keep]; w = w[keep]
            n = len(A)
            X = np.zeros((n, 2*NT+1)); X[np.arange(n), A[:, 2].astype(int)] = 1; X[np.arange(n), NT + A[:, 3].astype(int)] = 1; X[:, -1] = A[:, 4]-0.5
            lam = 6.0
            def fit(y):
                mu = np.average(y, weights=w)
                Xw = X*w[:, None]
                R = lam*np.eye(2*NT+1); R[-1, -1] = 0.01
                b = np.linalg.solve(X.T@Xw + R, Xw.T@(y-mu))
                return mu, b
            mu_r, br = fit(A[:, 5]); mu_p, bp = fit(A[:, 6])
        else:
            mu_r, br, mu_p, bp = 110.0, np.zeros(2*NT+1), 98.0, np.zeros(2*NT+1)
        rat = {t: (br[ti[t]], br[NT+ti[t]], bp[ti[t]] + bp[NT+ti[t]]) for t in tids}
        # ----- per game features -----
        for _, g in day.iterrows():
            h, a = g.home_id, g.away_id
            vc = CITY[g.venue_city]
            row = {'game_id': g.game_id, 'season': season, 'stype': int(g.season_type), 'date': str(d), 'ts': g.ts.isoformat(), 'home': h, 'away': a,
                   'neutral': int(g.neutral), 'completed': int(g.completed), 'venue_city': g.venue_city}
            for side, t, o in (('h', h, a), ('a', a, h)):
                r = rat[t]
                row[f'{side}_ortg'] = mu_r + r[0]; row[f'{side}_drtg'] = mu_r + r[1]; row[f'{side}_net'] = r[0] - r[1]
                row[f'{side}_pace'] = mu_p + r[2]
                row[f'{side}_elo'] = elo[t]
                for c in ff_cols: row[f'{side}_{c}'] = FF.get(t, {}).get(c, np.nan)
                L = last.get(t)
                hs = [x for x in hist[t] if x[1] == season]
                row[f'{side}_gp'] = len(hs)
                row[f'{side}_wpct'] = (sum(x[2] for x in hs) + 2) / (len(hs) + 4)
                l10 = hs[-10:]
                row[f'{side}_l10_margin'] = np.mean([x[3] for x in l10]) if l10 else 0.0
                if L and L['season'] == season:
                    rest = (pd.Timestamp(d) - pd.Timestamp(L['date'])).days - 1
                    prevc = CITY[L['city']]
                    row[f'{side}_rest'] = min(rest, 4); row[f'{side}_b2b'] = int(rest == 0)
                    row[f'{side}_travel'] = hav(prevc, vc); row[f'{side}_tz'] = vc[2] - prevc[2]
                    recent = [x for x in hist[t] if (dnum - x[0]) <= 3]
                    row[f'{side}_3in4'] = int(len(recent) >= 2)
                    row[f'{side}_g7'] = len([x for x in hist[t] if (dnum - x[0]) <= 6])
                    row[f'{side}_prev_ot'] = L.get('ot', 0)
                    # road trip / homestand length
                    streak = L['streak'] if L['home'] == (t == h and not g.neutral) else 0
                    row[f'{side}_trip'] = streak + 1
                else:
                    row[f'{side}_rest'] = 4; row[f'{side}_b2b'] = 0; row[f'{side}_travel'] = 0.0; row[f'{side}_tz'] = 0; row[f'{side}_3in4'] = 0; row[f'{side}_g7'] = 0; row[f'{side}_prev_ot'] = 0; row[f'{side}_trip'] = 1
                row[f'{side}_alt_venue'] = vc[3]
                # ----- player availability -----
                ros = team_roster[t]
                gi = team_gi[t]
                cand = {pid: lg for pid, lg in ros.items() if gi - lg <= 12 and P.get(pid, {}).get('team') == t}
                pl = played.get((g.game_id, t))
                val_all = 0.0; miss = 0.0; miss_lag = 0.0; lostmin = 0.0; outs = []
                cand_info = []
                for pid in cand:
                    s = P[pid]
                    r_ = player_rating(s)
                    v = max(r_ - (REPL or 0), 0) * s['mpg'] / 48.0
                    cand_info.append((pid, r_, s['mpg'], v))
                    val_all += v
                    if pl is not None and pid not in pl:
                        miss += v; lostmin += s['mpg']
                        if s.get('missed_last'): miss_lag += v
                        if v > 0.5: outs.append(s['name'])
                row[f'{side}_roster_val'] = val_all; row[f'{side}_miss_val'] = miss; row[f'{side}_miss_lag'] = miss_lag; row[f'{side}_lostmin'] = lostmin
                row[f'{side}_outs'] = '; '.join(outs[:6])
                row[f'{side}_top3'] = sum(sorted([c[3] for c in cand_info], reverse=True)[:3])
                row[f'{side}_avail_val'] = val_all - miss
            out.append(row)
        # ----- update with results of the day -----
        res = tg_by_date.get(d)
        if res is None:
            continue
        for _, r in res.iterrows():
            past.append((dnum, season, ti[r.team_id], ti[r.o_team_id], 1 if r.home == 1 else 0, r.ortg, r.poss))
            f = FF.setdefault(r.team_id, {'_season': season})
            if f['_season'] != season:
                f['_season'] = season; f['_n'] = min(f.get('_n', 0), 5)
            nn = f.get('_n', 0); al = max(1/(nn+1), 1/15)
            for c in ff_cols:
                v = r[c]
                if pd.notna(v): f[c] = v if c not in f else f[c] + al*(v - f[c])
            f['_n'] = nn + 1
        if cur_season != season:
            # season carry-over for Elo
            for t in tids: elo[t] = 0.75*elo[t] + 0.25*1505
            cur_season = season
        for _, g in day[day.completed].iterrows():
            hs_, as_ = pd.to_numeric(g.home_score, errors='coerce'), pd.to_numeric(g.away_score, errors='coerce')
            if pd.isna(hs_) or pd.isna(as_): continue
            h, a = g.home_id, g.away_id
            hfa = 0 if g.neutral else 70
            dif = elo[h] + hfa - elo[a]
            pexp = 1/(1 + 10**(-dif/400)); mov = abs(hs_ - as_); hw = int(hs_ > as_)
            k = 20 * ((mov + 3)**0.8) / (7.5 + 0.006*(dif if hw else -dif))
            elo[h] += k*(hw - pexp); elo[a] -= k*(hw - pexp)
            ot = int(pd.to_numeric(g.status_period, errors='coerce') > 4) if 'status_period' in g else 0
            for t, w_, m_, isH in ((h, hw, hs_-as_, 1), (a, 1-hw, as_-hs_, 0)):
                home_flag = bool(isH and not g.neutral)
                L = last.get(t)
                streak = (L['streak'] + 1) if (L and L['home'] == home_flag and L['season'] == season) else 1
                last[t] = {'date': d, 'city': g.venue_city, 'season': season, 'home': home_flag, 'streak': streak, 'ot': ot}
                hist[t].append((dnum, season, w_, m_))
                team_gi[t] += 1
            # players
            gpb = pb_by_game.get(g.game_id)
            for t in (h, a):
                pl = set() if gpb is None else set(gpb[gpb.team_id == t].athlete_id)
                # mark missed for roster candidates
                for pid in list(team_roster[t]):
                    if P.get(pid, {}).get('team') == t and pid not in pl:
                        P[pid]['missed_last'] = True
                        P[pid]['mpg'] *= 0.97  # slow fade for long absences
            if gpb is not None:
                for _, p in gpb.iterrows():
                    pid = p.athlete_id; t = p.team_id
                    s = P.get(pid)
                    if s is None:
                        s = P[pid] = {'n': 0.0, 'gs36': 0.0, 'pm36': 0.0, 'mpg': 0.0, 'wmin': 0.0, 'season': season, 'name': p.athlete_display_name,
                                      'pts': 0, 'reb': 0, 'ast': 0, 'fg3': 0, 'stl': 0, 'blk': 0, 'tov': 0, 'pos': p.athlete_position_abbreviation}
                    if s['season'] != season:
                        s['wmin'] *= 0.5; s['n'] *= 0.5; s['season'] = season
                    dec = 0.5 ** (1/PH)
                    mn = p['min']
                    s['wmin'] = s['wmin']*dec + mn
                    a_ = mn / s['wmin']
                    s['gs36'] += a_*(36*p.gs/mn - s['gs36']) if mn >= 1 else 0
                    s['pm36'] += a_*(36*p.pm/mn - s['pm36']) if mn >= 1 else 0
                    b_ = 1 - dec if s['n'] > 3 else 1/(s['n'] + 1)
                    for kk, cc in (('mpg','min'),('pts','points'),('reb','rebounds'),('ast','assists'),('fg3','three_point_field_goals_made'),('stl','steals'),('blk','blocks'),('tov','turnovers')):
                        s[kk] += b_*(p[cc] - s[kk])
                    s['n'] += 1; s['team'] = t; s['name'] = p.athlete_display_name; s['missed_last'] = False; s['pos'] = p.athlete_position_abbreviation
                    team_roster[t][pid] = team_gi[t]
        # replacement level: 20th percentile rating among players with meaningful minutes
        if REPL is None or np.random.rand() < 0.05:
            rs = [player_rating(s) for s in P.values() if s['mpg'] >= 10 and s['n'] >= 10]
            if len(rs) > 50: REPL = float(np.percentile(rs, 20))
    feats = pd.DataFrame(out)
    res = sch[['game_id','home_score','away_score','home_abbreviation','away_abbreviation','status_period']].copy()
    feats = feats.merge(res, on='game_id', how='left')
    return feats, P, teams, sch, REPL, team_roster, team_gi

def player_rating(s):
    # shrink toward a low prior (gs36 ~ 9, pm36 ~ -1) by minutes sample
    k = s['wmin'] / (s['wmin'] + 250.0)
    gs = k*s['gs36'] + (1-k)*9.0
    pm = k*s['pm36'] + (1-k)*(-1.0)
    return gs + 0.35*pm

if __name__ == '__main__':
    import pickle, time
    t0 = time.time()
    feats, P, teams, sch, REPL, roster, gi = build()
    feats.to_parquet(WORK + '/features.parquet')
    pickle.dump({'P': P, 'REPL': REPL, 'roster': roster, 'gi': gi}, open(WORK + '/players_state.pkl', 'wb'))
    print(feats.shape, 'REPL', REPL, time.time()-t0)
