"""Build the BL Mock Draft pages (houserllc.com) from the bdlight.net Scoresheet pages plus fresh FanGraphs
Steamer/Steamer600/OOPSY pulls (raw/bat.txt, raw/pit.txt; pulled Nov 28, 2026 through the browser).
Usage: python3 -I build.py <bdlight-site dir> <out dir>"""
import re, json, sys, unicodedata, datetime
import pandas as pd

SITE, OUT = sys.argv[1], sys.argv[2]
RAW = '/home/claude/mock/raw'
BUILT = 'Nov 30, 2026'
norm = lambda s: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())

NAV_TABS = [('index.html', 'Hitters'), ('pitchers.html', 'Pitchers'), ('depth.html', 'Depth Charts'), ('defense.html', 'Defense')]
def nav(on):
    return ('<nav><span class="lvl">BL MOCK DRAFT</span>' + ''.join(
        f'<a href="{f}"{" class=\"on\"" if f == on else ""}>{t}</a>' for f, t in NAV_TABS) +
        '</nav>')

def grab(h, name):
    m = re.search(r'const ' + name + r'=(\[.*?\]);', h, re.S)
    return json.loads(m.group(1)), m

def rep(h, a, b, n=1):
    assert h.count(a) >= 1, a[:80]
    return h.replace(a, b, n)

# ------------------------------------------------------------------ hitters
bat = pd.DataFrame([l.split('|') for l in open(f'{RAW}/bat.txt', encoding='utf-8').read().strip().split('\n')],
                   columns=['mlbam', 'name', 'team', 'sOBP', 'sSLG', 'oOBP', 'oSLG'])
for c in ['sOBP', 'sSLG', 'oOBP', 'oSLG']:
    bat[c] = pd.to_numeric(bat[c], errors='coerce') / 1000
bat['mlbam'] = bat.mlbam.astype(int); bat['k'] = bat.name.map(norm)
# OOPSY runs below Steamer's league level (PA-weighted, 263 hitters with 350+ Steamer PA and both projections:
# Steamer600 .3308/.4286, OOPSY .3260/.4200), so OOPSY is moved to Steamer's level before averaging, as BDL was.
SH_OBP, SH_SLG = 0.3308 - 0.3260, 0.4286 - 0.4200
ids = pd.read_csv(f'{SITE}/tools/bdl/bdl_site_values.csv')
ids['k'] = ids.Player.map(norm)
byid = bat.set_index('mlbam')

h = open(f'{SITE}/scoresheet.html', encoding='utf-8').read()
C, mc = grab(h, 'C'); D, md = grab(h, 'D'); IX = {c['n']: i for i, c in enumerate(C)}
ph = open(f'{SITE}/projections_h.html', encoding='utf-8').read()
PC, _ = grab(ph, 'C'); PD, _ = grab(ph, 'D'); PIX = {c['n']: i for i, c in enumerate(PC)}
oldst = {(r[PIX['Player']], r[PIX['Team']] or ''): (r[PIX['Stmr OBP']], r[PIX['Stmr SLG']]) for r in PD}

stat = {'both': 0, 'steamer only': 0, 'old steamer': 0}; nooops = []; oldlist = []; HPIN = []; HPROJ = []
for r in D:
    nm = r[IX['Player']].split(' ', 1)[1]; tm = r[IX['Team']] or ''
    c = bat[bat.k == norm(nm)]
    if len(c) > 1:
        c2 = c[c.team == tm]; c = c2 if len(c2) else c
    if len(c) == 0:
        cand = ids[ids.k == norm(nm)]
        if len(cand) == 1 and int(cand.mlbam.iloc[0]) in byid.index:
            c = byid.loc[[int(cand.mlbam.iloc[0])]].reset_index()
    if len(c):
        x = c.iloc[0]; so, ss = float(x.sOBP), float(x.sSLG); HPIN.append(int(x.mlbam))
        HPROJ.append([round(so, 3), round(ss, 3)] + ([round(float(x.oOBP), 3), round(float(x.oSLG), 3)] if pd.notna(x.oOBP) else [None, None]))
        if pd.notna(x.oOBP):
            ob = (so + x.oOBP + SH_OBP) / 2; sl = (ss + x.oSLG + SH_SLG) / 2; stat['both'] += 1
        else:
            ob, sl = so, ss; stat['steamer only'] += 1; nooops.append(nm)
    else:
        so, ss = oldst[(nm, tm)]; ob, sl = so, ss; stat['old steamer'] += 1; oldlist.append(nm)
        cand = ids[ids.k == norm(nm)]; HPIN.append(int(cand.mlbam.iloc[0]) if len(cand) == 1 else None); HPROJ.append([so, ss, None, None])
    ob, sl = round(ob, 3), round(sl, 3)
    r[IX['OBP']], r[IX['SLG']], r[IX['OPS']] = ob, sl, round(ob + sl, 3)
    # Adj OPS / VORP are recomputed by the page script; keep the stored values consistent anyway
    r[IX['Adj OPS']] = round(r[IX['OPS']] + (r[IX['SB adj']] or 0) + (r[IX['Def adj']] or 0), 3)
print('hitter lines', len(D), stat); print('  no OOPSY:', nooops); print('  not in fresh pull (Nov Steamer kept):', oldlist)

