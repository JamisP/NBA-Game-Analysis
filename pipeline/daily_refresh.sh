#!/bin/sh
# Daily NBA refresh. Usage: daily_refresh.sh YYYY-MM-DD,YYYY-MM-DD "<injury pull label>"
# Expects /tmp/nbawork/live/injuries_<first date>.txt and odds_<first date>.json written beforehand.
set -e
export NBA_DATA=/tmp/nbadata NBA_WORK=/tmp/nbawork  # folders the pipeline scripts use in the Claude workspace
PF=/mnt/project-files/nba
mkdir -p /tmp/nbadata/raw /tmp/nbadata/json /tmp/nbawork/live /tmp/nbawork/site /home/claude/nba_site
pip install -q pyarrow scikit-learn >/dev/null 2>&1 || true
cp $PF/pipeline/*.py /tmp/nbawork/
[ -s /tmp/nbawork/odds_refs.csv ] || cp $PF/models/v1_0/odds_refs.csv /tmp/nbawork/
[ -s /tmp/nbawork/site/index.html ] || cp $PF/models/v1_0/index.html /tmp/nbawork/site/
B=https://github.com/sportsdataverse/sportsdataverse-data/releases/download
cd /tmp/nbadata/raw
for s in $(seq 2014 2026); do for f in espn_nba_team_boxscores/team_box_$s espn_nba_schedules/nba_schedule_$s espn_nba_player_boxscores/player_box_$s; do [ -s $(basename $f).parquet ] || curl -sfL -o $(basename $f).parquet -m 120 "$B/$f.parquet"; done; done
for f in espn_nba_team_boxscores/team_box_2027 espn_nba_schedules/nba_schedule_2027 espn_nba_player_boxscores/player_box_2027; do curl -sfL -o $(basename $f).parquet.new -m 120 "$B/$f.parquet" && mv $(basename $f).parquet.new $(basename $f).parquet; done
# new completed-game summaries (lines + referees)
python3 -I -c "
import pandas as pd
d=pd.read_parquet('/tmp/nbadata/raw/nba_schedule_2027.parquet'); d=d[d.status_type_completed.astype(bool)]
o=set(pd.read_csv('/tmp/nbawork/odds_refs.csv',dtype={'game_id':str}).game_id)
open('/tmp/nbadata/new_ids.txt','w').write('\n'.join(x for x in d.game_id.astype(str) if x not in o))"
cd /tmp/nbadata/json
cat /tmp/nbadata/new_ids.txt | xargs -P 16 -I{} sh -c '[ -s {}.json ] || curl -sfL -m 60 -o {}.json https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-raw/main/nba/json/raw/{}.json' || true
cd /tmp/nbawork
python3 -I - <<'PY'
import pandas as pd, subprocess, os
old = pd.read_csv('/tmp/nbawork/odds_refs.csv', dtype={'game_id': str})
subprocess.run(['python3','-I','/tmp/nbawork/extract_odds.py'], check=True)   # rewrites odds_refs.csv from all json present
new = pd.read_csv('/tmp/nbawork/odds_refs.csv', dtype={'game_id': str})
m = pd.concat([new, old[~old.game_id.isin(new.game_id)]])
m.to_csv('/tmp/nbawork/odds_refs.csv', index=False); print('odds rows', len(m))
PY
python3 -I features.py
D1=$(echo $1 | cut -d, -f1)
LIVE_DATES=$1 INJ=/tmp/nbawork/live/injuries_$D1.txt ODDS=/tmp/nbawork/live/odds_$D1.json INJ_PULL="$2" LOCKDIR=$PF/locks python3 -I build_data.py > /tmp/nbawork/final.log 2>&1 || { tail -20 /tmp/nbawork/final.log; exit 1; }
cp /tmp/nbawork/data.json /tmp/nbawork/site/data.json
cp /tmp/nbawork/site/index.html /tmp/nbawork/site/data.json /home/claude/nba_site/
cp /tmp/nbawork/odds_refs.csv $PF/models/v1_0/odds_refs.csv
cp /tmp/nbawork/live/*_$D1.* $PF/live/
grep -A20 "^ok" /tmp/nbawork/final.log | head -25
