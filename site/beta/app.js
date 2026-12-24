{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(x,d=0)=>x==null?'—':(x*100).toFixed(d)+'%';
const n=(x,d=3)=>x==null?'—':(+x).toFixed(d);
const sgn=(x,d=1)=>x==null?'—':(x>0?'+':'')+(+x).toFixed(d);
let D,COL={},day,sortBy='time',cur=null,gameTab='why',howTab='score',T={},FORM={},K=0.05;
const barCol=t=>{const c=COL[t]||'#6d8299';const v=parseInt(c.slice(1),16),l=(v>>16)*.3+((v>>8)&255)*.59+(v&255)*.11;return l<70?'#8fb4d6':c};
const badge=(t,c='')=>`<span class="badge ${c}" style="background:${COL[t]||'#334'}">${esc(t)}</span>`;
const fmtDay=d=>new Date(d+'T12:00:00').toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'});
const SN={2025:'2024–25',2026:'2025–26',2027:'2026–27'};
const logit=p=>Math.log(p/(1-p)), inv=x=>1/(1+Math.exp(-x));
const ord=k=>k+(['th','st','nd','rd'][(k%100-20)%10]||['th','st','nd','rd'][k%100]||'th');
const todayET=()=>new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});
const NAME={'Home court':'Home court','Elo & record':'Record and form','Net rating':'Net rating','Four factors':'Shooting and possessions','Player availability':'Who is playing','Rest & schedule':'Rest and schedule','Travel & altitude':'Travel and altitude'};
const nm=k=>NAME[k]||k;
const FNAME={'Elo rating':'Elo rating','Win % and recent margin':'Record and recent margin','Opponent-adjusted net rating':'Net rating','Four factors (shooting, turnovers, rebounding, free throws)':'Shooting and possessions','Player availability (who is out)':'Who is playing','Rest and back-to-backs':'Rest and back-to-backs','Travel and time zones':'Travel and time zones','Altitude (Denver, Utah)':'Altitude','Road trip / homestand length':'Road trip length'};
const size=v=>{v=Math.abs(v);return v>=.3?'Big edge':v>=.12?'Clear edge':v>=.05?'Small edge':'Slight edge'};
fetch('data.json').then(r=>r.json()).then(d=>{D=d;COL=d.colors;init()}).catch(e=>{$('chips').innerHTML=`<span class="chip alert">Could not load data.json: ${esc(e.message)}</span>`});

function init(){
  T=Object.fromEntries(D.teams.map(t=>[t.team,t]));
  [...D.history].filter(g=>g.season===2027).sort((a,b)=>a.date<b.date?1:-1).forEach(g=>{[[g.home,g.hs,g.as_,g.away],[g.away,g.as_,g.hs,g.home]].forEach(([t,f,a,o])=>{const fm=FORM[t]??=[];if(fm.length<5)fm.push({r:f>a?'W':'L',s:`${f}–${a}`,o,d:g.date})})});
  const ks=D.slate.map(g=>[g.why['Player availability'],g.side.h.avail_val-g.side.a.avail_val]).filter(x=>Math.abs(x[1])>2).map(x=>x[0]/x[1]).sort((a,b)=>a-b);
  if(ks.length)K=ks[Math.floor(ks.length/2)];
  const up=D.stamp.replace(' UTC','Z').replace(' ','T');
  const et=new Date(up).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
  $('chips').innerHTML=[`Updated ${et} ET`,`Games through ${fmtDay(D.data_through)}`,[`Injury report pulled ${D.injury_pull.replace(/^.*\((.*)\)$/,'$1')}; statuses change until tip-off`,1]].map(c=>Array.isArray(c)?`<span class="chip alert">${esc(c[0])}</span>`:`<span class="chip">${esc(c)}</span>`).join('');
  const t=todayET(); day=D.live_dates.find(d=>d>=t)||D.live_dates[D.live_dates.length-1];
  $('daySel').innerHTML=D.live_dates.map(d=>`<option value="${d}">${fmtDay(d)}</option>`).join(''); $('daySel').value=day;
  $('daySel').addEventListener('change',e=>{day=e.target.value;renderToday()});
  $('sortSel').addEventListener('change',e=>{sortBy=e.target.value;renderCards()});
  document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>go(b.dataset.tab)));
  document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>{const[v,s]=b.dataset.go.split(':');howTab=s;go(v)}));
  document.querySelectorAll('[data-how]').forEach(b=>b.addEventListener('click',()=>{howTab=b.dataset.how;renderHowTab();history.replaceState(null,'','#how-'+howTab)}));
  $('backBtn').addEventListener('click',()=>go('today'));
  addEventListener('hashchange',route);
  renderScoreTables(); renderToday(); renderBets(); renderTeams(); renderPlayers(); renderAvail(); renderHistory(); renderPerf(); renderData();
  $('teamSort').addEventListener('change',renderTeams);$('plQ').addEventListener('input',renderPlayers);$('plSort').addEventListener('change',renderPlayers);
  $('avTeam').addEventListener('change',renderAvail);
  $('histQ').addEventListener('input',renderHistory);$('histSeason').addEventListener('change',renderHistory);
  $('copyLab').addEventListener('click',copyLab);
  route();
  addEventListener('claude:export',e=>e.detail.setRows('#cards',D.slate.map(g=>{const f=fav(g);return {Game:`${g.away} at ${g.home}`,Date:g.date,'Tip ET':g.time,Favorite:f.t,'Win chance':pct(f.p,1),Label:label(f.p).t,'Market home':pct(g.mkt,1),'Proj score':`${g.away} ${g.ap} – ${g.home} ${g.hp}`,'Top reasons':top(g,3).map(([k,v])=>`${nm(k)} (${v>=0?g.home:g.away})`).join('; ')}})));
}