C[IX['OBP']]['t'] = 'OBP: average of Steamer and OOPSY (OOPSY moved to Steamer\'s league level)'
C[IX['SLG']]['t'] = 'SLG: average of Steamer and OOPSY (OOPSY moved to Steamer\'s league level)'
C[IX['OPS']]['t'] = 'OBP + SLG (50/50 Steamer and OOPSY)'
C[IX['VORP 20']]['t'] = 'Adj OPS minus the Adj OPS of the 21st-ranked line at this position (61st for OF; DH uses 1B)'
C[IX['Adj OPS']]['t'] = 'OPS + stolen-base value + defense (range/error or catcher), all in OPS points'
SI = IX['Other Pos'] + 1
C.insert(SI, {'n': 'Status', 'f': 'txt', 't': 'Available / Drafted (BL Mock Draft)', 'd': 'asc', 'g': False})
for r in D: r.insert(SI, '')
# ---- Scoresheet WAR (hitters). Runs from Scoresheet's own run environment (2,700 team-seasons of 20+ team BLs, 2022-26):
# team runs/game = 14.7 x OBP + 10.4 x SLG, so a hitter's runs = (14.7 dOBP + 10.4 dSLG) x PA / 38 (team PA per game).
# SB adj and Def adj are already in OPS points (split evenly between OBP and SLG): runs = 12.55 x adj x PA / 38.
LG_OBP, LG_SLG, TPG, RPW, REPL = .3200, .4098, 38.0, 9.4, 20.0   # Steamer PA-weighted league; RPW from Pythagenpat at 4.36 R/G
PAT = open(f'{RAW}/pa.txt').read().split('\n', 1)[1].split()
PA = dict(tuple(map(int, t.split(','))) for t in PAT)
IX = {c['n']: i for i, c in enumerate(C)}
W = pd.DataFrame({'pos': [r[IX['Pos']] for r in D], 'adj': [r[IX['Adj OPS']] for r in D],
                  'bat': [600 / TPG * (14.7 * (r[IX['OBP']] - LG_OBP) + 10.4 * (r[IX['SLG']] - LG_SLG)) for r in D],
                  'sb': [600 / TPG * 12.55 * (r[IX['SB adj']] or 0) for r in D], 'df': [600 / TPG * 12.55 * (r[IX['Def adj']] or 0) for r in D],
                  'pa': [PA.get(p) for p in HPIN]})
W['off'] = W.bat + W.sb
# positional adjustment: average offense of the starter pool (top 24 lines at each position by Adj OPS, top 72 OF) minus that position's
pool = {p: W[W.pos == p].nlargest(72 if p == 'OF' else 24, 'adj') for p in ['C', '1B', '2B', '3B', 'SS', 'OF']}
ALLM = pd.concat(pool.values()).off.mean()
PADJ = {p: ALLM - pool[p].off.mean() for p in pool}; PADJ['DH'] = PADJ['1B']
W['w600'] = (W.off + W.df + W.pos.map(PADJ) + REPL) / RPW
W['war'] = W.w600 * W.pa / 600
print('positional adj (runs/600):', {k: round(v, 1) for k, v in PADJ.items()}, 'missing PA:', int(W.pa.isna().sum()))
PI_ = IX['Status'] + 1
C.insert(PI_, {'n': 'PA', 'f': 'int', 't': 'Steamer projected 2027 PA (FanGraphs playing time; OOPSY uses the same)', 'd': 'desc', 'g': True})
for r, v in zip(D, W.pa): r.insert(PI_, None if pd.isna(v) else int(v))
IX = {c['n']: i for i, c in enumerate(C)}; WI = IX['VORP 20'] + 1
C.insert(WI, {'n': 'WAR', 'f': 'f1', 't': 'Scoresheet WAR with Steamer playing time: batting, stolen-base, and defense runs from Scoresheet run values, plus a positional adjustment and replacement level (see below)', 'd': 'desc', 'g': True})
C.insert(WI + 1, {'n': 'WAR/600', 'f': 'f1', 't': 'Scoresheet WAR per 600 PA (rate version, no playing-time effect)', 'd': 'desc', 'g': False})
for r, a, b in zip(D, W.war, W.w600): r[WI:WI] = [None if pd.isna(a) else round(float(a), 2), round(float(b), 2)]
print('hitter lines without an MLBAM id (status can\'t be matched):', sum(p is None for p in HPIN))
h = h[:md.start(1)] + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + h[md.end(1):]
C2, mc = grab(h, 'C')
h = h[:mc.start(1)] + json.dumps(C, ensure_ascii=False, separators=(',', ':')) + ';\nconst PIN=' + json.dumps(HPIN) + h[mc.end(1):]

h = re.sub(r'<nav>.*?</nav>', lambda m: nav('index.html'), h, count=1, flags=re.S)
h = rep(h, '<title>Scoresheet 2027 Rankings</title>', '<title>BL Mock Draft: Hitters</title>')
h = rep(h, '<p class="sub">Hitters projected for 1.0+ WAR by Steamer600 · one line per eligible position · 651 lines</p>\n'
           '<p class="sub">OBP/SLG/OPS are a 50/50 blend of Steamer600 and BDL projections. Defensive ranges and errors are projected by Claude. See below for more details.</p>',
        f'<p class="sub">Hitters projected for 1.0+ WAR by Steamer600 · one line per eligible position · {len(D)} lines</p>\n'
        '<p class="sub">OBP/SLG/OPS are a 50/50 blend of Steamer and OOPSY projections. Defensive ranges and errors are projected by Claude. See below for more details.</p>')
h = rep(h, '<h1>Scoresheet 2027 Hitter Rankings</h1>', '<h1>BL Mock Draft: Hitter Rankings</h1>')
h = rep(h, '<label>League <select id="mlb"><option value="MLB">MLB</option><option value="AL">AL</option><option value="NL">NL</option></select></label>', '')
h = rep(h, '<label>Position <select id="lg">', '<label>Show <select id="st"><option value="">All</option><option value="A">Available</option><option value="D">Drafted</option></select></label>'
        '<label>Age <select id="ag"><option value="">All</option><option value="26">Under 26</option><option value="29">Under 29</option><option value="32">Under 32</option></select></label><label>Position <select id="lg">')
