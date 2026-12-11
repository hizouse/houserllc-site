// Picks from Scoresheet's live transaction file (BL_Mockdraft-T.js): each p(team, player#) is one pick, in draft order;
// d() is an office draft, u() an undraft. The league file (BL_Mockdraft.js) gives the pick schedule.
(function(){const W=window,SAVED=(W.MOCK_DRAFT||[]).slice();let seq=[];
 W.set_owners=W.m=W.pm=W.r=W.sort=function(){};
 W.p=W.d=function(t,pin){seq.push([t,pin])};
 W.u=function(t,pin){for(let i=seq.length-1;i>=0;i--)if(seq[i][1]===pin){seq[i]=[seq[i][0],0];break}};
 const SS='https://www.scoresheet.com/FOR_WWW1/BL_Mockdraft';
 W.SS_TAGS=()=>{const q=Date.now();document.write('<script src="'+SS+'.js?'+q+'"><\/script><script src="'+SS+'-T.js?'+q+'"><\/script><script>SS_APPLY()<\/script>')};
 W.SS_APPLY=function(){const L=W.lg_;W.SS_NOTE='';
  if(!L){W.SS_NOTE='(Scoresheet league file not loaded; showing saved picks only.)';return}
  const NT=(L.rosters&&L.rosters.length)||24,out=SAVED.slice();
  if(W.pn_year_!==2026)W.SS_NOTE='(Scoresheet changed player numbering; picks need a site update.)';
  else seq.forEach(([t,pin],i)=>{if(!pin)return;const k=i+1,m=(W.SS_PINS||{})[pin];
   out.push({mlbam:m?m[0]:'ss'+pin,name:m?m[1]:'Scoresheet #'+pin,to:t,rd:Math.ceil(k/NT),pk:(k-1)%NT+1,ss:pin})});
  W.MOCK_DRAFT=out;W.SS_DONE=seq.length;seq=[];
  const sc=L.picks_sched;if(!sc){W.SS_PICKTIME=null;return}const R=sc.last_r1,mg=e=>e-25200*Math.floor((e-43200)/86400),pg=e=>e+25200*Math.floor((e-43200)/61200);
  // time of overall pick k (1-based), as Scoresheet computes it (pick_ms1970 in sport-etc.min.js)
  W.SS_PICKTIME=k=>{const e=Math.min((k-1+(sc.n_skips_todo||0)+1)/(R*NT),1);return 1000*pg(mg(sc.last_pt)-17/24*sc.total_pt*(1-e))}};
 // reload both Scoresheet files every minute, and 20 seconds after each scheduled pick; cb runs when they are in
 W.SS_WATCH=function(cb){let busy=false;
  const load=()=>{if(busy)return;busy=true;const q=Date.now(),add=(u,f)=>{const e=document.createElement('script');e.src=u+'?'+q;e.onload=f;e.onerror=()=>{busy=false};document.head.appendChild(e)};
   seq=[];add(SS+'.js',()=>add(SS+'-T.js',()=>{busy=false;const n0=(W.MOCK_DRAFT||[]).length;W.SS_APPLY();if(W.MOCK_DRAFT.length!==n0||W.SS_NOTE)cb()}))};
  setInterval(load,60000);
  setInterval(()=>{if(!W.SS_PICKTIME)return;const k=(W.SS_DONE||0)+1,t=W.SS_PICKTIME(k);if(Date.now()>t+20000&&Date.now()<t+25000)load()},5000)};
})();