// ---------- routing ----------
const OLD={slate:'today',mvm:'how-mvm',lab:'how-lab',history:'how-history',performance:'how-perf',data:'how-data'};
const gid=g=>'game-'+g.id;
function route(){
  let h=location.hash.slice(1)||'today'; h=OLD[h]||h;
  if(h.startsWith('game-')){const g=D.slate.find(x=>gid(x)===h);if(g){cur=g.id;day=g.date;$('daySel').value=day;show('game');renderGame();return}h='today'}
  if(h.startsWith('how-')){howTab=h.slice(4);h='how'}
  show($(h)?h:'today');
}
function go(v){if(v==='how'){show('how');history.replaceState(null,'','#how-'+howTab)}else{show(v);history.replaceState(null,'','#'+v)}scrollTo({top:0})}
function show(v){
  ['today','game','bets','teams','players','avail','how'].forEach(s=>$(s).hidden=s!==v);
  document.querySelectorAll('.nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===v||(v==='game'&&b.dataset.tab==='today')));
  if(v==='how')renderHowTab();
}
function renderHowTab(){
  if(!document.querySelector(`[data-hp="${howTab}"]`))howTab='score';
  document.querySelectorAll('[data-hp]').forEach(p=>p.hidden=p.dataset.hp!==howTab);
  document.querySelectorAll('[data-how]').forEach(b=>{b.classList.toggle('active',b.dataset.how===howTab);b.setAttribute('aria-pressed',b.dataset.how===howTab)});
}

// ---------- helpers ----------
const games=()=>D.slate.filter(g=>g.date===day);
const fav=g=>g.E>=.5?{t:g.home,p:g.E,o:g.away,home:1}:{t:g.away,p:1-g.E,o:g.home,home:0};
const label=p=>p>=.7?{t:'Strong favorite',c:'strong'}:p>=.55?{t:'Lean',c:'lean'}:{t:'Toss-up',c:''};
const top=(g,k)=>Object.entries(g.why).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,k);
const started=g=>{const m=/(\d+):(\d+)\s*(AM|PM)/.exec(g.time||'');if(!m)return g.date<todayET();let h=+m[1]%12+(m[3]==='PM'?12:0);return new Date(`${g.date}T${String(h).padStart(2,'0')}:${m[2]}:00-05:00`)<new Date()};
const rec=t=>T[t]?`${T[t].w}-${T[t].l}`:'';
const mktFor=(g,t)=>g.mkt==null?null:(t===g.home?g.mkt:1-g.mkt);
function gapInfo(g){if(g.mkt==null)return null;const d=g.E-g.mkt;if(Math.abs(d)<.03)return null;return {t:d>0?g.home:g.away,pts:Math.abs(d)*100}}
// Player scenarios: the model counts value × chance of sitting as missing talent
function scen(g,side,pl){ // pl: {name,val,p}
  const sgn1=side==='h'?1:-1, team=side==='h'?g.home:g.away, pT=side==='h'?g.E:1-g.E;
  const sits=inv(logit(g.E)-sgn1*K*pl.val*pl.p), plays=inv(logit(g.E)+sgn1*K*pl.val*(1-pl.p));
  const tS=side==='h'?sits:1-sits, tP=side==='h'?plays:1-plays;
  return {team,name:pl.name,val:pl.val,p:pl.p,status:pl.status,now:pT,ifPlays:tP,ifSits:tS,swing:tP-tS};
}
function doubtful(g){return ['a','h'].flatMap(s=>g.side[s].out.filter(o=>o.p>0&&o.p<1&&o.val>=.5).map(o=>scen(g,s,o)))}
function stars(g){return ['a','h'].map(s=>{const t=s==='h'?g.home:g.away,out=new Set(g.side[s].out.map(o=>o.name));const p=D.players.filter(x=>x.team===t&&!out.has(x.name)).sort((a,b)=>b.val-a.val)[0];return p?scen(g,s,{name:p.name,val:p.val,p:1,status:null}):null}).filter(Boolean)}

