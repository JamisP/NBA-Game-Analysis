"""Train sub-models A-E on 2015-2022, tune on 2023-24, refit on 2015-2024, freeze, evaluate on 2025-2027 holdout."""
import pandas as pd, numpy as np, json, pickle
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
DATA = _os.environ.get('NBA_DATA', _os.path.join(_ROOT, 'data'))
RAW = _os.path.join(DATA, 'raw'); JSONDIR = _os.path.join(DATA, 'json')
WORK = _os.environ.get('NBA_WORK', _os.path.join(DATA, 'work')); _os.makedirs(WORK, exist_ok=True)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

F = pd.read_parquet(WORK + '/features.parquet')
O = pd.read_csv(WORK + '/odds_refs.csv', dtype={'game_id': str})

def prep(F):
    d = F.copy()
    d['hfa'] = 1 - d.neutral
    d['elo_d'] = (d.h_elo - d.a_elo)/100
    d['wpct_d'] = d.h_wpct - d.a_wpct
    d['l10_d'] = d.h_l10_margin - d.a_l10_margin
    d['net_d'] = d.h_net - d.a_net
    d['off_mu'] = (d.h_ortg - d.a_drtg) - (d.a_ortg - d.h_drtg)
    d['efg_d'] = (d.h_efg - d.h_o_efg) - (d.a_efg - d.a_o_efg)
    d['tov_d'] = (d.h_o_tovr - d.h_tovr) - (d.a_o_tovr - d.a_tovr)
    d['reb_d'] = (d.h_orbr + d.h_drbr) - (d.a_orbr + d.a_drbr)
    d['ftr_d'] = (d.h_ftr - d.h_o_ftr) - (d.a_ftr - d.a_o_ftr)
    d['avail_d'] = d.h_avail_val - d.a_avail_val
    d['miss_d'] = d.h_miss_val - d.a_miss_val
    d['misslag_d'] = d.h_miss_lag - d.a_miss_lag
    d['top3_d'] = d.h_top3 - d.a_top3
    d['lostmin_d'] = (d.h_lostmin - d.a_lostmin)/48
    d['rest_d'] = d.h_rest - d.a_rest
    d['b2b_h'] = d.h_b2b; d['b2b_a'] = d.a_b2b
    d['dens_d'] = d.h_3in4 - d.a_3in4
    d['g7_d'] = d.h_g7 - d.a_g7
    d['travel_a'] = d.a_travel/1000; d['travel_h'] = d.h_travel/1000
    d['tz_a'] = d.a_tz.abs(); d['tz_east_a'] = (d.a_tz > 0).astype(int)*d.a_tz
    d['alt_a'] = ((d.a_alt_venue > 1000) & (d.neutral == 0)).astype(int)
    d['trip_a'] = d.a_trip.clip(upper=6); d['stand_h'] = d.h_trip.clip(upper=6)
    d['ot_d'] = d.h_prev_ot - d.a_prev_ot
    d['early'] = (np.minimum(d.h_gp, d.a_gp) < 10).astype(int)
    d['y'] = (d.home_score.astype(float) > d.away_score.astype(float)).astype(float)
    d.loc[d.home_score.isna() | (d.completed == 0), 'y'] = np.nan
    d['margin'] = d.home_score.astype(float) - d.away_score.astype(float)
    d['total'] = d.home_score.astype(float) + d.away_score.astype(float)
    d['pace_sum'] = d.h_pace + d.a_pace
    d['eff_sum'] = d.h_ortg + d.a_ortg + d.h_drtg + d.a_drtg
    return d

SETS = {
 'A': ['hfa','elo_d','wpct_d','l10_d'],
 'B': ['hfa','net_d','efg_d','tov_d','reb_d','ftr_d'],
 'C': ['hfa','avail_d','miss_d','top3_d','lostmin_d'],
 'D': ['hfa','rest_d','b2b_h','b2b_a','dens_d','g7_d','travel_a','travel_h','tz_a','tz_east_a','alt_a','trip_a','stand_h','ot_d'],
}
SETS['E'] = list(dict.fromkeys(SETS['A'] + SETS['B'] + SETS['C'] + SETS['D']))
NAMES = {'A': 'A · Traditional', 'B': 'B · Efficiency', 'C': 'C · Players & availability', 'D': 'D · Context', 'E': 'E · Ensemble', 'mkt': 'Market'}

