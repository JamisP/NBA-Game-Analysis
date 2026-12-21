function renderMvm(){
  const gs=games().filter(g=>g.mkt!=null).sort((a,b)=>Math.abs(b.E-b.mkt)-Math.abs(a.E-a.mkt));
  $('mvmDay').textContent=fmtDay(day);
  $('mvmBody').innerHTML=gs.length?gs.map(g=>{const gap=g.E-g.mkt,side=gap>=0?g.home:g.away;return`<tr><td>${esc(g.away)} at ${esc(g.home)}</td><td>${pct(g.E,1)}</td><td>${pct(g.mkt,1)}</td><td class="${Math.abs(gap)>=.08?'warn':''}">${sgn(gap*100,1)} pts</td><td>${sgn(g.margin)}</td><td>${sgn(g.spread)}</td><td>${n(g.total,1)}</td><td>${g.total_line??'—'}</td><td class="l">${esc(side)} more than market</td></tr>`}).join(''):'<tr><td colspan="9" class="muted">No lines posted yet for this date.</td></tr>';
}
function renderLab(){
  $('labBody').innerHTML=games().map(g=>`<tr><td>${esc(g.away)} at ${esc(g.home)}</td><td>${esc(g.time)}</td><td>${pct(g.A,1)}</td><td>${pct(g.B,1)}</td><td>${pct(g.C,1)}</td><td>${pct(g.D,1)}</td><td><strong>${pct(g.E,1)}</strong></td><td>${pct(g.elo,1)}</td><td>${pct(g.mkt,1)}</td><td>${esc(g.away)} ${g.ap} – ${esc(g.home)} ${g.hp}</td></tr>`).join('');
}
function copyLab(){
  const t='game_id,date,tip_et,away,home,A,B,C,D,E,elo,market,proj_away,proj_home\n'+D.slate.map(g=>[g.id,g.date,g.time,g.away,g.home,g.A,g.B,g.C,g.D,g.E,g.elo,g.mkt??'',g.ap,g.hp].join(',')).join('\n');
  navigator.clipboard.writeText(t).then(()=>$('copyMsg').textContent='Copied '+D.slate.length+' games.',()=>$('copyMsg').textContent='Copy was blocked by the browser.');
}
function renderTeams(){
  const k=$('teamSort').value,asc=k==='drtg';
  const ts=[...D.teams].sort((a,b)=>asc?a[k]-b[k]:b[k]-a[k]);
  const c=(t,v,r,p)=>`${p?pct(t[v],1):n(t[v],1)} <span class="${t[r]<=8?'good':t[r]>=23?'bad':'muted'}">(${t[r]})</span>`;
  $('teamBody').innerHTML=ts.map(t=>`<tr><td><span class="tm">${badge(t.team)}${esc(t.team)}</span></td><td>${t.w}-${t.l}</td><td>${esc(t.l10)}</td><td><strong>${sgn(t.net,1)}</strong></td><td>${c(t,'ortg','ortg_rk')}</td><td>${c(t,'drtg','drtg_rk')}</td><td>${c(t,'pace','pace_rk')}</td><td>${c(t,'efg','efg_rk',1)}</td><td>${c(t,'o_efg','o_efg_rk',1)}</td><td>${c(t,'tovr','tovr_rk',1)}</td><td>${c(t,'orbr','orbr_rk',1)}</td><td>${c(t,'drbr','drbr_rk',1)}</td><td>${pct(t.tpar,1)}</td><td>${Math.round(t.elo)} <span class="muted">(${t.elo_rk})</span></td><td class="${t.miss_val>=3?'bad':''}">${n(t.miss_val,1)}${t.out_n?` <span class="muted">(${t.out_n})</span>`:''}</td></tr>`).join('');
}
function renderPlayers(){
  const q=$('plQ').value.toLowerCase(),k=$('plSort').value;
  const ps=D.players.filter(p=>!q||(p.name+' '+p.team).toLowerCase().includes(q)).sort((a,b)=>b[k]-a[k]);
  $('plBody').innerHTML=ps.map(p=>`<tr><td><strong>${esc(p.name)}</strong></td><td class="l">${esc(p.team)}</td><td class="l">${esc(p.pos)}</td><td><strong>${n(p.val,2)}</strong></td><td>${n(p.rating,1)}</td><td>${n(p.mpg,1)}</td><td>${n(p.pts,1)}</td><td>${n(p.reb,1)}</td><td>${n(p.ast,1)}</td><td>${n(p.fg3,1)}</td><td>${n(p.stl,1)}</td><td>${n(p.blk,1)}</td><td class="l">${p.status?`<span class="pill ${p.p_play===0?'out':'alert'}">${esc(p.status)}</span>`:''}</td></tr>`).join('');
}
function renderAvail(){
  if(!$('avTeam').options[1])$('avTeam').innerHTML+=D.teams.map(t=>t.team).sort().map(t=>`<option>${esc(t)}</option>`).join('');
  $('avStamp').textContent='Pulled '+D.injury_pull;
  const tf=$('avTeam').value,rows=[];
  const seen=new Set();
  D.slate.forEach(g=>[['a',g.away],['h',g.home]].forEach(([s,t])=>{if(seen.has(t))return;seen.add(t);g.side[s].out.forEach(o=>rows.push({t,...o}))}));
  const rs=rows.filter(r=>(!tf||r.t===tf)&&(r.val>0.05||r.mpg>=12)).sort((a,b)=>(b.val*(1-b.p))-(a.val*(1-a.p)));
  $('avBody').innerHTML=rs.length?rs.map(r=>`<tr><td class="l"><span class="tm">${badge(r.t)}${esc(r.t)}</span></td><td class="l"><strong>${esc(r.name)}</strong></td><td class="l"><span class="pill ${r.p===0?'out':'alert'}">${esc(r.status)}</span></td><td class="${r.p<.35?'bad':'warn'}">${pct(r.p)}</td><td>${n(r.val,2)}</td><td>${n(r.mpg,0)}</td><td class="l" style="white-space:normal">${esc(r.note)}</td></tr>`).join(''):'<tr><td colspan="7" class="muted">No rotation players listed for teams on the next two slates.</td></tr>';
  $('atBody').innerHTML=D.avail_test.map(r=>`<tr><td class="l">${esc(r.label)}</td><td>${n(r.brier,4)}</td><td>${pct(r.acc,1)}</td><td class="warn">${sgn(r.gap,4)}</td></tr>`).join('');
  $('atNote').textContent='Player availability is the single most valuable input, but its backtest value assumes we know exactly who sits. Live, the injury report gets most of the way there; the middle row (only absences already visible a game earlier) is the floor. Late scratches and rest nights are where the market will keep an edge, so forecasts should be re-run close to tip-off.';
}
function renderHistory(){
  const q=$('histQ').value.toLowerCase(),s=$('histSeason').value;
  const rows=D.history.filter(g=>(!s||g.season==s)&&(!q||`${g.away} ${g.home} ${g.date}`.toLowerCase().includes(q)));
  const pick=(p,g)=>{const t=p>=.5?g.home:g.away,won=(p>=.5)===(g.hs>g.as_);return`<span class="${won?'good':'bad'}">${esc(t)} ${won?'✓':'✗'}</span>`};
  $('histBody').innerHTML=rows.slice(0,400).map(g=>`<tr><td>${g.date}${g.po?' · playoffs':''}</td><td class="l">${esc(g.away)} at ${esc(g.home)}</td><td>${g.as_}–${g.hs}</td><td>${pct(g.E,1)}</td><td>${pct(g.mkt,1)}</td><td class="l">${pick(g.E,g)}</td><td class="l">${g.mkt!=null?pick(g.mkt,g):'—'}</td></tr>`).join('');
  $('histCount').textContent=`${rows.length.toLocaleString()} games${rows.length>400?' (first 400 shown; filter to narrow)':''}`;
}
function renderPerf(){
  const mx=Math.max(...D.factors.map(f=>f.alone_gain));
  $('facBody').innerHTML=D.factors.map(f=>`<tr><td>${esc(f.factor)}</td><td class="l">${esc(f.prior)}</td><td>${(f.alone_gain*1000).toFixed(1)}</td><td><span class="bar" style="width:120px"><span style="width:${Math.max(0,f.alone_gain/mx*100)}%"></span></span></td><td class="${f.drop_cost>0.0005?'good':'muted'}">${sgn(f.drop_cost*1000,1)}</td></tr>`).join('');
  $('facNote').textContent='Reading it: player availability is the one input the others cannot replace (dropping it costs the most by far), which matches your "very high" ranking. Team strength measures (Elo, net rating, four factors) predict well alone but mostly repeat each other. Rest and back-to-backs add a small, real amount. Travel distance, time zones and altitude add nothing measurable once rest is counted, the same result as hockey; they stay on screen as context.';
  $('ctxBody').innerHTML=D.ctx.map(c=>`<tr><td class="l">${esc(c.label)}</td><td>${c.n.toLocaleString()}</td><td>${pct(c.home_win,1)}</td><td>${pct(c.expected,1)}</td><td class="${Math.abs(c.diff)>2*c.se?(c.diff>0?'good':'bad'):'muted'}">${sgn(c.diff*100,1)} pts <span class="muted">(±${(c.se*100).toFixed(1)})</span></td></tr>`).join('');
  const by={};D.seasons.forEach(r=>{(by[r.season]??={})[r.key]=r});
  $('seasBody').innerHTML=Object.entries(by).map(([s,r])=>`<tr><td>${SN[s]||s}</td><td>${r.E.n}</td>${['A','B','C','D','E','mkt'].map(k=>`<td>${r[k].n?pct(r[k].acc,1)+`<div class="muted">${n(r[k].brier)}</div>`:'<span class="muted">no lines</span>'}</td>`).join('')}</tr>`).join('');
  const nm={A:'A · Traditional',B:'B · Efficiency',C:'C · Players & availability',D:'D · Context',E:'E · Ensemble'};
  $('valBody').innerHTML=D.valid.map(r=>`<tr><td>${nm[r.key]}</td><td>${r.n}</td><td>${pct(r.acc,1)}</td><td>${n(r.brier)}</td></tr>`).join('');
  $('calBody').innerHTML=D.calib.map(c=>`<tr><td>${c.bin}</td><td>${c.n}</td><td>${pct(c.pred,1)}</td><td class="${Math.abs(c.actual-c.pred)>.06?'warn':''}">${pct(c.actual,1)}</td></tr>`).join('');
  $('hcaBody').innerHTML=[...D.hca].reverse().map(h=>`<tr><td>${h.season-1}–${String(h.season).slice(2)}</td><td>${h.n}</td><td>${pct(h.home_win,1)}</td></tr>`).join('');
  $('atsBody').innerHTML=D.ats.map(a=>`<tr><td>${a.threshold?a.threshold+'+ points':'any amount'}</td><td>${a.n}</td><td>${a.w}-${a.l}</td><td class="${a.pct>.524?'good':'bad'}">${pct(a.pct,1)}</td></tr>`).join('');
  const b=D.bets,bl=D.bets_blend,m=x=>`<span class="${x>=0?'good':'bad'}">${x>=0?'+':'−'}$${Math.abs(x).toFixed(2)}</span>`;
  $('betLine').innerHTML=`Paper moneyline bets, model E edge ≥ 3 points: <strong>${b.w}-${b.l}</strong>, ${m(b.profit)} on $${b.n} staked. Blended 70/30 plan: <strong>${bl.w}-${bl.l}</strong>, ${m(bl.profit)} on $${bl.n} staked.`;
  const co=Object.entries(D.coefs).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])),cm=Math.max(...co.map(c=>Math.abs(c[1])));
  const lab={hfa:'Home court',elo_d:'Elo difference',wpct_d:'Win %',l10_d:'Last-10 margin',net_d:'Net rating',efg_d:'Shooting (eFG) net',tov_d:'Turnover net',reb_d:'Rebounding net',ftr_d:'Free-throw rate net',avail_d:'Talent available',miss_d:'Talent missing',top3_d:'Top-3 player strength',lostmin_d:'Rotation minutes lost',rest_d:'Rest days',b2b_h:'Home back-to-back',b2b_a:'Away back-to-back',dens_d:'3 games in 4 nights',g7_d:'Games in last 7 days',travel_a:'Away travel',travel_h:'Home travel',tz_a:'Time zones crossed',tz_east_a:'Eastward time zones',alt_a:'Altitude (visitors)',trip_a:'Road trip length',stand_h:'Homestand length',ot_d:'Overtime last game'};
  $('coefBars').innerHTML=co.map(([k,v])=>`<span>${esc(lab[k]||k)}</span><span class="track"><span class="mid"></span><i style="${v>=0?`left:50%;width:${v/cm*50}%`:`right:50%;width:${-v/cm*50}%`};background:${v>=0?'var(--accent)':'var(--bad)'}"></i></span><span style="text-align:right">${sgn(v,3)}</span>`).join('');
}
function renderData(){
  $('method').innerHTML=`<p>Every game since 2013–14 is replayed in date order. Before each tip-off the model sees only what was known then: opponent-adjusted offensive and defensive ratings per 100 possessions (weighted ridge regression, recent games count more), the four factors, a margin-of-victory Elo, win % and last-10 margin, player ratings built from box scores and on-court plus-minus, the talent each team is missing, rest, back-to-backs, schedule density, travel distance, time zones, altitude and road-trip length. Four logistic sub-models (A–D) and an all-input ensemble (E) were fit on 2014–15 to 2021–22, regularisation was chosen on 2022–23 and 2023–24, then all models were refit on 2014–15 to 2023–24 (${D.n_train.toLocaleString()} games) and frozen. Projected margins come from a ridge regression on the same inputs (typical miss ${D.resid_sd.toFixed(1)} points); totals from pace and efficiency.</p>
  <p>Each forecast run is appended to a timestamped lock file (nba/locks/forecast_locks.csv in the project folder) and never edited, so live records can be scored against the market the same way as the NHL and NFL models.</p>`;
  $('gaps').innerHTML=['Historical player absences come from who actually played. Live forecasts use the injury report, which misses late scratches and rest decisions; the Injuries tab measures how much that costs.','Market lines for 2024–25 are not in the free summaries, and about 20% of 2025–26 games have none; the market comparison uses the games that do.','Player ratings are a box-score composite, not EPM, DARKO or LEBRON. Those are the obvious upgrade to test next.','Referee crews are stored for every game since 2022–23 but are not modelled yet; nightly assignments post at 9 AM ET on official.nba.com, which the workspace cannot reach.','Shot quality, tracking, play-type and lineup data (NBA.com, PBP Stats) are blocked from this workspace and would need to be pulled through your computer.','Player projections are simple recent averages, not yet backtested.'].map(x=>`<li>${esc(x)}</li>`).join('');
}