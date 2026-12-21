import json,os,sys,glob,csv
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
DATA = _os.environ.get('NBA_DATA', _os.path.join(_ROOT, 'data'))
RAW = _os.path.join(DATA, 'raw'); JSONDIR = _os.path.join(DATA, 'json')
WORK = _os.environ.get('NBA_WORK', _os.path.join(DATA, 'work')); _os.makedirs(WORK, exist_ok=True)
rows=[]
for f in glob.glob(JSONDIR + '/*.json'):
    gid=os.path.basename(f)[:-5]
    try: j=json.load(open(f))
    except Exception: continue
    pc=j.get('pickcenter') or []
    o=None
    for p in pc:
        if p.get('provider',{}).get('name') in ('DraftKings','ESPN BET','consensus','Caesars Sportsbook','William Hill'):
            o=p;break
    if o is None and pc: o=pc[0]
    offs=[x.get('displayName') for x in (j.get('gameInfo',{}).get('officials') or [])]
    r={'game_id':gid,'provider':o['provider']['name'] if o else None,
       'spread':o.get('spread') if o else None,'total':o.get('overUnder') if o else None,
       'home_ml':(o.get('homeTeamOdds') or {}).get('moneyLine') if o else None,
       'away_ml':(o.get('awayTeamOdds') or {}).get('moneyLine') if o else None,
       'details':o.get('details') if o else None,
       'home_fav':(o.get('homeTeamOdds') or {}).get('favorite') if o else None,
       'ref1':offs[0] if len(offs)>0 else None,'ref2':offs[1] if len(offs)>1 else None,'ref3':offs[2] if len(offs)>2 else None}
    rows.append(r)
w=csv.DictWriter(open(WORK + '/odds_refs.csv','w'),fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
print(len(rows))
