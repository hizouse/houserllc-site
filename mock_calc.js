// Shared calculations for the BL Mock Draft dashboard and rosters pages (same math as the Hitters page).
const MD=window.MD;
const FKEY='mock_flags';let FL=new Set();try{FL=new Set(JSON.parse(localStorage.getItem(FKEY)||'[]'))}catch(e){}
const saveFL=()=>{try{localStorage.setItem(FKEY,JSON.stringify([...FL]))}catch(e){}};
const STAR=id=>id==null||typeof id!=='number'?'':`<span class="fl${FL.has(id)?' on':''}" data-id="${id}" title="Flag this player (saved in this browser)">${FL.has(id)?'★':'☆'}</span>`;
let PM='B';try{const s=localStorage.getItem('mock_pm');if(s==='S'||s==='O')PM=s}catch(e){}
const setPM=v=>{PM=v;try{localStorage.setItem('mock_pm',v)}catch(e){}};
const MO=window.MOCK_ORDER||[],ME=window.MOCK_ME||16,NT=MO.length||24;
const SLOT=t=>typeof t==='number'?t:(MO.findIndex(o=>o===t)+1)||0;
const OWN=n=>MO[n-1]||('Team '+n);
const SHORT=t=>{const o=typeof t==='number'?(MO[t-1]||('#'+t)):String(t);const a=o.split(/[\/,]/)[0].trim().split(' ');return a[a.length-1]};
let PICKS=[];
const OVERALL=d=>d.rd&&d.pk?(d.rd-1)*NT+d.pk:null;
const PICKTXT=d=>d.rd?`${d.rd}.${d.pk||''}${OVERALL(d)?` (#${OVERALL(d)})`:''}`:'';
const DRID=new Map(),DRNM=new Set();
function setPicks(a){PICKS=(a||[]).slice();DRID.clear();DRNM.clear();PICKS.forEach(d=>{if(d.mlbam!=null)DRID.set(d.mlbam,d);if(d.name)DRNM.add(d.name)})}
setPicks(window.MOCK_DRAFT);
const isDrafted=(id,name)=>(id!=null&&DRID.has(id))||(name&&DRNM.has(name));
const r3=x=>Math.round(x*1000)/1000;
const fmtV=v=>v==null?'':(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(3).replace(/^0/,'');
const f1=v=>v==null?'':(+v).toFixed(1),f2=v=>v==null?'':(+v).toFixed(2);
function hitters(){
 const [sho,shs]=MD.SH,lo=PM==='O'?MD.LG[0]-sho:MD.LG[0],ls=PM==='O'?MD.LG[1]-shs:MD.LG[1],K=600/38;
 const L=MD.H.map((h,i)=>{const p=MD.HP[i],hasO=p[2]!=null;let x,y;
  if(PM==='S'||(PM==='B'&&!hasO)){x=p[0];y=p[1]}else if(PM==='O'){x=hasO?p[2]:p[0]-sho;y=hasO?p[3]:p[1]-shs}else{x=(p[0]+p[2]+sho)/2;y=(p[1]+p[3]+shs)/2}
  x=r3(x);y=r3(y);const ops=r3(x+y);
  return {id:h[0],name:h[1],team:h[2],age:h[3],pos:h[4],sb:h[5],df:h[6],rng:h[7],pa:h[8],obp:x,slg:y,ops,adj:r3(ops+h[5]+h[6]),
   off:K*(14.7*(x-lo)+10.4*(y-ls))+K*12.55*h[5]}});
 const rep={};['C','1B','2B','3B','SS','OF'].forEach(p=>{const v=L.filter(l=>l.pos===p).map(l=>l.adj).sort((a,b)=>b-a);const n=p==='OF'?61:21;rep[p]=v[Math.min(n,v.length)-1]});rep.DH=rep['1B'];
 const P={};let all=[];['C','1B','2B','3B','SS','OF'].forEach(p=>{const v=L.filter(l=>l.pos===p).sort((a,b)=>b.adj-a.adj).slice(0,p==='OF'?72:24).map(l=>l.off);
  P[p]=v.reduce((s,x)=>s+x,0)/v.length;all=all.concat(v)});
 const m=all.reduce((s,x)=>s+x,0)/all.length,PA={};for(const p in P)PA[p]=m-P[p];PA.DH=PA['1B'];
 L.forEach(l=>{l.vorp=r3(l.adj-rep[l.pos]);l.w6=(l.off+K*12.55*l.df+PA[l.pos]+20)/9.4;l.war=l.pa==null?null:l.w6*l.pa/600;
  l.dhv=r3(r3(l.ops+l.sb)-rep.DH);l.dhwar=l.pa==null?null:(l.off+PA.DH+20)/9.4*l.pa/600;l.drafted=isDrafted(l.id,l.name)});
 const BY=new Map();L.forEach(l=>{if(!BY.has(l.id))BY.set(l.id,[]);BY.get(l.id).push(l)});
 const best=[...BY.values()].map(a=>a.slice().sort((x,y)=>y.vorp-x.vorp)[0]);
 return {L,BY,best,rep};}
function pitchers(){const j=PM==='S'?6:PM==='O'?7:5;return MD.P.map(p=>{const v=p[j];return {id:p[0],name:p[1],team:p[2],age:p[3],role:p[4],ip:v[0],era:v[1],ra9:v[2],r600:v[3],avg:v[4],drafted:isDrafted(p[0],p[1])}})}
function dynpitchers(){const PB=new Map(MD.P.map(p=>[p[0],p]));return MD.DY.map(x=>{const p=PB.get(x[1]);return {rk:x[0],id:x[1],name:x[2],hand:x[3],team:x[4],age:x[5],role:p?p[4]:'',drafted:isDrafted(x[1],x[2])}})}
function hprospects(){return MD.HS.map(x=>({rk:x[0],id:x[1],name:x[2],pos:x[3],org:x[4],age:x[5],p5:x[6],drafted:isDrafted(x[1],x[2])}))}
function prospects(){return MD.X.map(x=>({ba:x[0],id:x[1],name:x[2],pos:x[3],org:x[4],age:x[5],drafted:isDrafted(x[1],x[2])}))}
// roster slots: fill C,1B,2B,3B,SS,OF,OF,OF,DH to maximize filled slots, then total VORP (so a SS/2B shifts to SS when a 2B-only player arrives)
const SLOTS=['C','1B','2B','3B','SS','OF','OF','OF','DH'];
function assign(players,BY){ // players: hitter ids in pick order
 let S=new Map([[0,{sc:0,a:[]}]]);
 players.forEach((id,pi)=>{const lines=BY.get(id)||[];const N=new Map();
  const put=(mask,st)=>{const o=N.get(mask);if(!o||st.sc>o.sc+1e-9)N.set(mask,st)};
  for(const [mask,st] of S){put(mask,{sc:st.sc,a:st.a.concat([-1])});
   SLOTS.forEach((sl,k)=>{if(mask&(1<<k))return;let v=null;
    if(sl==='DH'){const d=lines.find(l=>l.pos==='DH');v=d?d.vorp:(lines.length?lines[0].dhv:null)}else{const l=lines.find(l=>l.pos===sl);v=l?l.vorp:null}
    if(v==null)return;put(mask|(1<<k),{sc:st.sc+10+v,a:st.a.concat([k])})})}
  S=N});
 let b=null;for(const st of S.values())if(!b||st.sc>b.sc+1e-9)b=st;return b?b.a:[];}
function teamRoster(team,H,PI,X){
 const picks=PICKS.filter(d=>SLOT(d.to)===team).sort((a,b)=>(OVERALL(a)||0)-(OVERALL(b)||0));
 const hids=picks.filter(d=>H.BY.has(d.mlbam)).map(d=>d.mlbam),asg=assign(hids,H.BY);
 const slot=SLOTS.map(s=>({slot:s,line:null,pick:null}));const extra=[],pit=[],other=[];
 hids.forEach((id,i)=>{const lines=H.BY.get(id),d=picks.find(p=>p.mlbam===id),k=asg[i];
  if(k>=0){const sl=SLOTS[k];let line=lines.find(l=>l.pos===sl);
   if(!line&&sl==='DH'){const b=lines.slice().sort((x,y)=>y.vorp-x.vorp)[0];line=Object.assign({},b,{pos:'DH',vorp:b.dhv,war:b.dhwar,rng:null})}
   slot[k]={slot:sl,line,pick:d}}else{extra.push({line:lines.slice().sort((x,y)=>y.vorp-x.vorp)[0],pick:d})}});
 const PB=new Map(PI.map(p=>[p.id,p])),XB=new Map(X.map(x=>[x.id,x]));
 picks.forEach(d=>{if(H.BY.has(d.mlbam))return;if(PB.has(d.mlbam))pit.push({p:PB.get(d.mlbam),pick:d});else other.push({x:XB.get(d.mlbam),pick:d})});
 pit.sort((a,b)=>(a.p.role===b.p.role?b.p.avg-a.p.avg:(a.p.role==='SP'?-1:1)));
 return {picks,slot,extra,pit,other};}
document.addEventListener('click',e=>{const s=e.target.closest('.fl');if(!s)return;const id=+s.dataset.id;FL.has(id)?FL.delete(id):FL.add(id);saveFL();if(window.redraw)window.redraw()});
