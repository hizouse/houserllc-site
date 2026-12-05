// Merge picks from Scoresheet's live league file into MOCK_DRAFT, and expose the pick schedule.
(function(){const L=window.lg_;if(!L||!L.rosters){window.SS_NOTE='(Scoresheet league file not loaded; showing saved picks only.)';return}
 const NT=L.rosters.length||24;
 if(window.pn_year_!==2026){window.SS_NOTE='(Scoresheet changed player numbering; picks need a site update.)'}
 else{const have=new Set((window.MOCK_DRAFT||[]).map(d=>d.mlbam));
  L.rosters.forEach((r,t)=>{const slot=t+1;(r.pins||[]).forEach((pin,i)=>{const m=(window.SS_PINS||{})[pin];const id=m?m[0]:'ss'+pin;if(have.has(id))return;
   const rd=i+1;window.MOCK_DRAFT.push({mlbam:id,name:m?m[1]:'Scoresheet #'+pin,to:slot,rd,pk:rd%2?slot:NT+1-slot,ss:pin});have.add(id)})})}
 const sc=L.picks_sched;if(!sc)return;const R=sc.last_r1,mg=e=>e-25200*Math.floor((e-43200)/86400),pg=e=>e+25200*Math.floor((e-43200)/61200);
 // time of overall pick k (1-based), as Scoresheet computes it
 window.SS_PICKTIME=k=>{const e=Math.min((k-1+(sc.n_skips_todo||0)+1)/(R*NT),1);return 1000*pg(mg(sc.last_pt)-17/24*sc.total_pt*(1-e))};
})();