h = rep(h, '<span class="seg" role="radiogroup" aria-label="OBP weight">OBP weight <label><input type="radio" name="w" value="1"> 1.0</label><label><input type="radio" name="w" value="1.4"> 1.4</label></span>', '')
# JS: fixed MLB / OBP weight 1.0
h = rep(h, "let LG='MLB';try{const s=localStorage.getItem('ss_lg');if(s==='AL'||s==='NL')LG=s}catch(e){}", "let LG='MLB';")
h = rep(h, "let W=1;try{const s=localStorage.getItem('ss_obpw');if(s==='1.4')W=1.4}catch(e){}", "let W=1;")
h = rep(h, " document.getElementById('mlb').value=LG;\n document.querySelectorAll('input[name=w]').forEach(x=>x.checked=(+x.value===W));\n", "\n")
h = rep(h, "document.getElementById('mlb').addEventListener('change',e=>{LG=e.target.value;try{localStorage.setItem('ss_lg',LG)}catch(x){}applyW();render();});"
           "document.querySelectorAll('input[name=w]').forEach(x=>x.addEventListener('change',()=>{W=+x.value;try{localStorage.setItem('ss_obpw',String(W))}catch(e){}applyW();render();}));", "")
h = rep(h, "+` (${nm[1]}${one?', '+LG+' only':''})`", "")
h = rep(h, "const tb=document.querySelector('#t tbody')",
        "const DR={};(window.MOCK_DRAFT||[]).forEach(d=>{DR[d.mlbam]=d});const STI=IX['Status'],AGI=IX['Age'];\n"
        "const STD=D.map((r,i)=>PIN[i]!=null&&DR[PIN[i]]?'D':'A');D.forEach((r,i)=>{const d=DR[PIN[i]];r[STI]=STD[i]==='D'?`Drafted → ${d.to}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`:'Available'});\n"
        "const RIX=new Map(D.map((r,i)=>[r,i]));\n"
        "const tb=document.querySelector('#t tbody')")
h = rep(h, "const rows=D.filter(r=>inLg(r)&&(!s||fold(r[NI]).includes(s))&&(!p||r[PI]===p))",
        "const sv=document.getElementById('st').value,av=+document.getElementById('ag').value;\n const rows=D.filter(r=>inLg(r)&&(!s||fold(r[NI]).includes(s))&&(!p||r[PI]===p)&&(!sv||STD[RIX.get(r)]===sv)&&(!av||(r[AGI]!=null&&r[AGI]<av)))")
h = rep(h, "tb.innerHTML=rows.map(r=>'<tr>'+", "tb.innerHTML=rows.map(r=>`<tr class=\"${STD[RIX.get(r)]==='D'?'drafted':''}\">`+")
h = rep(h, "q.addEventListener('input',render);", "q.addEventListener('input',render);['st','ag'].forEach(id=>document.getElementById(id).addEventListener('change',render));")
h = rep(h, '<script>const C=', '<script src="mock_draft.js"></script>\n<script>const C=')
h = rep(h, '</style>', '.wrap{max-height:calc(100vh - 200px)}tr.drafted td{color:var(--muted)!important;text-decoration:line-through}tr.drafted td:nth-child(8){text-decoration:none}</style>')
# explanation text
h = rep(h, '<b>Adj OPS</b> = blend OPS (the average of Steamer600 and BDL on the <a href="scoresheet_defense.html">Defense</a> tab) plus a defense adjustment and a stolen-base adjustment, both in OPS terms.',
        '<b>OBP and SLG</b> average Steamer and OOPSY (both FanGraphs, pulled Nov 28). OOPSY projects a lower league level than Steamer '
        '(about 5 points of OBP and 9 of SLG for regulars), so OOPSY is moved up to Steamer&rsquo;s level first; that leaves the ranking order '
        'to the two systems&rsquo; player-by-player differences and keeps hitters OOPSY doesn&rsquo;t project from being overrated. '
        'Hitters without an OOPSY line use Steamer alone.<br><b>Adj OPS</b> = OPS plus a defense adjustment and a stolen-base adjustment '
        '(both in OPS terms; projected ranges are on the <a href="defense.html">Defense</a> tab).')
a = h.index('<br>\n<b>OBP weight.</b>'); b = h.index('Replacement levels: <span id="repl">')
WARTXT = (f'<b>WAR</b> is a Scoresheet version of FanGraphs WAR, using Steamer playing time (the <b>PA</b> column). Runs come from Scoresheet&rsquo;s own sim, measured on '
        f'2,700 team-seasons of 20+ team BLs (2022&ndash;26): team runs per game rise 14.7 per point of OBP and 10.4 per point of SLG, so OBP counts about 1.4&times; SLG here, '
        f'unlike Adj OPS. Batting runs compare OBP/SLG with the Steamer league average (.320/.410; for OOPSY alone, OOPSY&rsquo;s own level, 5 and 9 points lower). Stolen-base and defense runs replace FanGraphs&rsquo; baserunning and '
        f'Statcast fielding runs (OAA-based, which FanGraphs adopted in place of UZR) with the SB adj and Def adj columns (projected Scoresheet range and errors, or catcher arm). The <b>positional adjustment</b> is recalculated for Scoresheet, '
        f'because FanGraphs&rsquo; values reflect MLB fielding, which Scoresheet&rsquo;s ranges already capture: it is how far each position&rsquo;s starter pool '
        f'(top 24 lines at each position by Adj OPS, top 72 in the OF) falls short of the overall starter average on offense, in runs per 600 PA: '
        + '<span id="padj">' + ', '.join(f'{p} {v:+.1f}'.replace('-', '&minus;') for p, v in PADJ.items() if p != 'DH') + f'</span> with the projections selected above (DH uses 1B, as VORP does; FanGraphs uses C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF &minus;7.5, '
        f'1B &minus;12.5, DH &minus;17.5). Replacement level is FanGraphs&rsquo; 20 runs per 600 PA below average, and {RPW} runs = 1 win (Scoresheet&rsquo;s 4.36 runs per team-game). '
        f'<b>WAR/600</b> is the same thing per 600 PA. Compared with VORP, WAR/600 ranks players almost the same way; it moves high-OBP hitters up (the 1.4 OBP weight) '
        f'and outfielders down a little (VORP&rsquo;s OF baseline is the 61st outfielder, deeper than the average-starter baseline). Most of the difference in WAR comes from '
        f'playing time, which drops prospects and part-timers.<br>')