def brier(p, y): return float(np.mean((p - y)**2))
def logloss(p, y): p = np.clip(p, 1e-6, 1-1e-6); return float(-np.mean(y*np.log(p) + (1-y)*np.log(1-p)))

class M:
    def __init__(s, cols, C):
        s.cols, s.C = cols, C
    def fit(s, d):
        s.sc = StandardScaler().fit(d[s.cols].fillna(0)); X = s.sc.transform(d[s.cols].fillna(0))
        s.m = LogisticRegression(C=s.C, max_iter=2000).fit(X, d.y); return s
    def p(s, d): return s.m.predict_proba(s.sc.transform(d[s.cols].fillna(0)))[:, 1]
    def logit_parts(s, d):
        X = s.sc.transform(d[s.cols].fillna(0)); return X*s.m.coef_[0]

def run():
    d = prep(F)
    d = d[(d.season >= 2015)]
    done = d[d.y.notna()]
    tr = done[done.season <= 2022]; va = done[done.season.isin([2023, 2024])]
    Cs = [0.0005, 0.001, 0.002, 0.003, 0.005, 0.01, 0.03, 0.1, 0.3, 1.0]
    best = {}
    valid = []
    for k, cols in SETS.items():
        res = [(brier(M(cols, C).fit(tr).p(va), va.y), C) for C in Cs]
        b, C = min(res); best[k] = C
        m = M(cols, C).fit(tr); p = m.p(va)
        valid.append({'key': k, 'n': len(va), 'acc': float(np.mean((p > .5) == va.y)), 'brier': brier(p, va.y), 'C': C})
    # refit on 2015-2024, freeze
    trf = done[done.season <= 2024]
    models = {k: M(cols, best[k]).fit(trf) for k, cols in SETS.items()}
    # margin + total models (ridge)
    rm = Ridge(alpha=10).fit(StandardScaler().fit(trf[SETS['E']].fillna(0)).transform(trf[SETS['E']].fillna(0)), trf.margin)
    scm = StandardScaler().fit(trf[SETS['E']].fillna(0))
    rm = Ridge(alpha=10).fit(scm.transform(trf[SETS['E']].fillna(0)), trf.margin)
    tcols = ['pace_sum','eff_sum','hfa','b2b_h','b2b_a','alt_a','miss_d','early']
    trf2 = trf.assign(missum=trf.h_miss_val + trf.a_miss_val)
    tcols = tcols + ['missum']
    sct = StandardScaler().fit(trf2[tcols].fillna(0))
    # totals drift upward across seasons: model season-relative total using last-season league average as offset
    lg = done.groupby('season').total.mean().to_dict()
    rt = Ridge(alpha=10).fit(sct.transform(trf2[tcols].fillna(0)), trf2.total)
    resid_sd = float(np.std(trf.margin - rm.predict(scm.transform(trf[SETS['E']].fillna(0)))))
    pickle.dump({'models': models, 'rm': rm, 'scm': scm, 'rt': rt, 'sct': sct, 'tcols': tcols, 'resid_sd': resid_sd, 'best': best}, open(WORK + '/frozen.pkl', 'wb'))
    return d, done, models, rm, scm, rt, sct, tcols, resid_sd, valid, best, trf

if __name__ == '__main__':
    d, done, models, rm, scm, rt, sct, tcols, resid_sd, valid, best, trf = run()
    print('best C', best, 'resid_sd', resid_sd)
    ho = done[done.season >= 2025]
    for k, m in models.items():
        p = m.p(ho); print(k, len(ho), round(float(np.mean((p > .5) == ho.y)), 4), round(brier(p, ho.y), 4))
    print(valid)