// ---------- Today ----------
function renderToday(){
  const gs=games();
  $('slateTitle').textContent=`${fmtDay(day)} · ${gs.length} games`;
  renderGlance(gs); renderScoreCard(); renderCards(); renderStarters(gs); renderFactors(); renderMvm(); renderLab();
}
function renderGlance(gs){
  if(!gs.length){$('glance').innerHTML='<li>No games on this date.</li>';return}
  const fs=gs.map(g=>[g,fav(g)]).sort((a,b)=>b[1].p-a[1].p), out=[];
  const [g1,f1]=fs[0]; out.push(`Most confident pick: <b>${esc(f1.t)}</b> ${f1.home?'vs':'at'} ${esc(f1.o)}, ${pct(f1.p)} to win.`);
  const [g2,f2]=fs[fs.length-1]; out.push(`Closest game: <b>${esc(g2.away)} at ${esc(g2.home)}</b>, ${pct(f2.p)}–${pct(1-f2.p)}.`);
  const withLine=gs.filter(g=>g.mkt!=null).length;
  const gaps=gs.map(g=>[g,gapInfo(g)]).filter(x=>x[1]).sort((a,b)=>b[1].pts-a[1].pts);
  out.push(!withLine?'No betting lines posted yet for this date.':gaps.length?`Biggest disagreement with the betting market: <b>${esc(gaps[0][0].away)} at ${esc(gaps[0][0].home)}</b>. Our model is ${gaps[0][1].pts.toFixed(0)} points higher on ${esc(gaps[0][1].t)}.`:'Our model and the betting market are within 3 points on every game with a line.');
  const dd=gs.flatMap(doubtful).sort((a,b)=>b.val-a.val);
  out.push(dd.length?`Players in doubt who matter most: ${dd.slice(0,3).map(x=>`<b>${esc(x.name)}</b> (${esc(x.team)}, ${pct(x.p)} to play)`).join(', ')}.`:'No key rotation player is listed as day-to-day.');
  $('glance').innerHTML=out.map(x=>`<li>${x}</li>`).join(''); betGlance();
}
function renderScoreCard(){
  const E=D.records.find(r=>r.key==='E'), M=D.records.find(r=>r.key==='mkt'), H=D.holdout.find(r=>r.key==='E'), LL=D.live_locks;
  const wp=r=>r.w/(r.w+r.l);
  const row=(l,a,b)=>`<span>${l}</span><b>${a}</b><b style="font-size:20px;opacity:.8">${b}</b>`;
  const v=H.gap_lo>0?'the betting market was slightly but clearly more accurate':H.gap_hi<0?'our model was clearly more accurate than the betting market':'our model and the betting market were too close to call';
  $('score').innerHTML=`<div class="score"><span class="h"></span><span class="h">Our model</span><span class="h">Betting market</span>
  ${LL?row(`<b style="font-size:inherit">Locked before tip-off</b> (${LL.n} games)`,`${LL.E_w}–${LL.n-LL.E_w}`,`${LL.mkt_w}–${LL.n_mkt-LL.mkt_w}`):''}
  ${row('2026–27 season, picks right',`${E.s2027.w}–${E.s2027.l}`,`${M.s2027.w}–${M.s2027.l}`)}
  ${row('Win rate',pct(wp(E.s2027),1),pct(wp(M.s2027),1))}
  ${row('Last 7 days',`${E.last7.w}–${E.last7.l}`,`${M.last7.w}–${M.last7.l}`)}
  ${row('<abbr title="Brier score: 0.25 is a coin flip, lower is better">Accuracy score</abbr> (lower is better)',n(E.s2027.brier),n(M.s2027.brier))}</div>
  <div class="verdict">Across ${H.n.toLocaleString()} test games with a line, ${v}. When the two picked different winners (${H.disagree} games), our model was right ${H.disagree_model_right} times.${LL?` The ${LL.n} live locked games are too few to judge yet (accuracy score ${n(LL.E_brier)} vs ${n(LL.mkt_brier)}).`:''}</div>
  <p class="muted" style="margin:8px 0 0"><b style="color:var(--ink)">Locked before tip-off:</b> since Dec 17, 2026 every forecast is saved with a timestamp before the game and never edited, then graded on the final score. The season rows use the model frozen before 2024–25, so those games are honest tests too, but they use the absences that actually happened.</p>`;
}
function card(g){
  const f=fav(g), L=label(f.p), gp=gapInfo(g), why=top(g,3), mx=Math.max(.3,...why.map(x=>Math.abs(x[1])));
  const tags=[`<span class="lbl ${L.c}">${L.t}</span>`, gp?`<span class="lbl gap">Model ${gp.pts.toFixed(0)} pts higher on ${esc(gp.t)} than market</span>`:(g.mkt!=null?'<span class="lbl">Market agrees</span>':'<span class="lbl">No line yet</span>')].join(' ');
  return `<button class="card${L.c?'':' quiet'}" data-g="${g.id}" aria-label="Open ${esc(g.away)} at ${esc(g.home)}">
  <div class="ctop"><span>${esc(g.time)} ET</span><span>${tags}</span></div>
  <div class="teams"><span class="tm">${badge(g.away,'sm')}<span>${esc(g.away)} <small>${rec(g.away)}</small></span></span><span class="muted">at</span><span class="tm r"><span>${esc(g.home)} <small>${rec(g.home)}</small></span>${badge(g.home,'sm')}</span></div>
  <div class="teams"><span class="big" style="opacity:${g.E<.5?1:.55}">${pct(1-g.E)}</span><span class="muted">${g.ap}–${g.hp}</span><span class="big" style="text-align:right;opacity:${g.E>=.5?1:.55}">${pct(g.E)}</span></div>
  <div class="probbar"><span style="width:${(1-g.E)*100}%;background:${barCol(g.away)}"></span><span style="flex:1;background:${barCol(g.home)}"></span></div>
  <div class="muted" style="margin-top:2px">Why the model leans</div>
  <div class="mini">${why.map(([k,v])=>{const t=v>=0?g.home:g.away;return `<span>${esc(nm(k))}</span><span class="t"><i style="width:${Math.abs(v)/mx*100}%;background:${barCol(t)}"></i></span><span style="text-align:right">${esc(t)}</span>`}).join('')}</div>
  </button>`;
}
function renderCards(){
  let gs=games();
  if(sortBy==='conf')gs=[...gs].sort((a,b)=>fav(b).p-fav(a).p);
  if(sortBy==='gap')gs=[...gs].sort((a,b)=>Math.abs(b.E-(b.mkt??b.E))-Math.abs(a.E-(a.mkt??a.E)));
  $('cards').innerHTML=gs.length?gs.map(card).join(''):'<p class="muted">No games on this date.</p>';
  $('cards').querySelectorAll('[data-g]').forEach(b=>b.addEventListener('click',()=>openGame(b.dataset.g)));
}
function openGame(id){cur=id;gameTab='why';const g=D.slate.find(x=>x.id===id);history.replaceState(null,'','#'+gid(g));show('game');renderGame();scrollTo({top:0})}
const srow=(s,g,flag)=>`<div class="srow">${badge(s.team,'sm')}<div><b>${esc(s.name)}</b> <span class="muted">value ${n(s.val,1)}</span><div class="muted">${esc(g.away)} at ${esc(g.home)} · ${flag?`${esc(s.status||'listed')}, ${pct(s.p)} chance to play`:'not on the injury report'}</div></div><div style="text-align:right"><span class="delta">${flag?`${pct(s.ifPlays)} plays · ${pct(s.ifSits)} sits`:`${pct(s.now)} → ${pct(s.ifSits)} if he rests`}</span><div class="muted">${esc(s.team)} win chance</div></div></div>`;
function renderStarters(gs){
  const dd=gs.flatMap(g=>doubtful(g).map(s=>[s,g])).sort((a,b)=>b[0].swing-a[0].swing).slice(0,5);
  const st=gs.flatMap(g=>stars(g).map(s=>[s,g])).sort((a,b)=>b[0].swing-a[0].swing).slice(0,Math.max(2,5-dd.length));
  $('starters').innerHTML=(dd.length?`<p class="muted" style="margin:0">Players in doubt, biggest impact first</p>${dd.map(([s,g])=>srow(s,g,1)).join('')}`:'')+
   `<p class="muted" style="margin:${dd.length?'12px':'0'} 0 0">Most star-dependent teams on this date</p>${st.map(([s,g])=>srow(s,g,0)).join('')}`;
}
function renderFactors(){
  const F=[...D.factors].sort((a,b)=>b.alone_gain-a.alone_gain), mx=F[0].alone_gain;
  const word=x=>x>=mx*.5?'Helps a lot':x>=mx*.2?'Helps some':x>0.0005?'Helps a little':'Adds nothing';
  const dropTop=[...D.factors].sort((a,b)=>b.drop_cost-a.drop_cost)[0];
  $('factors').innerHTML=`<div class="hbar">${F.map(f=>`<span>${esc(FNAME[f.factor]||f.factor)}</span><span class="t"><i style="width:${Math.max(1,f.alone_gain/mx*100)}%"></i></span><span class="muted" style="text-align:right">${word(f.alone_gain)}</span>`).join('')}</div>
  <p class="muted" style="margin:10px 0 0">The five strength measures each predict well, but they mostly repeat each other. ${esc(FNAME[dropTop.factor]||dropTop.factor)} is the one input the others cannot replace: dropping it costs the model the most. Rest helps a little; travel, time zones and altitude add nothing measurable once rest is counted.</p>`;
}