h = h[:a] + '<br>' + WARTXT + h[b:]
f0 = h.index('<footer>'); f1 = h.index('<p class="credit">')
h = h[:f0] + ('<footer>Click a header to sort; click again to reverse. Sources: Steamer600 and OOPSY 2027 projections (FanGraphs, Nov 28), '
              'FanGraphs fielding and catcher data 2024&ndash;26, Scoresheet player files and 2022&ndash;26 league results; range, error, and catcher '
              f'models fitted to Scoresheet\'s published 2026 ratings. Stolen bases are Steamer600 from the Nov 18 build; PA are Steamer (Nov 30). Built {BUILT}.') + h[f1:]
assert 'BDL' not in h and 'id="mlb"' not in h, [m.start() for m in re.finditer('BDL', h)][:5]
open(f'{OUT}/index.html', 'w', encoding='utf-8').write(h)

# ------------------------------------------------------------------ pitchers
cols = ['mlbam', 'name', 'team', 'GS', 'G', 'SV', 'IP', 'ERA', 'FIP', 'WHIP', 'K', 'BB', 'WAR', 'sR', 'oR', 's6IP', 's6R', 'o100']
P = pd.DataFrame([l.split('|') for l in open(f'{RAW}/pit.txt', encoding='utf-8').read().strip().split('\n')], columns=cols)
for c in cols[3:]:
    P[c] = pd.to_numeric(P[c], errors='coerce')
P['mlbam'] = P.mlbam.astype(int)
tsv = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').drop_duplicates('MLBAM').set_index('MLBAM')
BD = {838343: '1999-11-15', 804267: '2002-01-17', 690279: '2000-02-23', 663567: '1997-04-18', 666205: '1997-10-07', 800600: '2003-02-10',
      593423: '1993-03-21', 814490: '2002-08-25', 641482: '1994-12-10', 805345: '1999-01-22', 824620: '2001-11-19', 808955: '1997-08-31'}
def age(i):
    if i in tsv.index: return int(tsv.loc[i, 'age']) + 1          # Scoresheet 2026 age + 1 = 2027 season age (checked on 190 FT pitchers)
    d = datetime.date.fromisoformat(BD[i]); ref = datetime.date(2027, 6, 30)
    return ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))
def role(r):
    # RP = Scoresheet SR, or projected in relief by Steamer600 (65 IP); SP otherwise. Scoresheet's P covers every non-SR pitcher.
    if r.mlbam in tsv.index and tsv.loc[r.mlbam, 'pos'] == 'SR': return 'RP'
    if pd.notna(r.s6IP): return 'SP' if r.s6IP > 100 else 'RP'
    return 'SP' if r.G > 0 and r.GS / r.G > 0.5 else 'RP'
rows = []
for r in P.itertuples():
    ro = role(r); full = 200 if ro == 'SP' else 65
    s6 = None if pd.isna(r.s6R) else r.s6R * full / r.s6IP          # Steamer600 at the full workload for his Scoresheet role
    o6 = None if pd.isna(r.o100) else r.o100 * full / 100            # OOPSY RA9-WAR per IP x full workload
    w6 = [v for v in (s6, o6) if v is not None]; v6 = sum(w6) / len(w6)
    wr = [v for v in (r.sR, r.oR) if pd.notna(v)]; vr = sum(wr) / len(wr)
    avg = (vr + v6) / 2
    rows.append(dict(mlbam=r.mlbam, Player=r.name, Team=r.team, Age=age(r.mlbam), Role=ro, IP=r.IP, ERA=r.ERA, FIP=r.FIP, WHIP=r.WHIP,
                     K=r.K, BB=r.BB, WAR=r.WAR, RA9=round(vr, 2), R600=round(v6, 2), AVG=round(avg, 2), SV=r.SV, oops=pd.notna(r.oR),
                     s6adj=pd.notna(r.s6IP) and r.s6IP != full))
X = pd.DataFrame(rows)
keep = (X.AVG >= 1.0) | ((X.Role == 'RP') & (X.R600 >= 0.7))
X = X[keep].sort_values('AVG', ascending=False).reset_index(drop=True)
print('pitchers', len(X), X.Role.value_counts().to_dict(), 'no OOPSY:', (~X.oops).sum(), 'S600 rescaled:', X.s6adj.sum(),
      X[X.s6adj].Player.tolist())
assert X.mlbam.is_unique

fh = open(f'{SITE}/scoresheet_ft_pitchers.html', encoding='utf-8').read()
col = lambda n, f, t, d='desc', g=0: {"n": n, "f": f, "t": t, "d": d, **({"g": 1} if g else {})}
PCOL = [col('Rk', 'int', 'Rank on this page by Avg RA9-WAR', 'asc'), col('Player', 'txt', '', 'asc'), col('Team', 'txt', 'MLB team (blank = free agent)', 'asc'),
        col('Status', 'txt', 'Available / Drafted', 'asc'), col('Age', 'int', '2027 season age', 'asc'),
        col('Role', 'txt', 'RP = SR (short reliever) on the Scoresheet 2026 player list or a Steamer600 reliever (65 IP); SP otherwise', 'asc'),
        col('IP', 'int', 'Projected IP with playing time (Steamer and OOPSY use the same FanGraphs playing time; average where they differ)', g=1),
        col('ERA', 'f2', 'Average of Steamer and OOPSY ERA', 'asc'), col('FIP', 'f2', 'Average of Steamer and OOPSY FIP', 'asc'),
        col('WHIP', 'f2', 'Average of Steamer and OOPSY WHIP', 'asc'), col('K%', 'f1', 'Average of Steamer and OOPSY K%'),
        col('BB%', 'f1', 'Average of Steamer and OOPSY BB%', 'asc'), col('WAR', 'f1', 'Average of Steamer and OOPSY WAR (FIP-based)'),
        col('RA9-WAR', 'f1', 'Average of Steamer and OOPSY RA9-WAR (with playing time)'),
        col('600 RA9-WAR', 'f1', 'Full-workload RA9-WAR (200 IP for SP, 65 for RP): average of Steamer600 and OOPSY scaled to that workload', g=1),
        col('Avg RA9-WAR', 'f2', 'Average of RA9-WAR and 600 RA9-WAR', g=1)]
PDAT = [[i + 1, r.Player, r.Team, '', int(r.Age), r.Role, None if pd.isna(r.IP) else (0 if r.IP < 5 else int(r.IP)), r.ERA, r.FIP, r.WHIP, r.K, r.BB, abs(r.WAR) if abs(r.WAR) < 0.05 else r.WAR,
         abs(r.RA9) if abs(r.RA9) < 0.005 else r.RA9, r.R600, r.AVG] for i, r in X.iterrows()]
PIN = X.mlbam.tolist()
a = fh.index('<script>const C='); b = fh.index('</script></main></body></html>')
js = ('<script>const C=' + json.dumps(PCOL, ensure_ascii=False) + ';\nconst D=' + json.dumps(PDAT, ensure_ascii=False, separators=(',', ':')) +
      ';\nconst PIN=' + json.dumps(PIN) + ';\n' + r'''const XF=(r,v)=>r[IX['Role']]===v;
const DR={};(window.MOCK_DRAFT||[]).forEach(d=>{DR[d.mlbam]=d});
const IX=Object.fromEntries(C.map((c,i)=>[c.n,i])),STI=IX['Status'],AGI=IX['Age'],NI=IX['Player'];
const ST=D.map((r,i)=>DR[PIN[i]]?'D':'A');
D.forEach((r,i)=>{const d=DR[PIN[i]];r[STI]=ST[i]==='D'?`Drafted → ${d.to}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`:'Available'});
const RI2=new Map(D.map((r,i)=>[r,i]));
let key=0,dir=1;
const fmt=(v,f)=>v==null||v===''?'':f==='int'?String(Math.round(v)):f==='f1'?(+v).toFixed(1):f==='f2'?(+v).toFixed(2):String(v);
const tb=document.querySelector('#t tbody'),cnt=document.getElementById('count');
document.querySelector('#t thead tr').innerHTML=C.map((c,i)=>`<th data-k="${i}" class="${c.f==='txt'?'l':''} ${c.g?'grp':''}" title="${c.t}">${c.n}</th>`).join('');
const fv=id=>{const e=document.getElementById(id);return e?e.value:''};
const fold=x=>String(x).normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
function render(){const s=fold(fv('q').trim()),sv=fv('st'),av=+fv('ag'),ex=fv('xf');
 const rows=D.filter(r=>{const i=RI2.get(r);return (!s||fold(r[NI]).includes(s))&&(!sv||ST[i]===sv)&&(!av||(r[AGI]!=null&&r[AGI]<av))&&(!ex||XF(r,ex))})
  .sort((a,b)=>{const x=a[key],y=b[key];if((x==null||x==='')&&(y==null||y===''))return 0;if(x==null||x==='')return 1;if(y==null||y==='')return -1;return (typeof x==='string'?x.localeCompare(y):x-y)*dir});
 tb.innerHTML=rows.map(r=>{const k=RI2.get(r);const tc=ST[k]==='D'?'drafted':'';
  return `<tr class="${tc}">`+C.map((c,i)=>`<td class="${c.f==='txt'?'l':''} ${c.g?'grp':''}">${fmt(r[i],c.f)}</td>`).join('')+'</tr>'}).join('');
 cnt.textContent=rows.length+' players';
 document.querySelectorAll('#t th').forEach(th=>th.setAttribute('aria-sort',+th.dataset.k===key?(dir>0?'ascending':'descending'):'none'));}
document.querySelectorAll('#t th').forEach(th=>th.addEventListener('click',()=>{const k=+th.dataset.k;if(k===key)dir=-dir;else{key=k;dir=(C[k].d==='asc')?1:-1}render()}));
['q','st','ag','xf'].forEach(id=>{const e=document.getElementById(id);if(e)e.addEventListener(id==='q'?'input':'change',render)});
render();
''')
fh = fh[:a] + js + fh[b:]
fh = fh.replace('<script src="ft_draft.js"></script>', '<script src="mock_draft.js"></script>').replace('tr.drafted td:nth-child(6){text-decoration:none}', 'tr.drafted td:nth-child(4){text-decoration:none}')
fh = re.sub(r'<nav>.*?</nav><div class="subnav">.*?</div>', lambda m: nav('pitchers.html'), fh, count=1, flags=re.S)
fh = rep(fh, '<title>FT Pitchers</title>', '<title>BL Mock Draft: Pitchers</title>') if '<title>FT Pitchers</title>' in fh else re.sub(r'<title>.*?</title>', '<title>BL Mock Draft: Pitchers</title>', fh, 1)
a = fh.index('<h1>'); b = fh.index('<div class="controls">')
fh = fh[:a] + (f'<h1>BL Mock Draft: Pitchers</h1><p class="sub">Pitchers with Avg RA9-WAR of 1.0+ (50/50 Steamer and OOPSY), plus relievers with 600 RA9-WAR of 0.7+ · {len(X)} pitchers</p>\n') + fh[b:]
fh = re.sub(r'<label>Show <select id="st">.*?</select></label>', '<label>Show <select id="st"><option value="">All</option><option value="A">Available</option><option value="D">Drafted</option></select></label>', fh, count=1, flags=re.S)
fh = re.sub(r'<label>FT team <select id="ftt">.*?</select></label>', '', fh, count=1, flags=re.S)
a = fh.index('<div class="explain">'); b = fh.index('<footer>')
nO = int((~X.oops).sum())
fh = fh[:a] + (
    '<div class="explain"><b>BL Mock Draft.</b> Scoresheet&rsquo;s offseason mock league drafts 16 rounds. <b>Available</b> = not yet drafted; '
    'drafted players show the drafting owner and pick as picks come in, and Matt&rsquo;s team is shaded green (snake draft from slot 16: picks 16, 33, 64, 81, 112, 129, 160, 177, ...). <b>Age</b> filters use 2027 season age.<br>'
    '<b>Projections.</b> Every column is a 50/50 average of Steamer and OOPSY (FanGraphs, pulled Nov 28). The two systems use the same FanGraphs '
    'playing time, so IP is nearly always identical. <b>600 RA9-WAR</b> is a full-workload value: <b>200 IP for starters and 65 for relievers</b>, '
    'the same workloads Steamer600 uses. OOPSY has no Steamer600 equivalent, so its RA9-WAR per inning is scaled to the pitcher&rsquo;s workload '
    '(Steamer600 RA9-WAR is scaled the same way in the rare case it disagrees with the role). <b>Avg RA9-WAR</b> '
    'averages RA9-WAR and 600 RA9-WAR, splitting the difference between expected playing time and full health. RA9-WAR is measured against each '
    f'system&rsquo;s own replacement level, so the two can be averaged directly. {nO} pitchers have no OOPSY line and use Steamer alone '
    '(OOPSY covers about 800 pitchers). Pitchers Steamer projects for no 2027 innings (injured, such as Cole Ragans and Hunter Greene) are listed only '
    'if their full-workload value is high enough to qualify. <b>Role:</b> RP = an SR on Scoresheet&rsquo;s 2026 player list, or a pitcher Steamer600 '
    'projects in relief (65 IP); everyone else is SP. Ohtani&rsquo;s line is his pitching only.</div>\n') + fh[b:]