// ---------- Game page ----------
function reasonText(k,g,t){
  const o=t===g.home?g.away:g.home, A=T[t]||{}, B=T[o]||{}, sA=t===g.home?g.side.h:g.side.a, sB=t===g.home?g.side.a:g.side.h;
  switch(k){
    case 'Home court':{const h=D.hca[D.hca.length-1];return `${g.home} plays at home${g.neutral?' (neutral site, so this barely counts)':''}. Home teams have won ${pct(h.home_win,1)} of games this season.`}
    case 'Elo & record':return `${t} has the better record and form: ${rec(t)} (last 10: ${A.l10}) against ${o}'s ${rec(o)} (${B.l10}), and the ${ord(A.elo_rk)} Elo rating to ${o}'s ${ord(B.elo_rk)}.`;
    case 'Net rating':return `${t} outscores opponents by ${sgn(A.net,1)} points per 100 possessions (${ord(A.net_rk)} in the league) against ${sgn(B.net,1)} for ${o} (${ord(B.net_rk)}).`;
    case 'Four factors':return `${t} wins the possession battle: shooting ${pct(A.efg,1)} effective FG (${ord(A.efg_rk)}) and allowing ${pct(A.o_efg,1)} (${ord(A.o_efg_rk)}), against ${pct(B.efg,1)} and ${pct(B.o_efg,1)} for ${o}.`;
    case 'Player availability':{const miss=sB.out.filter(x=>x.p<1).sort((a,b)=>b.val*(1-b.p)-a.val*(1-a.p)).slice(0,3);return miss.length&&sB.miss_val>sA.miss_val?`${o} is short-handed: ${miss.map(x=>`${x.name} (${x.status}${x.p>0?`, ${pct(x.p)} to play`:''})`).join(', ')}. That is ${n(sB.miss_val,1)} of its ${n(sB.roster_val,1)} player value missing.`:`${t} has more talent on the floor: ${n(sA.avail_val,1)} in player value available against ${n(sB.avail_val,1)} for ${o}.`}
    case 'Rest & schedule':return `${t} has the schedule edge: ${sA.rest>=4?'3+':sA.rest} day${sA.rest===1?'':'s'} of rest to ${sB.rest>=4?'3+':sB.rest}${sB.b2b?`, and ${o} is on the second night of a back-to-back`:''}${sB.g7>sA.g7?` (${o} has played ${sB.g7} games in 7 days)`:''}.`;
    case 'Travel & altitude':return g.alt_a&&t===g.home?`${o} plays at altitude in ${g.venue}.`:`${o} travelled ${Math.round(sB.travel).toLocaleString()} km to this game${sB.tz?` across ${Math.abs(sB.tz)} time zone${Math.abs(sB.tz)>1?'s':''}`:''}.`;
  }
  return `${nm(k)} favors ${t}.`;
}
function verdict(g){
  const f=fav(g), F=f.t, O=f.o, p=f.p, fs=F===g.home?g.hp:g.ap, os=F===g.home?g.ap:g.hp;
  const strength=p>=.7?'a strong favorite':p>=.55?'a modest favorite':'a slight favorite in what is close to a coin flip';
  const pro=Object.entries(g.why).filter(([k,v])=>(v>=0)===(F===g.home)&&Math.abs(v)>.001).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  const con=Object.entries(g.why).filter(([k,v])=>(v>=0)!==(F===g.home)&&Math.abs(v)>.001).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  const mp=mktFor(g,F); let mk='No betting line is posted yet.';
  if(mp!=null){const d=p-mp;mk=Math.abs(d)<.03?`The betting market agrees, at ${pct(mp)}.`:d>0?`That is ${(d*100).toFixed(0)} points more confident than the betting market (${pct(mp)}); in the NBA that usually means the market has late news on a scratch or rest night.`:`The betting market is even more confident in ${F}, at ${pct(mp)}.`}
  const subs=[g.A,g.B,g.C].map(x=>(x>=.5)===(F===g.home)).filter(Boolean).length;
  const sub=subs===3?'All three main sub-models agree.':`The sub-models split: ${subs} of 3 side with ${F}.`;
  const dd=doubtful(g).filter(s=>s.swing>=.015).sort((a,b)=>b.swing-a.swing).slice(0,2);
  const pl=dd.length?dd.map(s=>`${s.name} (${s.team}) is ${s.status||'listed'}, about ${pct(s.p)} to play: if he plays, ${s.team} is ${pct(s.ifPlays)}; if he sits, ${pct(s.ifSits)}.`).join(' '):(doubtful(g).length?'The day-to-day players listed barely move the forecast.':'No key player on either side is listed as day-to-day.');
  const counter=con.length&&Math.abs(con[0][1])>=.05?` ${O}'s best counter is ${nm(con[0][0]).toLowerCase()}.`:'';
  const list=pro.slice(0,3).map(x=>nm(x[0]).toLowerCase()).join(', ').replace(/, ([^,]*)$/,' and $1');
  return {F,O,p,pro,con,text:`Our model makes ${F} ${strength} ${f.home?'at home against':'at'} ${O}, winning about ${pct(p)} of the time, with a projected score of ${F} ${fs}, ${O} ${os}. ${mk} Most of the edge comes from ${list}.${counter} ${pl} ${sub}`};
}
function renderGame(){
  const g=D.slate.find(x=>x.id===cur); if(!g)return;
  const V=verdict(g), mxp=Math.max(.3,...V.pro.slice(0,3).map(x=>Math.abs(x[1])));
  const h=g.side.h,a=g.side.a;
  const form=t=>(FORM[t]||[]).map(x=>`<span title="${esc(x.d)} vs ${esc(x.o)} ${x.s}" class="${x.r==='W'?'good':'bad'}">${x.r}</span>`).join(' ');
  const tabs=[['why','All factors'],['inj','Who is out & scenarios'],['match','Team matchup'],['proj','Player projections'],['ctx','Schedule & market']];
  let body='';
  if(gameTab==='why'){
    const w=Object.entries(g.why),mx=Math.max(.3,...w.map(x=>Math.abs(x[1])));
    body=`<p class="muted">Each bar is that input group's push on our model, toward ${esc(g.home)} (right) or ${esc(g.away)} (left).</p><div class="why">${w.map(([k,v])=>`<span>${esc(nm(k))}</span><span class="track"><span class="mid"></span><i style="${v>=0?`left:50%;width:${v/mx*50}%`:`right:50%;width:${-v/mx*50}%`};background:${barCol(v>=0?g.home:g.away)}"></i></span><span style="text-align:right">${v>=0?esc(g.home):esc(g.away)} ${Math.abs(v).toFixed(2)}</span>`).join('')}</div>`;
  } else if(gameTab==='match'){
    const th=T[g.home],ta=T[g.away];
    const rows=[['Net rating','net','net_rk',1],['Offensive rating','ortg','ortg_rk',1],['Defensive rating (lower better)','drtg','drtg_rk',1],['Pace','pace','pace_rk',1],['Effective FG%','efg','efg_rk',0],['Opponent eFG%','o_efg','o_efg_rk',0],['Turnover rate','tovr','tovr_rk',0],['Off. rebound %','orbr','orbr_rk',0],['Def. rebound %','drbr','drbr_rk',0],['Elo','elo','elo_rk',2]];
    const v=(t,k,f)=>f===2?Math.round(t[k]):f===1?n(t[k],1):pct(t[k],1);
    body=`<div class="scroll"><table><thead><tr><th>Stat</th><th>${esc(g.away)}</th><th>Rank</th><th>${esc(g.home)}</th><th>Rank</th></tr></thead><tbody>${rows.map(([l,k,r,f])=>`<tr><td>${l}</td><td>${v(ta,k,f)}</td><td class="${ta[r]<=8?'good':ta[r]>=23?'bad':''}">${ta[r]}</td><td>${v(th,k,f)}</td><td class="${th[r]<=8?'good':th[r]>=23?'bad':''}">${th[r]}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted">Records: ${esc(g.away)} ${ta.w}-${ta.l} (last 10 ${ta.l10}), ${esc(g.home)} ${th.w}-${th.l} (last 10 ${th.l10}). Key matchups: ${esc(g.home)} offense (#${th.ortg_rk}) vs ${esc(g.away)} defense (#${ta.drtg_rk}); ${esc(g.away)} offense (#${ta.ortg_rk}) vs ${esc(g.home)} defense (#${th.drtg_rk}).</p>`;
  } else if(gameTab==='inj'){
    const list=(t,s)=>`<div class="tile"><span class="muted">${esc(t)} · talent missing ${n(s.miss_val,1)} of ${n(s.roster_val,1)}</span>${s.out.length?`<table style="margin-top:8px;white-space:normal"><tbody>${s.out.map(o=>`<tr><td class="l"><strong>${esc(o.name)}</strong><div class="muted">${esc(o.note)}</div></td><td><span class="pill ${o.p===0?'out':'alert'}">${esc(o.status)}</span><div class="muted">${pct(o.p)} to play</div></td><td>${n(o.val,2)}<div class="muted">${n(o.mpg,0)} min</div></td></tr>`).join('')}</tbody></table>`:'<p class="muted">No rotation player listed.</p>'}</div>`;
    const sc=[...doubtful(g),...stars(g)];
    body=`<h3 style="margin-top:0">Player scenarios</h3>${sc.map(s=>srow(s,g,s.p<1)).join('')}<p class="muted">Approximate: re-runs our model with that player's value added back or taken away. Value is rating above replacement × minutes per game ÷ 48; a value of 3 is a high-end starter.</p>
    <div class="two" style="margin-top:12px">${list(g.away,a)}${list(g.home,h)}</div><p class="muted">Our model uses expected talent missing (value × chance of sitting).</p>`;
  } else if(gameTab==='proj'){
    const tb=(t,s)=>`<h3>${badge(t)} ${esc(t)}</h3><div class="scroll"><table><thead><tr><th>Player</th><th>Min</th><th>Pts</th><th>Reb</th><th>Ast</th><th>3PM</th></tr></thead><tbody>${s.proj.map(p=>`<tr><td>${esc(p.name)}${p.p_play<1?` <span class="pill alert">${pct(p.p_play)}</span>`:''}</td><td>${n(p.min,0)}</td><td>${n(p.pts,1)}</td><td>${n(p.reb,1)}</td><td>${n(p.ast,1)}</td><td>${n(p.fg3,1)}</td></tr>`).join('')}</tbody></table></div>`;
    body=`<p class="muted">Recent-weighted per-game averages, with minutes scaled up to fill the 240 left by absent teammates. These are simple baselines and are not backtested yet.</p><div class="two"><div>${tb(g.away,a)}</div><div>${tb(g.home,h)}</div></div>`;
  } else {
    const c=s=>[['Rest',`${s.rest>=4?'3+':s.rest} day${s.rest===1?'':'s'}${s.b2b?' · back-to-back':''}${s.b2b3?' · 3rd in 4 nights':''}`],['Games in last 7 days',s.g7],['Travel to this game',`${Math.round(s.travel).toLocaleString()} km${s.tz?` · ${Math.abs(s.tz)} time zone${Math.abs(s.tz)>1?'s':''} ${s.tz>0?'east':'west'}`:''}`],['Trip / homestand game',`#${s.trip}`],['Last game went to OT',s.prev_ot?'Yes':'No']];
    const m=[['Our model',`${esc(g.home)} ${pct(g.E,1)}`],['Betting market (no-vig)',g.mkt!=null?`${esc(g.home)} ${pct(g.mkt,1)}`:'no line yet'],['Projected margin',`${esc(g.margin>=0?g.home:g.away)} by ${Math.abs(g.margin).toFixed(1)}`],['Spread',g.spread!=null?`${esc(g.spread<=0?g.home:g.away)} −${Math.abs(g.spread)}`:'—'],['Projected total',n(g.total,1)],['Market total',g.total_line??'—'],['Elo only',`${esc(g.home)} ${pct(g.elo,1)}`],['Sub-models A / B / C (home)',`${pct(g.A)} · ${pct(g.B)} · ${pct(g.C)}`]];
    body=`<div class="statgrid">${m.map(x=>`<div class="tile"><span class="muted">${x[0]}</span><strong style="font-size:17px">${x[1]}</strong></div>`).join('')}</div><div class="two">${[[g.away,a],[g.home,h]].map(([t,s])=>`<div class="tile"><span class="muted">${esc(t)}</span>${c(s).map(x=>`<div style="display:flex;justify-content:space-between;gap:8px;border-bottom:1px solid var(--line);padding:6px 0"><span class="muted">${x[0]}</span><strong>${x[1]}</strong></div>`).join('')}</div>`).join('')}</div>
    <p class="muted">Venue: ${esc(g.venue)}${g.neutral?' (neutral site)':''}${g.alt_a?' · altitude game for the visitors':''}. Moneylines: ${esc(g.away)} ${esc(g.away_ml??'—')} · ${esc(g.home)} ${esc(g.home_ml??'—')}. Context-only sub-model D: ${esc(g.home)} ${pct(g.D)}.</p>`;
  }
  const reasons=V.pro.slice(0,3).map(([k,v],i)=>`<div class="reason"><div class="n">Reason ${i+1} · ${size(v)}</div><h3>${esc(nm(k))}</h3><div class="push"><i style="width:${Math.abs(v)/mxp*100}%;background:${barCol(V.F)}"></i></div><div style="font-size:14px">${esc(reasonText(k,g,V.F))}</div></div>`).join('');
  const L=label(V.p);
  $('gameBody').innerHTML=`<div class="hero" style="--away:${COL[g.away]};--home:${COL[g.home]}"><div class="h2h"><div class="crest">${badge(g.away,'big')}<strong>${pct(1-g.E)}</strong><span>${esc(g.away)} ${rec(g.away)} · proj. ${g.ap}</span><span class="form">Last 5: ${form(g.away)}</span></div><div class="muted" style="color:#d3e2ef">at<br>${fmtDay(g.date)} · ${esc(g.time)} ET<br>${esc(g.venue||'')}</div><div class="crest">${badge(g.home,'big')}<strong>${pct(g.E)}</strong><span>${esc(g.home)} ${rec(g.home)} · proj. ${g.hp}</span><span class="form">Last 5: ${form(g.home)}</span></div></div></div>
  <div class="panel"><div class="sectionhead"><h2>Verdict: ${esc(V.F)} ${pct(V.p)}</h2><span><span class="lbl ${L.c}">${L.t}</span></span></div>
  <p class="vtext">${esc(V.text)}</p>
  <h3 style="margin-top:16px">Top ${Math.min(3,V.pro.length)} reasons ${esc(V.F)} could win</h3><div class="reasons">${reasons}</div>
  ${V.con.length?`<p class="muted" style="margin:0"><b style="color:var(--ink)">${esc(V.O)}'s case:</b> ${esc(reasonText(V.con[0][0],g,V.O))}</p>`:''}
  <p class="muted" style="margin:8px 0 0">Last 5 results read most recent first. Forecast locked before tip-off; not betting advice.</p></div>
  <div class="tabs" role="tablist">${tabs.map(t=>`<button data-dt="${t[0]}" class="${t[0]===gameTab?'active':''}" aria-pressed="${t[0]===gameTab}">${t[1]}</button>`).join('')}</div>${body}`;
  $('gameBody').querySelectorAll('[data-dt]').forEach(b=>b.addEventListener('click',()=>{gameTab=b.dataset.dt;renderGame()}));
}

// ---------- How the model works ----------
function renderScoreTables(){
  const H=Object.fromEntries(D.holdout.map(r=>[r.key,r]));
  const E=D.records.find(r=>r.key==='E'),M=D.records.find(r=>r.key==='mkt');
  const k=[['2026–27 record · model E',`${E.s2027.w}-${E.s2027.l}`,`market ${M.s2027.w}-${M.s2027.l}`],
           ['Brier vs market · E',n(H.E.brier),`market ${n(H.mkt.brier)} · gap ${sgn(H.E.gap,4)}`],
           ['Test games',D.n_holdout.toLocaleString(),`${D.n_mkt.toLocaleString()} with a market line`],
           ['Live locked games',D.live_locks?D.live_locks.n:0,'graded since Dec 17, 2026']];
  $('kpis').innerHTML=k.map(x=>`<div class="tile"><span class="muted">${x[0]}</span><strong>${esc(x[1])}</strong><span class="muted">${esc(x[2])}</span></div>`).join('');
  const LL=D.live_locks;$('recSub').textContent=LL?`Live locked forecasts so far: E ${LL.E_w}-${LL.n-LL.E_w} (Brier ${n(LL.E_brier)}) · market ${LL.mkt_w}-${LL.n_mkt-LL.mkt_w} on ${LL.n_mkt} games with a line (Brier ${n(LL.mkt_brier)}; E ${n(LL.E_brier_mktgames)} on those)`:'Backtest with frozen coefficients · live locks began Dec 17, 2026; none graded yet';
  const rc=r=>r&&r.w+r.l?`${r.w}-${r.l}`:'—',wp=r=>r&&r.w+r.l?r.w/(r.w+r.l):null;
  $('recBody').innerHTML=D.records.map(r=>`<tr><td><strong>${esc(r.model)}</strong></td><td>${rc(r.s2027)}</td><td><span class="bar"><span style="width:${(wp(r.s2027)||0)*100}%"></span></span> ${pct(wp(r.s2027),1)}</td><td>${rc(r.last7)}</td><td>${rc(r.lastday)}</td><td>${n(r.s2027.brier)}</td><td>${rc(r.s2026)}</td><td>${n(r.s2026.brier)}</td></tr>`).join('');
  $('recNote').textContent=`Records count the side each model rated above 50%. Market 2025–26 covers the ${M.s2026.w+M.s2026.l} games with a line. Last night = ${fmtDay(D.data_through)}.`;
  $('mtSub').textContent=`Test games: ${D.n_mkt.toLocaleString()} games in 2025–26 and 2026–27 with a line, model frozen before 2024–25`;
  $('mtBody').innerHTML=D.holdout.map(r=>`<tr><td><strong>${esc(r.model)}</strong><div class="muted">${r.n} games</div></td><td>${r.wins}-${r.losses}<div class="muted">${pct(r.acc,1)}</div></td><td>${n(r.brier,4)}</td><td>${r.key==='mkt'?'—':`${sgn(r.gap,4)}<div class="muted">95% range ${sgn(r.gap_lo,4)} to ${sgn(r.gap_hi,4)}</div><div class="${r.gap_lo>0?'warn':'muted'}" style="font-size:12px">${r.gap_lo>0?'market clearly better':r.gap_hi<0?'model clearly better':'no clear difference'}</div>`}</td><td>${n(r.logloss)}</td><td>${r.key==='mkt'?'—':`${r.disagree_model_right}–${r.disagree-r.disagree_model_right}<div class="muted">of ${r.disagree}</div>`}</td></tr>`).join('');
}