fh = re.sub(r'<footer>.*?<p class="credit">', f'<footer>Click a header to sort; click again to reverse. Sources: Steamer, Steamer600, and OOPSY 2027 projections (FanGraphs), Scoresheet 2026 player list. Built {BUILT}.<p class="credit">', fh, count=1, flags=re.S)
_t = re.sub(r'<script>.*', '', fh, flags=re.S).replace('FIP', ''); print('FT mentions:', [_t[m.start()-60:m.end()+20] for m in re.finditer('FT', _t)])
open(f'{OUT}/pitchers.html', 'w', encoding='utf-8').write(fh)

# ------------------------------------------------------------------ depth + defense (copies with the mock nav)
for src, dst in (('scoresheet_depth.html', 'depth.html'), ('scoresheet_defense.html', 'defense.html')):
    t = open(f'{SITE}/{src}', encoding='utf-8').read()
    t = re.sub(r'<nav>.*?</nav>', lambda m: nav(dst), t, count=1, flags=re.S)
    t = t.replace('href="scoresheet.html"', 'href="index.html"').replace('href="scoresheet_defense.html"', 'href="defense.html"').replace('href="scoresheet_depth.html"', 'href="depth.html"')
    open(f'{OUT}/{dst}', 'w', encoding='utf-8').write(t)
open(f'{OUT}/mock_draft.js', 'w').write('// BL Mock Draft picks: {mlbam, name, to, rd, pk}\nwindow.MOCK_DRAFT=[];\n')

# ------------------------------------------------------------------ team labels + Matt's team highlight (both pages)
# mock_draft.js holds MOCK_ORDER (draft slots 1-24), MOCK_ME (Matt's slot) and the picks. A pick's `to` may be a slot number or an owner string.
HELP = ("const MO=window.MOCK_ORDER||[],ME=window.MOCK_ME||0;"
        "const SLOT=t=>typeof t==='number'?t:(MO.findIndex(o=>o===t)+1)||0;"
        "const SHORT=t=>{const o=typeof t==='number'?(MO[t-1]||('#'+t)):String(t);const a=o.split(/[\\/,]/)[0].trim().split(' ');return a[a.length-1]};"
        "const MINE=d=>!!d&&!!ME&&SLOT(d.to)===ME;\n")
for f in ('index.html', 'pitchers.html'):
    t = open(f'{OUT}/{f}', encoding='utf-8').read()
    t = rep(t, "Drafted → ${d.to}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`",
            "Drafted → ${SHORT(d.to)}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`")
    t = rep(t, '<script>const C=', '<script>' + HELP + 'const C=')
    if f == 'index.html':
        t = rep(t, "`<tr class=\"${STD[RIX.get(r)]==='D'?'drafted':''}\">`",
                "`<tr class=\"${STD[RIX.get(r)]==='D'?(MINE(DR[PIN[RIX.get(r)]])?'mine':'drafted'):''}\">`")
        t = rep(t, '</style>', ':root{--minebg:#d6f0d6}@media (prefers-color-scheme:dark){:root{--minebg:#1e3a27}}tr.mine td{background:var(--minebg)!important}</style>')
    else:
        t = rep(t, "const tc=ST[k]==='D'?'drafted':'';", "const tc=ST[k]==='D'?(MINE(DR[PIN[k]])?'mine':'drafted'):'';")
    open(f'{OUT}/{f}', 'w', encoding='utf-8').write(t)

MJS = '''// BL Mock Draft (Scoresheet "BL Mockdraft"), 24 teams, first-round order from the league email (Nov 30, 2026)
window.MOCK_ORDER = ["Eric Sutz", "Peter Antoni", "Jeff Erickson", "Michael Vogel/Carl Brownson", "Eric Moyer", "Bret Sayre",
  "John Jones/George Joyce", "Tom Cunningham/Kenny Chng", "Andy Rasor", "Joey Terrell", "John Mueller/Tom Wyliehart", "Jeremy Blachman",
  "Martin Pigg/Mark Haupt", "Doug Carter", "Andy Cleary", "Matt Houser/Andrew Guagenti/Stephen Shelby", "John Mayne/Nate Stephens",
  "Valentino Ganacias", "Kraig Smith", "Bill Sanders", "Nathan Marcou", "Max Fawcett", "Ben Zalmen", "Hunter Taylor"];
window.MOCK_ME = 16;
window.MOCK_SNAKE = true;   // pick 16 = overall 16, 33, 64, 81, 112, 129, 160, 177, 208, 225, 256, 273, 304, 321, 352, 369
// picks: {mlbam, name, to: draft slot (1-24), rd, pk}
window.MOCK_DRAFT = [];
'''
open(f'{OUT}/mock_draft.js', 'w', encoding='utf-8').write(MJS)

# ------------------------------------------------------------------ projection switch (hitters) + player flags (both pages)
FLAGJS = ("const FKEY='mock_flags';let FL=new Set();try{FL=new Set(JSON.parse(localStorage.getItem(FKEY)||'[]'))}catch(e){}"
          "const saveFL=()=>{try{localStorage.setItem(FKEY,JSON.stringify([...FL]))}catch(e){}};window.addEventListener('hashchange',()=>{if(/flags=/.test(location.hash))location.reload()});"
          "(()=>{const m=location.hash.match(/flags=([0-9,]+)/);if(m){const ids=m[1].split(',').filter(Boolean).map(Number);let n=0;ids.forEach(i=>{if(!FL.has(i)){FL.add(i);n++}});saveFL();"
          "history.replaceState(null,'',location.pathname);setTimeout(()=>{const e=document.getElementById('flnote');if(e)e.textContent=`Added ${n} flag${n===1?'':'s'} from the link.`},0)}})();"
          "const STAR=id=>id==null?'':`<span class=\"fl${FL.has(id)?' on':''}\" data-id=\"${id}\" title=\"Flag this player (saved in this browser)\">${FL.has(id)?'★':'☆'}</span>`;"
          "function shareFL(){const u=location.origin+location.pathname+'#flags='+[...FL].join(',');const e=document.getElementById('flnote');"
          "(navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(()=>{e.textContent=`Link with ${FL.size} flags copied. Send it to your co-owners; opening it adds your flags to theirs.`},"
          "()=>{e.innerHTML='Copy this link: <input readonly style=\"width:22em\" value=\"'+u+'\">'})}\n")
FLAGCSS = ('.fl{cursor:pointer;color:var(--muted);margin-right:4px;font-size:.95em}.fl.on{color:#d4a017}'
           'tr.flag td{background:#fff6d6}@media (prefers-color-scheme:dark){tr.flag td{background:#3a3417}}'
           '#flbtn{font:inherit;font-size:.85rem;padding:4px 10px;border:1px solid var(--line);border-radius:6px;background:none;color:var(--fg);cursor:pointer}'
           '#flnote{font-size:.8rem;color:var(--muted)}')
FLAGCTL = '<button id="flbtn" type="button">Share flags</button><span id="flnote"></span>'
SHOWOPT = '<option value="D">Drafted</option></select></label>'
SHOWNEW = '<option value="D">Drafted</option><option value="F">Flagged</option></select></label>'

t = open(f'{OUT}/index.html', encoding='utf-8').read()
t = rep(t, 'const C=', 'const PROJ=' + json.dumps(HPROJ) + f';const SHO={SH_OBP:.4f},SHS={SH_SLG:.4f};\n' + FLAGJS + 'const C=')
t = rep(t, SHOWOPT, SHOWNEW)
t = rep(t, '<label>Position <select id="lg">', '<label>Projections <select id="pm"><option value="B">50/50 blend</option><option value="S">Steamer</option><option value="O">OOPSY</option></select></label><label>Position <select id="lg">')
t = rep(t, '<span id="count"></span>', '<span id="count"></span>' + FLAGCTL)
t = rep(t, '</style>', FLAGCSS + '</style>')
t = rep(t, 'left:86px;width:150px;min-width:150px;max-width:150px', 'left:86px;width:168px;min-width:168px;max-width:168px')
t = rep(t, "(!sv||STD[RIX.get(r)]===sv)", "(!sv||(sv==='F'?FL.has(PIN[RIX.get(r)]):STD[RIX.get(r)]===sv))")
t = rep(t, "`<tr class=\"${STD[RIX.get(r)]==='D'?(MINE(DR[PIN[RIX.get(r)]])?'mine':'drafted'):''}\">`",
        "`<tr class=\"${STD[RIX.get(r)]==='D'?(MINE(DR[PIN[RIX.get(r)]])?'mine':'drafted'):''}${FL.has(PIN[RIX.get(r)])?' flag':''}\">`")
t = rep(t, "${c.f==='txt'?v:fmt(v,c.f)}</td>", "${i===NI?STAR(PIN[RIX.get(r)]):''}${c.f==='txt'?v:fmt(v,c.f)}</td>")
t = rep(t, "applyW();render();</script>", r"""
let PM='B';try{const s=localStorage.getItem('mock_pm');if(s==='S'||s==='O')PM=s}catch(e){}
document.getElementById('pm').value=PM;
function setProj(){const o=IX['OBP'],sl=IX['SLG'],op=IX['OPS'];
 B0.forEach((b,i)=>{const p=PROJ[i],hasO=p[2]!=null;let x,y;
  if(PM==='S'||(PM==='B'&&!hasO)){x=p[0];y=p[1]}else if(PM==='O'){x=hasO?p[2]:p[0]-SHO;y=hasO?p[3]:p[1]-SHS}else{x=(p[0]+p[2]+SHO)/2;y=(p[1]+p[3]+SHS)/2}
  x=Math.round(x*1000)/1000;y=Math.round(y*1000)/1000;b[o]=x;b[sl]=y;b[op]=Math.round((x+y)*1000)/1000;D[i][o]=x;D[i][sl]=y;});}
function calcWAR(){const lo=PM==='O'?.3200-SHO:.3200,ls=PM==='O'?.4098-SHS:.4098,a=IX['Adj OPS'],po=IX['Pos'],pa=IX['PA'],w=IX['WAR'],w6=IX['WAR/600'],K=600/38;
 const off=D.map(r=>K*(14.7*(r[IX['OBP']]-lo)+10.4*(r[IX['SLG']]-ls))+K*12.55*(r[IX['SB adj']]||0));
 const P={};let all=[];['C','1B','2B','3B','SS','OF'].forEach(p=>{const v=D.map((r,i)=>i).filter(i=>D[i][po]===p).sort((x,y)=>D[y][a]-D[x][a]).slice(0,p==='OF'?72:24).map(i=>off[i]);
  P[p]=v.reduce((s,x)=>s+x,0)/v.length;all=all.concat(v)});
 const m=all.reduce((s,x)=>s+x,0)/all.length,PA={};for(const p in P)PA[p]=m-P[p];PA.DH=PA['1B'];
 D.forEach((r,i)=>{const v=(off[i]+K*12.55*(r[IX['Def adj']]||0)+PA[r[po]]+20)/9.4;r[w6]=Math.round(v*100)/100;r[w]=r[pa]==null?null:Math.round(v*r[pa]/600*100)/100});
 const e=document.getElementById('padj');if(e)e.innerHTML=['C','1B','2B','3B','SS','OF'].map(p=>`${p} ${PA[p]<0?'&minus;':'+'}${Math.abs(PA[p]).toFixed(1)}`).join(', ');}
function recalc(){setProj();applyW();calcWAR();render()}
document.getElementById('pm').addEventListener('change',e=>{PM=e.target.value;try{localStorage.setItem('mock_pm',PM)}catch(x){}recalc()});
tb.addEventListener('click',e=>{const s=e.target.closest('.fl');if(!s)return;const id=+s.dataset.id;FL.has(id)?FL.delete(id):FL.add(id);saveFL();render()});
document.getElementById('flbtn').addEventListener('click',shareFL);
recalc();</script>""")
t = t.replace("OBP/SLG/OPS are a 50/50 blend of Steamer and OOPSY projections.",
              "OBP/SLG/OPS are a 50/50 blend of Steamer and OOPSY projections by default; use the Projections menu to switch to either one. Click the ☆ by a name to flag a player.")
open(f'{OUT}/index.html', 'w', encoding='utf-8').write(t)

t = open(f'{OUT}/pitchers.html', encoding='utf-8').read()
t = rep(t, 'const C=', FLAGJS + 'const C=')
t = rep(t, SHOWOPT, SHOWNEW)
t = rep(t, '<span id="count"></span>', '<span id="count"></span>' + FLAGCTL)
t = rep(t, '</style>', FLAGCSS + '</style>')
t = rep(t, "(!sv||ST[i]===sv)", "(!sv||(sv==='F'?FL.has(PIN[i]):ST[i]===sv))")
t = rep(t, "return `<tr class=\"${tc}\">`", "return `<tr class=\"${tc}${FL.has(PIN[k])?' flag':''}\">`")
t = rep(t, "`<td class=\"${c.f==='txt'?'l':''} ${c.g?'grp':''}\">${fmt(r[i],c.f)}</td>`", "`<td class=\"${c.f==='txt'?'l':''} ${c.g?'grp':''}\">${i===NI?STAR(PIN[k]):''}${fmt(r[i],c.f)}</td>`")
t = rep(t, "\nrender();\n", "\ntb.addEventListener('click',e=>{const s=e.target.closest('.fl');if(!s)return;const id=+s.dataset.id;FL.has(id)?FL.delete(id):FL.add(id);saveFL();render()});\ndocument.getElementById('flbtn').addEventListener('click',shareFL);\nrender();\n")
t = t.replace("<b>Age</b> filters use 2027 season age.", "<b>Age</b> filters use 2027 season age. Click the ☆ by a name to flag a player; flags are saved in your browser and shared with the Hitters page, and <b>Share flags</b> copies a link that adds your flags for whoever opens it.")
open(f'{OUT}/pitchers.html', 'w', encoding='utf-8').write(t)
