"""Build the BL Mock Draft pages (houserllc.com) from the bdlight.net Scoresheet pages plus fresh FanGraphs
Steamer/Steamer600/OOPSY pulls (raw/bat.txt, raw/pit.txt; pulled Nov 28 and Dec 11, 2026 through the browser).
Usage: python3 -I build.py <bdlight-site dir> <out dir>"""
import re, json, sys, unicodedata, datetime
import pandas as pd

SITE, OUT = sys.argv[1], sys.argv[2]
RAW = '/home/claude/mock/raw'
BUILT = 'Dec 11, 2026'
norm = lambda s: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())

NAV_TABS = [('index.html', 'Dashboard'), ('hitters.html', 'Hitters'), ('pitchers.html', 'Pitchers'), ('rosters.html', 'Rosters'), ('depth.html', 'Depth Charts'), ('defense.html', 'Defense')]
def nav(on):
    return ('<nav><span class="lvl">BL MOCK DRAFT</span>' + ''.join(
        f'<a href="{f}"{" class=\"on\"" if f == on else ""}>{t}</a>' for f, t in NAV_TABS) +
        '<a class="hlogo" href="index.html" title="Mock draft home" style="margin-left:auto;padding:2px 0 4px 10px;border:0;line-height:0"><img src="/icons/h-logo.svg" alt="Mock draft home" width="42" height="42"></a></nav>')

def grab(h, name):
    m = re.search(r'const ' + name + r'=(\[.*?\]);', h, re.S)
    return json.loads(m.group(1)), m

def rep(h, a, b, n=1):
    assert h.count(a) >= 1, a[:80]
    return h.replace(a, b, n)

# ------------------------------------------------------------------ hitters
# Names/teams from the Nov 28 pull (raw/bat.txt); projections from the Dec 11 pull (raw/bat_dec11.txt: mlbam,S600 OBP,SLG,OOPSY OBP,SLG,Steamer PA)
old = pd.DataFrame([l.split('|') for l in open(f'{RAW}/bat.txt', encoding='utf-8').read().strip().split('\n')],
                   columns=['mlbam', 'name', 'team', 'sOBP', 'sSLG', 'oOBP', 'oSLG'])
old['mlbam'] = old.mlbam.astype(int)
NEWB = [t.split(',') for t in open(f'{RAW}/bat_dec11.txt').read().split('\n', 1)[1].split()]
NEWB += [t.split(',') for t in open(f'{RAW}/bat_dec23.txt').read().split('\n', 1)[1].split()]   # the 108 hitters bdlight added after Dec 5
nb = pd.DataFrame(NEWB, columns=['mlbam', 'sOBP', 'sSLG', 'oOBP', 'oSLG', 'PA'])
for c in nb.columns: nb[c] = pd.to_numeric(nb[c], errors='coerce')
nb['mlbam'] = nb.mlbam.astype(int)
for c in ['sOBP', 'sSLG', 'oOBP', 'oSLG']: nb[c] = nb[c] / 1000
_nm = pd.read_csv(f'{SITE}/tools/bdl/bdl_site_values.csv').drop_duplicates('mlbam').set_index('mlbam').Player.to_dict()
nb = nb.merge(old[['mlbam', 'name', 'team']], on='mlbam', how='left')
_t26 = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').dropna(subset=['MLBAM']).drop_duplicates('MLBAM')
_nm2 = {int(m): re.sub(r'\(.*?\)', '', f'{a} {b}').strip() for m, a, b in zip(_t26.MLBAM, _t26.firstName.fillna(''), _t26.lastName.fillna(''))}
nb['name'] = nb.name.fillna(nb.mlbam.map(_nm)).fillna(nb.mlbam.map(_nm2)); nb['team'] = nb.team.fillna('')
bat = nb[['mlbam', 'name', 'team', 'sOBP', 'sSLG', 'oOBP', 'oSLG']].dropna(subset=['name']).copy()
# Japanese signings Scoresheet added in December (not in bdlight's lines or the Dec 11 pull): FanGraphs pulled Dec 19
SH_OBP, SH_SLG = 0.0045, 0.0078   # OOPSY-to-Steamer level shift (see below)
_A26 = {int(m): int(a) + 1 for m, a in pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').dropna(subset=['MLBAM', 'age'])[['MLBAM', 'age']].values}
NEWJ = {831664: dict(name='Teruaki Sato', team='CHC', age=28, lines=[('3B', 2.65)], pa=489, sb=7, cs=3,   # 3B per Scoresheet; league-average 3B range (no MLB fielding data)
                     sOBP=.321, sSLG=.488, oOBP=.303, oSLG=.460)}
# .700+ Steamer600 or OOPSY OPS hitters outside bdlight's list (Dec 23): ranges from the range model; 'avg' = position average, no defense adjustment
RAVG = {'1B': 1.85, '2B': 4.25, '3B': 2.65, 'SS': 4.75, 'OF': 2.10}
for l in open(f'{RAW}/extra_hitters_dec23.txt', encoding='utf-8').read().strip().split('\n'):
    if l.startswith('#'): continue
    f = l.split('|'); n = lambda x: None if x == '' else float(x) / 1000
    so, ss_, oo, os_ = n(f[4]), n(f[5]), n(f[6]), n(f[7])
    if so is None: so, ss_ = oo + SH_OBP, os_ + SH_SLG      # OOPSY only: shown at Steamer's level, like the blend
    NEWJ[int(f[0])] = dict(name=f[1], team=f[2], age=int(f[3]) if f[3] else _A26.get(int(f[0])), sOBP=so, sSLG=ss_, oOBP=oo, oSLG=os_, pa=int(f[8]) if f[8] else None,
                           sb=int(f[9]) if f[9] else 0, cs=int(f[10]) if f[10] else 0,
                           lines=[(x.split(':')[0], None if x.split(':')[1] == 'avg' else float(x.split(':')[1])) for x in f[11].split(',')])
bat = pd.concat([bat[~bat.mlbam.isin(NEWJ)], pd.DataFrame([dict(mlbam=k, **{c: v[c] for c in ['name', 'team', 'sOBP', 'sSLG', 'oOBP', 'oSLG']}) for k, v in NEWJ.items()])], ignore_index=True)
bat['k'] = bat.name.map(norm)
# OOPSY runs below Steamer's league level (PA-weighted, 263 hitters with 350+ Steamer PA and both projections:
# Dec 11 pull, 252 hitters: OOPSY .0045 OBP and .0078 SLG below Steamer600), so OOPSY is moved to Steamer's level before averaging, as BDL was.
SH_OBP, SH_SLG = 0.0045, 0.0078
ids = pd.read_csv(f'{SITE}/tools/bdl/bdl_site_values.csv')
ids['k'] = ids.Player.map(norm)
byid = bat.set_index('mlbam')

h = open(f'{SITE}/scoresheet.html', encoding='utf-8').read()
C, mc = grab(h, 'C'); D, md = grab(h, 'D'); IX = {c['n']: i for i, c in enumerate(C)}
# bdlight widened its list after Dec 5 (also blend OPS above .700, or range .02+ above the position average): add those lines,
# with their ranges/defense/SB from the current bdlight page, keeping the Dec 5 page as the template
BDLNOW = '/home/claude/bdlight-site'
_hn = open(f'{BDLNOW}/scoresheet.html', encoding='utf-8').read(); _NC, _ = grab(_hn, 'C'); _ND, _ = grab(_hn, 'D'); _NIX = {c['n']: i for i, c in enumerate(_NC)}
_have = {r[IX['Player']] for r in D}; _add = [r for r in _ND if r[_NIX['Player']] not in _have]
D += [[r[_NIX[c['n']]] if c['n'] in _NIX else None for c in C] for r in _add]
print('hitter lines added from the current bdlight list:', len(_add))
# teams (and missing ages) from the current bdlight page: players who signed after Dec 5 (Jeffers, Suzuki, Bohm, ...) had a blank team
_cur = {r[_NIX['Player']]: r for r in _ND}; _nt = 0
for r in D:
    c = _cur.get(r[IX['Player']])
    if c and c[_NIX['Team']] and c[_NIX['Team']] != r[IX['Team']]: r[IX['Team']] = c[_NIX['Team']]; _nt += 1
    if c and r[IX['Age']] is None and c[_NIX['Age']] is not None: r[IX['Age']] = c[_NIX['Age']]
print('teams updated from the current bdlight list:', _nt)
# players whose 2026 season was in KBO or NPB (FanGraphs, checked Dec 24) and who have no MLB deal: Scoresheet can't draft them
FOREIGN = {'Austin Dean', 'Matt Davidson', 'Keston Hiura', 'Harold Castro', 'Sam Hilliard', 'Victor Reyes', 'Guillermo Heredia', 'Yonathan Perlaza',
           'Jeong Choi', 'Euiji Yang', 'Aderlin Rodríguez', 'Franmil Reyes', 'Tyler Nevin', 'Alexander Canario', 'Bob Seymour'}
_n0 = len(D); D[:] = [r for r in D if r[IX['Player']].split(' ', 1)[1] not in FOREIGN]
print('foreign-league lines removed:', _n0 - len(D))
# bdlight's conversions, fitted on its lines: Def adj = 0.54 x (range - position average) (+ error adj, 0 here); SB adj from the nearest SB/CS line
_SBT = sorted({(r[_NIX['SB']], r[_NIX['CS']], r[_NIX['SB adj']]) for r in _ND if r[_NIX['SB']] is not None})
_sba = lambda sb, cs: min(_SBT, key=lambda t: abs(t[0] - sb) + 2 * abs(t[1] - cs))[2]
SLOPE = {'1B': .543, '2B': .540, '3B': .529, 'SS': .560, 'OF': .538}
for _id, _j in NEWJ.items():
    if _j['name'] in FOREIGN: continue
    _ps = [p for p, _ in _j['lines']]
    for _p, _rg in _j['lines']:
        _r = [None] * len(C)
        if _p in RAVG and _rg is None: _rg = RAVG[_p]
        _r[IX['Rk']] = 0; _r[IX['Pos Rk']] = 0; _r[IX['Player']] = f"{_p} {_j['name']}"; _r[IX['Team']] = _j['team']; _r[IX['Age']] = _j['age']
        _r[IX['Pos']] = _p; _r[IX['Other Pos']] = '/'.join(x for x in _ps if x != _p); _r[IX['SB']] = _j['sb']; _r[IX['CS']] = _j['cs']
        _r[IX['SB adj']] = _sba(_j['sb'], _j['cs']); _r[IX['Proj Rng']] = _rg if _p in RAVG else None
        _r[IX['Err adj']] = 0.0; _r[IX['Def adj']] = round(SLOPE[_p] * (_rg - RAVG[_p]), 3) if _p in RAVG else 0.0
        if _p == 'C': _r[IX['C SB']] = _r[IX['C CS']] = None; _r[IX['C def']] = 0.0
        _r[IX['OBP']] = _r[IX['SLG']] = _r[IX['OPS']] = _r[IX['Adj OPS']] = _r[IX['VORP 20']] = 0.0
        D.append(_r)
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
LG_OBP, LG_SLG, TPG, RPW, REPL = .3203, .4104, 38.0, 9.4, 20.0   # Steamer PA-weighted league; RPW from Pythagenpat at 4.36 R/G
PA = {int(r.mlbam): int(r.PA) for r in nb.itertuples() if pd.notna(r.PA)}
PA.update({k: v['pa'] for k, v in NEWJ.items() if v['pa']})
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

h = re.sub(r'<nav>.*?</nav>', lambda m: nav('hitters.html'), h, count=1, flags=re.S)
h = rep(h, '<title>Scoresheet 2027 Rankings</title>', '<title>BL Mock Draft: Hitters</title>')
h, _n = re.subn(r'<p class="sub">Hitters projected for 1\.0\+ WAR by Steamer600[^<]*</p>\n<p class="sub">OBP/SLG/OPS are a 50/50 blend of Steamer600 and BDL projections\.[^<]*</p>', lambda m:
        f'<p class="sub">Hitters projected for 1.0+ WAR by Steamer600, a blend OPS above .700, or a Scoresheet range .02+ above the position average (bdlight.net&rsquo;s list) · one line per eligible position · {len(D)} lines</p>\n'
        '<p class="sub">OBP/SLG/OPS are a 50/50 blend of Steamer and OOPSY projections. Defensive ranges and errors are projected by Claude. '
        'WAR is a Scoresheet version of FanGraphs WAR, using Steamer playing time (the PA column). See below for more details.</p>', h, count=1); assert _n == 1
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
        '<b>OBP and SLG</b> average Steamer and OOPSY (both FanGraphs, pulled Dec 11). OOPSY projects a lower league level than Steamer '
        '(about 5 points of OBP and 8 of SLG for regulars), so OOPSY is moved up to Steamer&rsquo;s level first; that leaves the ranking order '
        'to the two systems&rsquo; player-by-player differences and keeps hitters OOPSY doesn&rsquo;t project from being overrated. '
        'Hitters without an OOPSY line use Steamer alone.<br><b>Adj OPS</b> = OPS plus a defense adjustment and a stolen-base adjustment '
        '(both in OPS terms; projected ranges are on the <a href="defense.html">Defense</a> tab).')
a = h.index('<br>\n<b>OBP weight.</b>'); b = h.index('Replacement levels: <span id="repl">')
WARTXT = (f'<b>WAR</b> is a Scoresheet version of FanGraphs WAR, using Steamer playing time (the <b>PA</b> column). Runs come from Scoresheet&rsquo;s own sim, measured on '
        f'2,700 team-seasons of 20+ team BLs (2022&ndash;26): team runs per game rise 14.7 per point of OBP and 10.4 per point of SLG, so OBP counts about 1.4&times; SLG here, '
        f'unlike Adj OPS. Batting runs compare OBP/SLG with the Steamer league average (.320/.410; for OOPSY alone, OOPSY&rsquo;s own level, about 5 and 8 points lower). Stolen-base and defense runs replace FanGraphs&rsquo; baserunning and '
        f'Statcast fielding runs (OAA-based, which FanGraphs adopted in place of UZR) with the SB adj and Def adj columns (projected Scoresheet range and errors, or catcher arm). The <b>positional adjustment</b> is recalculated for Scoresheet, '
        f'because FanGraphs&rsquo; values reflect MLB fielding, which Scoresheet&rsquo;s ranges already capture: it is how far each position&rsquo;s starter pool '
        f'(top 24 lines at each position by Adj OPS, top 72 in the OF) falls short of the overall starter average on offense, in runs per 600 PA: '
        + '<span id="padj">' + ', '.join(f'{p} {v:+.1f}'.replace('-', '&minus;') for p, v in PADJ.items() if p != 'DH') + f'</span> with the projections selected above (DH uses 1B, as VORP does; FanGraphs uses C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF &minus;7.5, '
        f'1B &minus;12.5, DH &minus;17.5). Replacement level is FanGraphs&rsquo; 20 runs per 600 PA below average, and {RPW} runs = 1 win (Scoresheet&rsquo;s 4.36 runs per team-game). '
        f'<b>WAR/600</b> is the same thing per 600 PA. Compared with VORP, WAR/600 ranks players almost the same way; it moves high-OBP hitters up (the 1.4 OBP weight) '
        f'and outfielders down a little (VORP&rsquo;s OF baseline is the 61st outfielder, deeper than the average-starter baseline). Most of the difference in WAR comes from '
        f'playing time, which drops prospects and part-timers.<br>')
RL = 'Replacement levels: <span id="repl"></span>.'
h = h[:a] + '<br>' + RL + '<br>' + WARTXT[:-4] + h[b + len(RL):]
f0 = h.index('<footer>'); f1 = h.index('<p class="credit">')
h = h[:f0] + ('<footer>Click a header to sort; click again to reverse. Sources: Steamer600 and OOPSY 2027 projections (FanGraphs, Dec 11; Dec 23 for hitters added later), '
              'FanGraphs fielding and catcher data 2024&ndash;26, Scoresheet player files and 2022&ndash;26 league results; range, error, and catcher '
              f'models fitted to Scoresheet\'s published 2026 ratings. Stolen bases are Steamer600, from the bdlight.net rankings; PA are Steamer (Dec 11; Dec 23 for the hitters bdlight added after Dec 5, and Dec 19 for Sato). Ages are 2027 season ages (age on June 30, 2027). Built {BUILT}.') + h[f1:]
assert 'BDL' not in h and 'id="mlb"' not in h, [m.start() for m in re.finditer('BDL', h)][:5]
open(f'{OUT}/hitters.html', 'w', encoding='utf-8').write(h)

# ------------------------------------------------------------------ pitchers
# Dec 11 pull (raw/pit_dec11.txt): id|name|team|GS|G|SV|Steamer IP,ERA,FIP,WHIP,K%,BB%,WAR,RA9-WAR|Steamer600 IP,RA9-WAR|OOPSY (same 8)
SK = ['IP', 'ERA', 'FIP', 'WHIP', 'K', 'BB', 'WAR', 'RA9']
def _sys(t):
    v = [None if x == '' else float(x) for x in t.split(',')] if t else None
    return dict(zip(SK, v)) if v else None
PR = []
for l in open(f'{RAW}/pit_dec11.txt', encoding='utf-8').read().strip().split('\n'):
    f = l.split('|') + [''] * 9
    s6 = [float(x) for x in f[7].split(',')] if f[7] else None
    PR.append(dict(mlbam=int(f[0]), name=f[1], team=f[2], GS=float(f[3]), G=float(f[4]), SV=float(f[5]), S=_sys(f[6]), s6IP=s6[0] if s6 else None,
                   s6R=s6[1] if s6 else None, O=_sys(f[8])))
tsv = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').drop_duplicates('MLBAM').set_index('MLBAM')
BD = {838343: '1999-11-15', 804267: '2002-01-17', 690279: '2000-02-23', 663567: '1997-04-18', 666205: '1997-10-07', 800600: '2003-02-10',
      593423: '1993-03-21', 594027: '1991-01-09', 814490: '2002-08-25', 641482: '1994-12-10', 805345: '1999-01-22', 824620: '2001-11-19', 808955: '1997-08-31'}
def age(i):
    if i in BD: pass   # known birthdate wins (Scoresheet lists December additions at their current age)
    elif i in tsv.index and pd.notna(tsv.loc[i, 'age']): return int(tsv.loc[i, 'age']) + 1   # Scoresheet 2026 age + 1 = 2027 season age
    if i not in BD: return None
    d = datetime.date.fromisoformat(BD[i]); ref = datetime.date(2027, 6, 30)
    return ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))
def role(r):
    # RP = Scoresheet SR, or projected in relief by Steamer600 (65 IP); SP otherwise. Scoresheet's P covers every non-SR pitcher.
    if r['mlbam'] in tsv.index and tsv.loc[r['mlbam'], 'pos'] == 'SR': return 'RP'
    if r['s6IP'] is not None: return 'SP' if r['s6IP'] > 100 else 'RP'
    return 'SP' if r['G'] > 0 and r['GS'] / r['G'] > 0.5 else 'RP'
def sysvals(d, r600):
    v = [d[k] for k in SK] + [r600]
    v.append(None if v[7] is None or r600 is None else (v[7] + r600) / 2)
    return v
rows = []; PSYS = {}
for r in PR:
    ro = role(r); full = 200 if ro == 'SP' else 65
    S = O = None
    if r['S']:
        s600 = None if r['s6R'] is None else r['s6R'] * full / r['s6IP']           # Steamer600 at the full workload for the role
        S = sysvals(r['S'], s600)
    if r['O'] and r['O']['IP']:
        O = sysvals(r['O'], r['O']['RA9'] / r['O']['IP'] * full)                  # OOPSY RA9-WAR per IP x full workload
    have = [x for x in (S, O) if x]
    B = [None if all(h[j] is None for h in have) else sum(h[j] for h in have if h[j] is not None) / sum(1 for h in have if h[j] is not None) for j in range(10)]
    B[9] = (B[7] + B[8]) / 2
    ipS = r['S']['IP'] if r['S'] else r['O']['IP']
    if ipS < 20 and not (r['s6R'] or 0) >= 2.8: continue                         # tiny-IP minor leaguers; keeps injured aces (Ragans, Greene)
    rnd = lambda v: [None if x is None else round(x, 2) for x in v]
    PSYS[r['mlbam']] = [rnd(B), rnd(S or B), rnd(O or (S or B))]
    rows.append(dict(mlbam=r['mlbam'], Player=r['name'], Team=r['team'], Age=age(r['mlbam']), Role=ro, IP=B[0], ERA=B[1], FIP=B[2], WHIP=B[3],
                     K=B[4], BB=B[5], WAR=B[6], RA9=round(B[7], 2), R600=round(B[8], 2), AVG=round(B[9], 2), SV=r['SV'], oops=O is not None, s6adj=False))
X = pd.DataFrame(rows)
keep = (X.AVG >= 1.0) | ((X.Role == 'RP') & (X.R600 >= 0.7))
X = X[keep].sort_values('AVG', ascending=False).reset_index(drop=True)
print('pitchers', len(X), X.Role.value_counts().to_dict(), 'no OOPSY:', (~X.oops).sum(), 'no age:', X[X.Age.isna()].Player.tolist())
X['Age'] = X.Age.fillna(0)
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
        col('Avg RA9-WAR', 'f1', 'Average of RA9-WAR and 600 RA9-WAR', g=1)]
PDAT = [[i + 1, r.Player, r.Team, '', int(r.Age), r.Role, None if pd.isna(r.IP) else (0 if r.IP < 5 else int(r.IP)), r.ERA, r.FIP, r.WHIP, r.K, r.BB, abs(r.WAR) if abs(r.WAR) < 0.05 else r.WAR,
         abs(r.RA9) if abs(r.RA9) < 0.005 else r.RA9, r.R600, r.AVG] for i, r in X.iterrows()]
PIN = X.mlbam.tolist()
a = fh.index('<script>const C='); b = fh.index('</script></main></body></html>')
js = ('<script>const C=' + json.dumps(PCOL, ensure_ascii=False) + ';\nconst D=' + json.dumps(PDAT, ensure_ascii=False, separators=(',', ':')) +
      ';\nconst PIN=' + json.dumps(PIN) + ';\nconst PSYS=' + json.dumps([PSYS[m] for m in PIN], separators=(',', ':')) + ';\n' + r'''const XF=(r,v)=>r[IX['Role']]===v;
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
let PM='B';try{const s=localStorage.getItem('mock_pm');if(s==='S'||s==='O')PM=s}catch(e){}
function setProj(){const j=PM==='S'?1:PM==='O'?2:0,c0=IX['IP'];D.forEach((r,i)=>{const v=PSYS[i][j];for(let k=0;k<10;k++)r[c0+k]=v[k]});
 const ord=D.map((r,i)=>i).sort((a,b)=>D[b][IX['Avg RA9-WAR']]-D[a][IX['Avg RA9-WAR']]);ord.forEach((i,k)=>D[i][IX['Rk']]=k+1)}
const pmE=document.getElementById('pm');if(pmE){pmE.value=PM;pmE.addEventListener('change',e=>{PM=e.target.value;try{localStorage.setItem('mock_pm',PM)}catch(x){}setProj();render()})}
setProj();
render();
''')
fh = fh[:a] + js + fh[b:]
fh = fh.replace('<script src="ft_draft.js"></script>', '<script src="mock_draft.js"></script>').replace('tr.drafted td:nth-child(6){text-decoration:none}', 'tr.drafted td:nth-child(4){text-decoration:none}')
fh, _n = re.subn(r'<nav>.*?</nav>(<div class="subnav"[^>]*>.*?</div>)*', lambda m: nav('pitchers.html'), fh, count=1, flags=re.S); assert _n == 1 and '<div class="subnav"' not in fh
fh = rep(fh, '<title>FT Pitchers</title>', '<title>BL Mock Draft: Pitchers</title>') if '<title>FT Pitchers</title>' in fh else re.sub(r'<title>.*?</title>', '<title>BL Mock Draft: Pitchers</title>', fh, 1)
a = fh.index('<h1>'); b = fh.index('<div class="controls">')
fh = fh[:a] + (f'<h1>BL Mock Draft: Pitchers</h1><p class="sub">Pitchers with Avg RA9-WAR of 1.0+ (50/50 Steamer and OOPSY), plus relievers with 600 RA9-WAR of 0.7+ · {len(X)} pitchers</p>\n') + fh[b:]
fh = re.sub(r'<label>Show <select id="st">.*?</select></label>', '<label>Show <select id="st"><option value="">All</option><option value="A">Available</option><option value="D">Drafted</option></select></label>', fh, count=1, flags=re.S)
fh = re.sub(r'<label>FT team <select id="ftt">.*?</select></label>', '<label>Projections <select id="pm"><option value="B">50/50 blend</option><option value="S">Steamer</option><option value="O">OOPSY</option></select></label>', fh, count=1, flags=re.S)
a = fh.index('<div class="explain">'); b = fh.index('<footer>')
nO = int((~X.oops).sum())
fh = fh[:a] + (
    '<div class="explain"><b>BL Mock Draft.</b> Scoresheet&rsquo;s offseason mock league drafts 16 rounds. <b>Available</b> = not yet drafted; '
    'drafted players show the drafting owner and pick as picks come in, and Matt&rsquo;s team is shaded green (snake draft from slot 16: picks 16, 33, 64, 81, 112, 129, 160, 177, ...). <b>Age</b> filters use 2027 season age.<br>'
    '<b>Projections.</b> By default every column is a 50/50 average of Steamer and OOPSY (FanGraphs, pulled Dec 11); the Projections menu switches to either one alone (the list of pitchers stays the same). The two systems use the same FanGraphs '
    'playing time, so IP is nearly always identical. <b>600 RA9-WAR</b> is a full-workload value: <b>200 IP for starters and 65 for relievers</b>, '
    'the same workloads Steamer600 uses. OOPSY has no Steamer600 equivalent, so its RA9-WAR per inning is scaled to the pitcher&rsquo;s workload '
    '(Steamer600 RA9-WAR is scaled the same way in the rare case it disagrees with the role). <b>Avg RA9-WAR</b> '
    'averages RA9-WAR and 600 RA9-WAR, splitting the difference between expected playing time and full health. RA9-WAR is measured against each '
    f'system&rsquo;s own replacement level, so the two can be averaged directly. {nO} pitchers have no OOPSY line and use Steamer alone '
    '(OOPSY covers about 800 pitchers). Pitchers Steamer projects for no 2027 innings (injured, such as Cole Ragans and Hunter Greene) are listed only '
    'if their full-workload value is high enough to qualify. <b>Role:</b> RP = an SR on Scoresheet&rsquo;s 2026 player list, or a pitcher Steamer600 '
    'projects in relief (65 IP); everyone else is SP. Ohtani&rsquo;s line is his pitching only.</div>\n') + fh[b:]
fh = re.sub(r'<footer>.*?<p class="credit">', f'<footer>Click a header to sort; click again to reverse. Sources: Steamer, Steamer600, and OOPSY 2027 projections (FanGraphs), Scoresheet 2026 player list. Ages are 2027 season ages (age on June 30, 2027). Built {BUILT}.<p class="credit">', fh, count=1, flags=re.S)
_t = re.sub(r'<script>.*', '', fh, flags=re.S).replace('FIP', ''); print('FT mentions:', [_t[m.start()-60:m.end()+20] for m in re.finditer('FT', _t)])
open(f'{OUT}/pitchers.html', 'w', encoding='utf-8').write(fh)

# ------------------------------------------------------------------ depth + defense (copies with the mock nav)
for src, dst in (('scoresheet_depth.html', 'depth.html'), ('scoresheet_defense.html', 'defense.html')):
    t = open(f'{SITE}/{src}', encoding='utf-8').read()
    t = re.sub(r'<nav>.*?</nav>', lambda m: nav(dst), t, count=1, flags=re.S)
    t = t.replace('href="scoresheet.html"', 'href="hitters.html"').replace('href="scoresheet_defense.html"', 'href="defense.html"').replace('href="scoresheet_depth.html"', 'href="depth.html"')
    open(f'{OUT}/{dst}', 'w', encoding='utf-8').write(t)
open(f'{OUT}/mock_draft.js', 'w').write('// BL Mock Draft picks: {mlbam, name, to, rd, pk}\nwindow.MOCK_DRAFT=[];\n')

# ------------------------------------------------------------------ team labels + Matt's team highlight (both pages)
# mock_draft.js holds MOCK_ORDER (draft slots 1-24), MOCK_ME (Matt's slot) and the picks. A pick's `to` may be a slot number or an owner string.
HELP = ("const MO=window.MOCK_ORDER||[],ME=window.MOCK_ME||0;"
        "const SLOT=t=>typeof t==='number'?t:(MO.findIndex(o=>o===t)+1)||0;"
        "const SHORT=t=>{const o=typeof t==='number'?(MO[t-1]||('#'+t)):String(t);const a=o.split(/[\\/,]/)[0].trim().split(' ');return a[a.length-1]};"
        "const MINE=d=>!!d&&!!ME&&SLOT(d.to)===ME;\n")
for f in ('hitters.html', 'pitchers.html'):
    t = open(f'{OUT}/{f}', encoding='utf-8').read()
    t = rep(t, "Drafted → ${d.to}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`",
            "Drafted → ${SHORT(d.to)}${d.rd?' ('+d.rd+(d.pk?'.'+d.pk:'')+')':''}`")
    t = rep(t, '<script>const C=', '<script>' + HELP + 'const C=')
    if f == 'hitters.html':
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
          "const STAR=id=>id==null||typeof id!=='number'?'':`<span class=\"fl${FL.has(id)?' on':''}\" data-id=\"${id}\" title=\"Flag this player (saved in this browser)\">${FL.has(id)?'★':'☆'}</span>`;"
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

t = open(f'{OUT}/hitters.html', encoding='utf-8').read()
t = rep(t, 'const C=', 'const PROJ=' + json.dumps(HPROJ) + f';const SHO={SH_OBP:.4f},SHS={SH_SLG:.4f};\n' + FLAGJS + 'const C=')
t = rep(t, SHOWOPT, SHOWNEW)
# Projections menu goes after the Position filter, so Position sits next to Age
_m = re.search(r'<label>Position <select id="lg">.*?</select></label>', t, re.S); assert _m
t = t[:_m.end()] + '<label>Projections <select id="pm"><option value="B">50/50 blend</option><option value="S">Steamer</option><option value="O">OOPSY</option></select></label>' + t[_m.end():]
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
function calcWAR(){const lo=PM==='O'?.3203-SHO:.3203,ls=PM==='O'?.4104-SHS:.4104,a=IX['Adj OPS'],po=IX['Pos'],pa=IX['PA'],w=IX['WAR'],w6=IX['WAR/600'],K=600/38;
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
open(f'{OUT}/hitters.html', 'w', encoding='utf-8').write(t)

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
# drafted rows: a darker shade than the striped rows, muted and struck through (same on both pages; team 16's picks stay green)
DRCSS = ('#t tbody tr.drafted td{background:#e2ded3!important;color:var(--muted)!important;text-decoration:line-through}'
         '@media (prefers-color-scheme:dark){#t tbody tr.drafted td{background:#262b33!important}}')
for f, sc in (('hitters.html', 8), ('pitchers.html', 4)):
    t = open(f'{OUT}/{f}', encoding='utf-8').read()
    t = rep(t, '</style>', DRCSS + f'#t tbody tr.drafted td:nth-child({sc}){{text-decoration:none}}</style>')
    open(f'{OUT}/{f}', 'w', encoding='utf-8').write(t)

# ------------------------------------------------------------------ shared data + Dashboard (index.html) + Rosters
# data.js: hitter lines, projections, pitchers, BA prospects. mock_calc.js: VORP/WAR (same math as the Hitters page), flags, picks, roster slots.
NI_, TI_, AI_, POI_ = IX['Player'], IX['Team'], IX['Age'], IX['Pos']
HDATA = [[HPIN[i], r[NI_].split(' ', 1)[1], r[TI_] or '', r[AI_], r[POI_], r[IX['SB adj']] or 0, r[IX['Def adj']] or 0, r[IX['Proj Rng']], r[IX['PA']]]
         for i, r in enumerate(D)]
PDATA = [[int(r.mlbam), r.Player, r.Team or '', int(r.Age), r.Role] + [[None if v[0] is None else (0 if v[0] < 5 else int(v[0])), v[1], v[7], v[8], v[9]] for v in PSYS[int(r.mlbam)]]
         for r in X.itertuples()]
# BA Top 100 (pasted by Matt Nov 30, 2026: raw/ba_top100_2026-11-30.txt). IDs/ages: Scoresheet 2026 list (age+1), else MLB Stats API birthdates (raw/ba_lookup.txt)
BAL = open(f'{RAW}/ba_top100_2026-11-30.txt', encoding='utf-8').read().split('\n')
BA = [[int(m.group(1)), m.group(2).strip(), BAL[i + 1].strip(), BAL[i + 2].strip()] for i, l in enumerate(BAL) if (m := re.match(r'^(\d+)\. (.+)$', l.strip()))]
LK = {l.split('|')[0]: (int(l.split('|')[1]), l.split('|')[2]) for l in open(f'{RAW}/ba_lookup.txt', encoding='utf-8').read().strip().split('\n')}
t26 = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').dropna(subset=['MLBAM']); t26['k'] = (t26.firstName.fillna('') + t26.lastName.fillna('')).map(norm)
K26 = {}
for r in t26.itertuples(): K26.setdefault(r.k, []).append((int(r.MLBAM), None if pd.isna(r.age) else int(r.age) + 1))
ORG = {'Milwaukee Brewers': 'MIL', 'Boston Red Sox': 'BOS', 'Athletics': 'ATH', 'Los Angeles Dodgers': 'LAD', 'Tampa Bay Rays': 'TBR', 'Seattle Mariners': 'SEA',
       'Chicago White Sox': 'CHW', 'Pittsburgh Pirates': 'PIT', 'Minnesota Twins': 'MIN', 'Texas Rangers': 'TEX', 'San Diego Padres': 'SDP', 'Washington Nationals': 'WSN',
       'New York Yankees': 'NYY', 'Detroit Tigers': 'DET', 'San Francisco Giants': 'SFG', 'Cleveland Guardians': 'CLE', 'Atlanta Braves': 'ATL', 'St. Louis Cardinals': 'STL',
       'Chicago Cubs': 'CHC', 'Los Angeles Angels': 'LAA', 'Miami Marlins': 'MIA', 'Kansas City Royals': 'KCR', 'Baltimore Orioles': 'BAL', 'Cincinnati Reds': 'CIN',
       'Philadelphia Phillies': 'PHI', 'Toronto Blue Jays': 'TOR', 'Colorado Rockies': 'COL', 'Arizona Diamondbacks': 'ARI', 'New York Mets': 'NYM', 'Houston Astros': 'HOU'}
def age27(bd):
    d = datetime.date.fromisoformat(bd); ref = datetime.date(2027, 6, 30)
    return ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))
PROS = []
for rk, nm, org, pos in BA:
    if nm in LK: mid, ag = LK[nm][0], age27(LK[nm][1])
    else:
        c = K26.get(norm(nm), []); ids_ = sorted(set(x[0] for x in c)); mid = ids_[0] if len(ids_) == 1 else None; ag = next((x[1] for x in c if x[1]), None)
    PROS.append([rk, mid, nm, pos.replace(' / ', '/'), ORG.get(org, org), ag])
assert len(PROS) == 100
print('BA prospects:', len(PROS), 'without MLBAM:', sum(p[1] is None for p in PROS), 'without age:', [p[2] for p in PROS if p[5] is None])
# Houser Stats prospect ranks (bdlight.net/minors_prospects.html, current bdlight repo), ranked by chance of a 5+ WAR season.
# Matched to MLBAM ids through Scoresheet's 2026 player list (every draftable player is on it); unmatched players can't be drafted here.
BDLCUR = '/home/claude/bdlight-site'
_mh = open(f'{BDLCUR}/minors_prospects.html', encoding='utf-8').read(); _i = _mh.index('const D=')
BP, _e = json.JSONDecoder().raw_decode(_mh[_i + 8:])
BP = sorted(BP, key=lambda r: -r[13])
# id = MLBAM, or 'ss<Scoresheet #>' for players Scoresheet lists without one (pins.js maps those too)
TA = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').dropna(subset=['SSBB'])
TA['k'] = (TA.firstName.fillna('').str.replace(r'\(.*?\)', '', regex=True) + TA.lastName.fillna('')).map(norm)
TA['sid'] = [int(m) if pd.notna(m) else f'ss{int(p)}' for m, p in zip(TA.MLBAM, TA.SSBB)]
HS = []
for k, r in enumerate(BP[:200]):
    nm = r[1].rstrip('*'); ids_ = sorted(set(TA[TA.k == norm(nm)].sid), key=str)
    if len(ids_) != 1:   # Scoresheet spells some names differently (Leodalis DeVries, "Eli(round/1/2025...)"): last name + first initial or age
        parts = re.sub(r'\s+(Jr\.?|Sr\.?|II|III|IV)$', '', nm).split(' ', 1)
        cc = TA[TA.lastName.fillna('').map(norm) == norm(parts[1])] if len(parts) == 2 else TA.iloc[:0]
        cc = cc[(cc.firstName.fillna('').map(norm).str[:1] == norm(parts[0])[:1]) | ((cc.age + 1 - (r[5] + 1)).abs() <= 1)]
        ids_ = sorted(set(cc.sid), key=str)
    HS.append([k + 1, ids_[0] if len(ids_) == 1 else None, nm, r[3].split(' ')[0], r[2], int(r[5] + 1), round(r[13], 1)])
# BA Top 200 Dynasty Pitchers for 2027 (James Anderson, Dec 9, 2026; raw/ba_dynasty_sp_2026-12-09.txt), matched to Scoresheet ids like the prospects above
NICK = {k[len(c):].strip() if (c := next((c for c in ('Kansas City', 'Tampa Bay', 'San Diego', 'San Francisco', 'Los Angeles', 'New York', 'St. Louis', 'Chicago', 'Boston', 'Toronto') if k.startswith(c)), None)) else k.split(' ', 1)[-1]: v for k, v in ORG.items()}
NICK['Athletics'] = 'ATH'; NICK['Free Agent'] = 'FA'
DYN = []; _miss = []
for l in open(f'{RAW}/ba_dynasty_sp_2026-12-09.txt', encoding='utf-8').read().strip().split('\n')[1:]:
    rk, nm, hd, tm = l.split('|')
    ids_ = sorted(set(TA[TA.k == norm(nm)].sid), key=str)
    if len(ids_) != 1:
        parts = nm.split(' ', 1); cc = TA[TA.lastName.fillna('').map(norm) == norm(parts[1])]
        cc = cc[cc.firstName.fillna('').map(norm).str[:1] == norm(parts[0])[:1]]; ids_ = sorted(set(cc.sid), key=str)
    sid = ids_[0] if len(ids_) == 1 else None
    if sid is None:   # not on Scoresheet's 2026 list: use the Pitchers page id (FanGraphs) if he's there
        xm = X[X.Player.map(norm) == norm(nm)]; sid = int(xm.mlbam.iloc[0]) if len(xm) == 1 else None
    if sid is None: _miss.append(nm)
    a = TA[TA.sid == sid].age.dropna() if sid is not None else []
    ag = int(X[X.mlbam == sid].Age.iloc[0]) if sid in set(X.mlbam) else (int(a.iloc[0]) + 1 if len(a) else None)
    DYN.append([int(rk), sid, nm, hd, NICK.get(tm, tm), ag or None])
print('BA dynasty pitchers:', len(DYN), 'not matched to Scoresheet:', _miss, 'teams unmapped:', sorted(set(d[4] for d in DYN if len(d[4]) > 3)))
print('Houser prospects: top 200 by 5+ WAR season, not on Scoresheet list:', [h[2] for h in HS[:60] if h[1] is None], 'Scoresheet # only:', [h[2] for h in HS[:60] if isinstance(h[1], str)])
open(f'{OUT}/data.js', 'w', encoding='utf-8').write(
    f'// BL Mock Draft data, built {BUILT}\nwindow.MD={{LG:[.3203,.4104],SH:[{SH_OBP:.4f},{SH_SLG:.4f}],\n'
    'H:' + json.dumps(HDATA, ensure_ascii=False, separators=(',', ':')) + ',\nHP:' + json.dumps(HPROJ, separators=(',', ':')) +
    ',\nP:' + json.dumps(PDATA, ensure_ascii=False, separators=(',', ':')) + ',\nX:' + json.dumps(PROS, ensure_ascii=False, separators=(',', ':')) + ',\nHS:' + json.dumps(HS, ensure_ascii=False, separators=(',', ':')) + ',\nDY:' + json.dumps(DYN, ensure_ascii=False, separators=(',', ':')) + '};\n')

CALCJS = r'''// Shared calculations for the BL Mock Draft dashboard and rosters pages (same math as the Hitters page).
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
'''
open(f'{OUT}/mock_calc.js', 'w', encoding='utf-8').write(CALCJS)

pz = open(f'{OUT}/pitchers.html', encoding='utf-8').read()
BASECSS = pz[pz.index('<style>') + 7:pz.index('</style>')]
PAGECSS = (BASECSS + '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(460px,1fr));gap:14px;margin:12px 0}'
           '.card{border:1px solid var(--line);border-radius:8px;padding:8px 10px 10px;background:var(--bg);overflow-x:auto}.card.wide{grid-column:1/-1}'
           '.card h3{font-size:.9rem;margin:2px 0 6px}.card table{width:100%;border-collapse:collapse;font-size:.8rem}'
           '.card th{background:none;color:var(--muted);font-weight:600;text-align:right;padding:2px 4px;border-bottom:1px solid var(--line);position:static;white-space:nowrap}'
           '.card td{padding:2px 4px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}.card .l{text-align:left}'
           '.card tr.mine td{background:var(--minebg)}.card tr.flag td{background:#fff6d6}.card td.nm{max-width:132px;overflow:hidden;text-overflow:ellipsis}'
           '.card td.empty{color:var(--muted)}.big{font-weight:700}.card h3 select{font:inherit;font-size:.85rem;padding:1px 4px;margin-left:2px}.card th.srt{cursor:pointer;text-decoration:underline dotted}.card th.srt.on{color:var(--fg)}.cbox{position:fixed;top:12px;right:16px;z-index:50;background:var(--bg);border:2px solid #1a5fb4;border-radius:10px;padding:8px 14px 9px;box-shadow:0 3px 12px rgba(0,0,0,.18);text-align:right;min-width:210px}.cbox[hidden]{display:none}.cx{position:absolute;top:2px;left:6px;border:0;background:none;color:var(--muted);font-size:1.25rem;line-height:1;cursor:pointer;padding:2px 4px}.cx:hover{color:var(--fg)}.cshow{position:fixed;top:12px;right:16px;z-index:50;background:var(--bg);border:2px solid #1a5fb4;border-radius:999px;padding:4px 12px;font:inherit;font-size:.9rem;font-weight:700;color:#1a5fb4;font-variant-numeric:tabular-nums;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.15)}.cshow[hidden]{display:none}@media (prefers-color-scheme:dark){.cshow{border-color:#78aeea;color:#78aeea}}@media(max-width:700px){.cbox{top:8px;right:8px;left:auto;min-width:0;max-width:calc(100vw - 16px)}.cdown{font-size:1.5rem}.cshow{top:8px;right:8px}}.clab{font-size:.78rem;color:var(--muted);line-height:1.35}.clab b{color:var(--fg)}.cnext{border-top:1px solid var(--line);margin-top:5px;padding-top:4px}.cbox .clab[hidden]{display:none}.cdown{font-variant-numeric:tabular-nums;font-weight:700;font-size:1.9rem;line-height:1.15;margin-top:3px;color:#1a5fb4}@media (prefers-color-scheme:dark){.cbox{border-color:#78aeea}.cdown{color:#78aeea}}.card tr.both td{background:#d9ecff}.card tr.both td.nm{font-weight:700}@media (prefers-color-scheme:dark){.card tr.both td{background:#1d3550}}.gap{color:var(--bad);font-weight:600}.gap.hi{background:#ffe08a;color:#7a2600;font-weight:700}@media (prefers-color-scheme:dark){.gap.hi{background:#6b4e00;color:#ffe3b3}}.status{font-size:.9rem;margin:4px 0 0}'
           '@media (prefers-color-scheme:dark){.card tr.flag td{background:#3a3417}}')
PMSEL = '<label>Projections <select id="pm"><option value="B">50/50 blend</option><option value="S">Steamer</option><option value="O">OOPSY</option></select></label>'
def page(fname, title, h1, sub, body, js, foot):
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{title}</title><style>{PAGECSS}</style></head>\n<body><main>\n{nav(fname)}\n<h1>{h1}</h1><p class="sub">{sub}</p>\n{body}\n'
            f'<footer>{foot} Ages are 2027 season ages (age on June 30, 2027). Built {BUILT}.<p class="credit">Built with help from Claude (Anthropic).</p></footer>\n'
            '<script src="mock_draft.js"></script><script src="data.js"></script><script src="mock_calc.js"></script>\n'
            f'<script>{js}</script></main></body></html>')

DASHJS = r'''document.getElementById('pm').value=PM;document.getElementById('pm').addEventListener('change',e=>{setPM(e.target.value);redraw()});
const HCOLS=[['','',l=>STAR(l.id)],['Player','l nm',l=>l.name],['Pos','l',l=>l.pos],['Team','l',l=>l.team],['Age','',l=>l.age],['Rng','',l=>l.rng==null?'':f2(l.rng)],['VORP','',l=>fmtV(l.vorp),'vorp'],['WAR','',l=>f1(l.war),'war']];
const SORT={};try{Object.assign(SORT,JSON.parse(localStorage.getItem('mock_dsort')||'{}'))}catch(e){}
document.addEventListener('click',e=>{const th=e.target.closest('th[data-s]');if(!th)return;SORT[th.dataset.p]=th.dataset.s;try{localStorage.setItem('mock_dsort',JSON.stringify(SORT))}catch(x){}redraw()});
const OCOLS2=[['','',l=>STAR(l.id)],['Player','l nm',l=>l.name],['Pos','l',l=>l.pos],['Team','l',l=>l.team],['Age','',l=>l.age],['OBP','',l=>l.obp.toFixed(3).replace(/^0/,'')],['SLG','',l=>l.slg.toFixed(3).replace(/^0/,'')],['OPS','',l=>l.ops.toFixed(3).replace(/^0/,'')]];
let POSSEL='SS';try{POSSEL=localStorage.getItem('mock_possel')||'SS'}catch(e){}
document.addEventListener('change',e=>{if(e.target.id!=='possel')return;POSSEL=e.target.value;try{localStorage.setItem('mock_possel',POSSEL)}catch(x){}redraw()});
const POSOPT=()=>'<select id="possel">'+['C','1B','2B','3B','SS','OF','DH','SP','RP'].map(p=>`<option${p===POSSEL?' selected':''}>${p}</option>`).join('')+'</select>';
const PCOLS=[['','',p=>STAR(p.id)],['Player','l nm',p=>p.name],['Team','l',p=>p.team],['Age','',p=>p.age],['IP','',p=>p.ip],['ERA','',p=>f2(p.era)],['Avg RA9','',p=>f1(p.avg)]];
const HSCOLS=[['Rk','',x=>x.rk],['','',x=>STAR(x.id)],['Player','l nm',x=>x.name],['Pos','l',x=>x.pos],['Org','l',x=>x.org],['Age','',x=>x.age],['5+ WAR','',x=>Math.round(x.p5)+'%']];
const DYCOLS=[['BA','',x=>x.rk],['','',x=>STAR(x.id)],['Player','l nm',x=>x.name],['T','l',x=>x.hand[0]],['Team','l',x=>x.team],['Age','',x=>x.age??'']];
const XCOLS=[['BA','',x=>x.ba],['','',x=>STAR(x.id)],['Player','l nm',x=>x.name],['Pos','l',x=>x.pos],['Org','l',x=>x.org],['Age','',x=>x.age]];
const card=(t,cols,rows,cls='',pk='',rc=null)=>`<div class="card ${cls}"><h3>${t}</h3><table><thead><tr>${cols.map(c=>c[3]&&pk?`<th class="${c[1]} srt${(SORT[pk]||'vorp')===c[3]?' on':''}" data-p="${pk}" data-s="${c[3]}" title="Rank this list by ${c[0]}">${c[0]}${(SORT[pk]||'vorp')===c[3]?' ▾':''}</th>`:`<th class="${c[1]}">${c[0]}</th>`).join('')}</tr></thead><tbody>`+
 (rows.length?rows.map(r=>`<tr class="${FL.has(r.id)?'flag':''}${rc&&rc(r)?' both':''}">`+cols.map(c=>`<td class="${c[1]}">${c[2](r)}</td>`).join('')+'</tr>').join(''):`<tr><td class="l empty" colspan="${cols.length}">none available</td></tr>`)+'</tbody></table></div>';
function myPicks(){const out=[];for(let r=1;r<=16;r++)out.push((r-1)*NT+(r%2?ME:NT+1-ME));return out}
function redraw(){const H=hitters(),PI=pitchers(),X=prospects();
 // the two prospect panels; players in both top 10s are highlighted in each
 const isP=x=>/HP$/.test(x.pos),BA10=X.filter(x=>!x.drafted&&!isP(x)).slice(0,10),BAP10=X.filter(x=>!x.drafted&&isP(x)).slice(0,10),HS10=hprospects().filter(x=>!x.drafted).slice(0,10);
 const key=x=>x.id!=null?'i'+x.id:'n'+x.name.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z]/g,'');
 const kb=new Set(BA10.map(key)),kh=new Set(HS10.map(key)),inBoth=x=>kb.has(key(x))&&kh.has(key(x));
 // one row per player at the line that is best by the chosen measure (VORP or WAR), undrafted only
 const bestBy=k=>[...H.BY.values()].map(a=>a.filter(l=>l[k]!=null).sort((x,y)=>y[k]-x[k])[0]).filter(l=>l&&!l.drafted).sort((a,b)=>b[k]-a[k]);
 const AV={vorp:bestBy('vorp'),war:bestBy('war')},top=(pk,f)=>AV[SORT[pk]||'vorp'].filter(f).slice(0,10);
 const PB0=new Map(PI.map(p=>[p.id,p]));const sp=PI.filter(p=>!p.drafted&&p.role==='SP').sort((a,b)=>b.avg-a.avg),rp=PI.filter(p=>!p.drafted&&p.role==='RP').sort((a,b)=>b.avg-a.avg);
 const n=window.SS_DONE!=null?SS_DONE:PICKS.length,mine=myPicks(),nx=mine.find(p=>p>n);
 const tm=k=>window.SS_PICKTIME?SS_PICKTIME(k):NaN,ft=ms=>isNaN(ms)?'':new Date(ms).toLocaleString(undefined,{weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'});
 window.NEXT_MS=nx?tm(nx):NaN;const first=n===0&&!isNaN(tm(1))?` Draft begins ${ft(tm(1))}.`:'';
 document.getElementById('dstat').innerHTML=`${PICKS.length} pick${PICKS.length===1?'':'s'} made.${first}`+(nx?` Next pick for team ${ME}: <b>round ${Math.ceil(nx/NT)}, pick ${(nx-1)%NT+1} (#${nx})</b>, ${nx-n-1} pick${nx-n-1===1?'':'s'} away`+(isNaN(window.NEXT_MS)?'.':`, at <b>${ft(window.NEXT_MS)}</b>.`):' Team '+ME+' is done.')+(window.SS_NOTE?` <span class="sub">${SS_NOTE}</span>`:'');
 const cb=document.getElementById('cbox'),cs=document.getElementById('cshow'),has=!!nx&&!isNaN(window.NEXT_MS);cb.hidden=!has||CBX;cs.hidden=!has||!CBX;
 if(!cb.hidden)document.getElementById('clab').innerHTML=`Next Team ${ME} pick: <b>#${nx}</b> (${Math.ceil(nx/NT)}.${(nx-1)%NT+1})<br>${ft(window.NEXT_MS)} · ${nx-n-1} pick${nx-n-1===1?'':'s'} away`;
 // next pick overall (snake order)
 const k1=n+1,r1=Math.ceil(k1/NT),p1=(k1-1)%NT+1,t1=r1%2?p1:NT+1-p1,tm1=tm(k1),ce=document.getElementById('cnext');
 // last pick made
 const lp=PICKS.filter(d=>OVERALL(d)).sort((a,b)=>OVERALL(b)-OVERALL(a))[0],le=document.getElementById('clast');le.hidden=!lp;
 if(lp){const L=H.BY.get(lp.mlbam),pp=PB0.get(lp.mlbam),pos=L?L.slice().sort((a,b)=>b.vorp-a.vorp)[0].pos:pp?pp.role:'';
  le.innerHTML=`Last pick: #${OVERALL(lp)} <b>${lp.name}</b>${pos?' '+pos:''} → ${SHORT(lp.to)}`}
 ce.hidden=k1>16*NT||isNaN(tm1);if(!ce.hidden)ce.innerHTML=`Next pick: <b>Team ${t1}</b> (${SHORT(t1)}) at ${new Date(tm1).toLocaleTimeString(undefined,{hour:'numeric',minute:'2-digit'})}`;
 tick();
 // position counts: each drafted hitter at his best-VORP position; pitchers by role; others by prospect position
 const cnt={C:0,'1B':0,'2B':0,'3B':0,SS:0,OF:0,DH:0,SP:0,RP:0,Other:0};const PB=new Map(PI.map(p=>[p.id,p]));
 PICKS.forEach(d=>{const L=H.BY.get(d.mlbam);if(L){cnt[L.slice().sort((a,b)=>b.vorp-a.vorp)[0].pos]++}else if(PB.has(d.mlbam))cnt[PB.get(d.mlbam).role]++;else cnt.Other++});
 const cH='<div class="card wide"><h3>Players drafted by position</h3><table><thead><tr>'+Object.keys(cnt).map(k=>`<th>${k}</th>`).join('')+'<th>Total</th></tr></thead><tbody><tr>'+
  Object.values(cnt).map(v=>`<td class="big">${v}</td>`).join('')+`<td class="big">${n}</td></tr></tbody></table></div>`;
 // dropoffs: value of the best available at each position minus the 2nd, 3rd, and 6th best
 const drops=[];['C','1B','2B','3B','SS','OF'].forEach(p=>{const v=H.L.filter(l=>l.pos===p&&!l.drafted).sort((a,b)=>b.vorp-a.vorp);drops.push({p,u:'VORP',v:v.map(l=>l.vorp),n:v[0]&&v[0].name,f:fmtV,m:p==='OF'?3:1})});
 [['SP',sp],['RP',rp]].forEach(([p,a])=>drops.push({p,u:'Avg RA9',v:a.map(x=>x.avg),n:a[0]&&a[0].name,f:f1,m:1}));
 const K_=(d,k)=>k*d.m,g=(d,k)=>d.v.length>K_(d,k)?d.f(d.v[0]-d.v[K_(d,k)]).replace('+',''):'';
 const HI={};[1,2,5].forEach(k=>{const a=drops.slice(0,6).filter(d=>d.v.length>K_(d,k)).map(d=>[d.p,d.v[0]-d.v[K_(d,k)]]).sort((x,y)=>y[1]-x[1]).slice(0,2);HI[k]=new Set(a.map(x=>x[0]))});
 const gc=(d,k)=>`<td class="gap${HI[k].has(d.p)?' hi':''}">${d.m>1?`<span class="sub">1&minus;${K_(d,k)+1}</span> `:''}${g(d,k)}</td>`;
 const dH='<div class="card wide"><h3>Dropoffs: best available minus the 2nd, 3rd, and 6th best at each position <span class="sub">(OF: 4th, 7th, and 16th for three OF slots)</span></h3><table><thead><tr><th class="l">Pos</th><th class="l">Best available</th><th>Value</th><th>1&minus;2</th><th>1&minus;3</th><th>1&minus;6</th><th class="l">Scale</th></tr></thead><tbody>'+
  drops.map(d=>`<tr><td class="l big">${d.p}</td><td class="l">${d.n||''}</td><td>${d.v.length?d.f(d.v[0]):''}</td>${gc(d,1)}${gc(d,2)}${gc(d,5)}<td class="l">${d.u}</td></tr>`).join('')+'</tbody></table></div>';
 const OV=H.L.filter(l=>!l.drafted&&l.war!=null).sort((a,b)=>b.war-a.war);const seen=new Set(),ov=[];
 OV.forEach(l=>{if(!seen.has(l.id)){seen.add(l.id);ov.push({id:l.id,name:l.name,pos:l.pos,team:l.team,age:l.age,war:l.war})}});
 PI.filter(p=>!p.drafted).forEach(p=>ov.push({id:p.id,name:p.name,pos:p.role,team:p.team,age:p.age,war:p.ra9}));ov.sort((a,b)=>b.war-a.war);
 const OCOLS=[['','',x=>STAR(x.id)],['Player','l nm',x=>x.name],['Pos','l',x=>x.pos],['Team','l',x=>x.team],['Age','',x=>x.age],['WAR','',x=>f1(x.war)]];
 let posCard;if(POSSEL==='SP'||POSSEL==='RP'){posCard=card(`Top available at ${POSOPT()}`,PCOLS,(POSSEL==='SP'?sp:rp).slice(0,10))}else{
  const k=SORT.hpos||'vorp';posCard=card(`Top available at ${POSOPT()}`,HCOLS,H.L.filter(l=>l.pos===POSSEL&&!l.drafted&&l[k]!=null).sort((a,b)=>b[k]-a[k]).slice(0,10),'','hpos')}
 document.getElementById('dash').innerHTML=cH+dH+card('Best available overall, by WAR',OCOLS,ov.slice(0,10))+card('Top hitters available',HCOLS,top('h_all',()=>true),'','h_all')+card('Top OPS available',OCOLS2,AV.vorp.slice().sort((a,b)=>b.ops-a.ops).slice(0,10))+posCard+card('Hitters under 25',HCOLS,top('h25',l=>l.age<25),'','h25')+card('Hitters under 28',HCOLS,top('h28',l=>l.age<28),'','h28')+
  card('Hitters under 31',HCOLS,top('h31',l=>l.age<31),'','h31')+card('Top SP available',PCOLS,sp.slice(0,10))+card('SP under 30',PCOLS,sp.filter(p=>p.age<30).slice(0,10))+card('Top RP available',PCOLS,rp.slice(0,10))+
  card('Top hitting prospects available (Baseball America)',XCOLS,BA10,'','',inBoth)+card('Top prospects available (Houser Stats, hitters)',HSCOLS,HS10,'','',inBoth)+card('Top dynasty SP available (Baseball America)',DYCOLS,dynpitchers().filter(x=>!x.drafted&&x.role!=='RP').slice(0,10))+card('Top pitching prospects available (Baseball America)',XCOLS,BAP10);}
function tick(){const e=document.getElementById('cdown');if(!e||isNaN(window.NEXT_MS))return;let d=Math.max(0,Math.round((window.NEXT_MS-Date.now())/1000));const D=Math.floor(d/86400),H=Math.floor(d%86400/3600),M=Math.floor(d%3600/60),S=d%60;
 const two=x=>String(x).padStart(2,'0');e.textContent=d===0?'due now':(D?D+'d ':'')+(D||H?H+'h ':'')+(D||H?two(M):M)+'m '+two(S)+'s';const mi=document.getElementById('cmini');if(mi)mi.textContent=e.textContent}
let CBX=false;try{CBX=sessionStorage.getItem('mock_cbx')==='1'}catch(e){}
const setCBX=v=>{CBX=v;try{sessionStorage.setItem('mock_cbx',v?'1':'0')}catch(e){}redraw()};
document.getElementById('cx').addEventListener('click',()=>setCBX(true));document.getElementById('cshow').addEventListener('click',()=>setCBX(false));
setInterval(tick,1000);window.redraw=redraw;redraw();
if(window.SS_WATCH)SS_WATCH(()=>{setPicks(window.MOCK_DRAFT);redraw()});'''
dash = page('index.html', 'BL Mock Draft: Dashboard', 'BL Mock Draft: Dashboard',
            'Best available players, drafted counts, and position dropoffs, updated as picks come in. VORP and WAR for hitters below are based on similar calculations, except VORP is a rate stat and WAR has projected PA factored in. '
            'Hitter lists rank by VORP 20 by default; click VORP or WAR in a list&rsquo;s header to rank it by the other. Pitchers rank by Avg RA9-WAR. Click ☆ to flag a player.',
            f'<div class="controls">{PMSEL}<span class="status" id="dstat"></span></div><div class="grid" id="dash"></div>\n'
            '<button id="cshow" class="cshow" hidden title="Show the pick countdown">&#9201; <span id="cmini"></span></button><div id="cbox" class="cbox" hidden><button id="cx" class="cx" title="Close (reopen from the clock button)" aria-label="Close countdown">&times;</button><div class="clab" id="clab"></div><div id="cdown" class="cdown"></div><div class="clab cnext" id="clast"></div><div class="clab" id="cnext"></div></div>\n'
            '<div class="explain"><b>Hitters</b> use the Hitters page numbers for the selected projections: VORP 20 and WAR with Steamer playing time, one row per player at the position where the chosen measure is highest. '
            '<b>Pitchers</b> use the Pitchers page: Avg RA9-WAR (the average of RA9-WAR with playing time and full-workload RA9-WAR). <b>Prospects</b> are Baseball America&rsquo;s current Top 100 (as of Nov 30, 2026) and the Houser Stats hitter prospect ranks from <a href="https://bdlight.net/minors_prospects.html">bdlight.net</a>, ranked by chance of at least one 5+ WAR season (hitters only; Rk is the rank on that list, Age is 2027 season age). Players in the top 10 available on both lists are shaded blue. <b>Dynasty pitchers</b> are Baseball America&rsquo;s Top 200 Dynasty Pitchers for 2027 (James Anderson, Dec 9, 2026), a long-term fantasy ranking; the panel leaves out relievers (RP on the Pitchers page), so it lists starters and pitching prospects. <b>Drafted by position</b> counts each drafted hitter once, at his best-VORP position. <b>Dropoffs</b> compare the best available player at each position '
            'with the 2nd, 3rd, and 6th best still available (hitters in VORP points, pitchers in Avg RA9-WAR); a big number means the position thins out fast. The two biggest drops among hitter positions in each column are highlighted. <b>OF:</b> because each team starts three outfielders, the OF row compares the best available outfielder with the 4th, 7th, and 16th best (three times as deep as the other positions), so its gaps line up with a single-slot position&rsquo;s. <b>Top available at a position</b> lists the best undrafted players at the position you pick (hitters by VORP or WAR at that position, including multi-position players; pitchers by Avg RA9-WAR). <b>Top OPS</b> ranks hitters by projected OPS alone (no defense, baserunning, or position), listed at their best-VORP position. <b>Best available overall</b> mixes hitters and pitchers by WAR with projected playing time: Scoresheet WAR for hitters (at the position where it&rsquo;s highest) and RA9-WAR for pitchers. A player eligible at several positions counts at each. '
            'The snake order puts team 16 at picks 16, 33, 64, 81, 112, 129, 160, 177, and so on.</div>',
            DASHJS, 'Sources: the Hitters and Pitchers pages (Steamer and OOPSY via FanGraphs), Baseball America Top 100 and Top 200 Dynasty Pitchers, Houser Stats prospect ranks (bdlight.net).')
open(f'{OUT}/index.html', 'w', encoding='utf-8').write(dash)

ROSJS = r'''function teamCard(t,H,PI,X){const R=teamRoster(t,H,PI,X),OP=t===ME;
 // our team only: the player's other eligible positions, with projected range (C and DH have none)
 const oth=(id,pos)=>{const L=H.BY.get(id)||[];return L.filter(l=>l.pos!==pos).map(l=>l.pos+(l.rng==null?'':' '+f2(l.rng))).join(', ')};
 const row=(slot,name,id,age,v,w,rng,pk,cls='',op='')=>`<tr class="${cls}${FL.has(id)?' flag':''}"><td class="l big">${slot}</td><td class="l nm">${id!=null?STAR(id):''}${name}</td><td>${age??''}</td><td>${v}</td><td>${w}</td><td>${rng==null?'':f2(rng)}</td>${OP?`<td class="l">${op}</td>`:''}<td class="l">${pk}</td></tr>`;
 let rows=R.slot.map(s=>s.line?row(s.slot,s.line.name,s.line.id,s.line.age,fmtV(s.line.vorp),f1(s.line.war),s.line.rng,PICKTXT(s.pick),'',oth(s.line.id,s.line.pos)):row(s.slot,'<span class="empty">&mdash;</span>',null,'','','',null,'')).join('');
 rows+=R.extra.map(e=>row('Ex '+e.line.pos,e.line.name,e.line.id,e.line.age,fmtV(e.line.vorp),f1(e.line.war),e.line.rng,PICKTXT(e.pick),'',oth(e.line.id,e.line.pos))).join('');
 const sps=R.pit.filter(e=>e.p.role==='SP'),rps=R.pit.filter(e=>e.p.role==='RP');
 const prow=(lab,e)=>e?row(lab,e.p.name,e.p.id,e.p.age,'',f1(e.p.avg),null,PICKTXT(e.pick)):row(lab,'<span class="empty">&mdash;</span>',null,'','','',null,'');
 rows+=[0,1,2,3,4].map(i=>prow('SP',sps[i])).join('')+prow('RP',rps[0]);
 rows+=sps.slice(5).map(e=>prow('Ex SP',e)).join('')+rps.slice(1).map(e=>prow('Ex RP',e)).join('');
 rows+=R.other.map(e=>row(e.x?e.x.pos:'?',e.x?e.x.name:(e.pick.name||e.pick.mlbam),e.pick.mlbam,e.x?e.x.age:'','','',null,PICKTXT(e.pick))).join('');
 return `<div class="card${t===ME?' wide':''}"><h3>${t}. ${OWN(t)} <span class="sub">· ${R.picks.length} pick${R.picks.length===1?'':'s'}</span></h3><table><thead><tr><th class="l">Slot</th><th class="l">Player</th><th>Age</th><th>VORP</th><th>WAR</th><th>Rng</th>${OP?'<th class="l">Other pos (Rng)</th>':''}<th class="l">Pick</th></tr></thead><tbody>${rows}</tbody></table></div>`}
function redraw(){const H=hitters(),PI=pitchers(),X=prospects();const order=[ME].concat(Array.from({length:NT},(_, i)=>i+1).filter(t=>t!==ME));
 document.getElementById('teams').innerHTML=order.map(t=>teamCard(t,H,PI,X)).join('');}
document.getElementById('pm').value=PM;document.getElementById('pm').addEventListener('change',e=>{setPM(e.target.value);redraw()});
window.redraw=redraw;redraw();
if(window.SS_WATCH)SS_WATCH(()=>{setPicks(window.MOCK_DRAFT);redraw()});'''
ros = page('rosters.html', 'BL Mock Draft: Rosters', 'BL Mock Draft: Rosters',
           'All 24 mock-draft rosters, team 16 first, with hitters in Scoresheet lineup order (C, 1B, 2B, 3B, SS, three OF, DH) and the draft pick on the right.',
           f'<div class="controls">{PMSEL}</div><div class="grid" id="teams"></div>\n'
           '<div class="explain"><b>Slots.</b> Each team&rsquo;s hitters are placed to fill as many of C, 1B, 2B, 3B, SS, OF, OF, OF, and DH as possible, then to maximize total VORP 20, '
           'so a multi-position player starts at the position where his VORP is highest and moves when a later pick fits only that spot (a SS/2B in the 2B slot shifts to SS when the team drafts a 2B-only player). '
           'Anyone can fill DH; DH value is the player&rsquo;s OPS and stolen-base value against the 1B replacement level, as on the Hitters page. Hitters who don&rsquo;t fit a slot are listed as extras (Ex) at their best position. Pitchers fill five SP lines and one RP line in order of Avg RA9-WAR; any others are listed as extras. '
           '<b>VORP</b> and <b>Rng</b> are for the slot shown. <b>WAR</b> is Scoresheet WAR for hitters and Avg RA9-WAR for pitchers. <b>Pick</b> is round.pick (overall), snake order.</div>',
           ROSJS, 'Sources: the Hitters and Pitchers pages; picks from the BL Mock Draft.')
open(f'{OUT}/rosters.html', 'w', encoding='utf-8').write(ros)

# ------------------------------------------------------------------ live picks + schedule straight from Scoresheet
# Each page loads Scoresheet's league file (FOR_WWW1/BL_Mockdraft.js: rosters as Scoresheet player numbers, and the pick schedule),
# maps player numbers to MLBAM ids (pins.js, from Scoresheet's 2026 player list; the league uses 2026 numbers, pn_year_=2026),
# and adds those picks to MOCK_DRAFT. Pick times use Scoresheet's own formula (pick_ms1970 in sport-etc.min.js).
t26 = pd.read_csv(f'{RAW}/bl26.tsv', sep='\t').dropna(subset=['SSBB'])
PINS = {int(r.SSBB): [int(r.MLBAM) if pd.notna(r.MLBAM) else f'ss{int(r.SSBB)}', re.sub(r'\(.*?\)', '', f'{r.firstName} {r.lastName}').strip()] for r in t26.itertuples()}
open(f'{OUT}/pins.js', 'w', encoding='utf-8').write('// Scoresheet 2026 player number -> [MLBAM id, name]\nwindow.SS_PINS=' + json.dumps(PINS, ensure_ascii=False, separators=(',', ':')) + ';\n')
LIVEJS = r"""// Picks from Scoresheet's live transaction file (BL_Mockdraft-T.js): each p(team, player#) is one pick, in draft order;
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
 // reload both Scoresheet files 20 seconds after each scheduled pick; cb runs when they are in
 W.SS_WATCH=function(cb){let busy=false;
  const load=()=>{if(busy)return;busy=true;const q=Date.now(),add=(u,f)=>{const e=document.createElement('script');e.src=u+'?'+q;e.onload=f;e.onerror=()=>{busy=false};document.head.appendChild(e)};
   seq=[];add(SS+'.js',()=>add(SS+'-T.js',()=>{busy=false;const n0=(W.MOCK_DRAFT||[]).length;W.SS_APPLY();if(W.MOCK_DRAFT.length!==n0||W.SS_NOTE)cb()}))};
  setInterval(()=>{if(!W.SS_PICKTIME)return;const k=(W.SS_DONE||0)+1,t=W.SS_PICKTIME(k);if(Date.now()>t+20000&&Date.now()<t+25000)load()},5000)};
})();
"""
open(f'{OUT}/ss_live.js', 'w', encoding='utf-8').write(LIVEJS)
LIVETAGS = ('<script src="mock_draft.js"></script>'
            '<script src="pins.js"></script><script src="ss_live.js"></script><script>SS_TAGS()</script>')
for f in ('index.html', 'hitters.html', 'pitchers.html', 'rosters.html'):
    t = open(f'{OUT}/{f}', encoding='utf-8').read()
    assert t.count('<script src="mock_draft.js"></script>') == 1, f
    t = t.replace('<script src="mock_draft.js"></script>', LIVETAGS)
    open(f'{OUT}/{f}', 'w', encoding='utf-8').write(t)

# ------------------------------------------------------------------ favicon / logo (icons/ in the houserllc-site repo), on every page
ICONHEAD = ('<link rel="icon" href="/icons/h-favicon.ico" sizes="any"><link rel="icon" href="/icons/h-logo.svg" type="image/svg+xml">'
            '<link rel="apple-touch-icon" href="/icons/h-apple-touch-icon.png">'
            '<style>body:has(.cbox) .hlogo{margin-right:280px}@media(max-width:700px){body:has(.cbox) .hlogo{margin-right:0}}</style>')
for f in ('index.html', 'hitters.html', 'pitchers.html', 'rosters.html', 'depth.html', 'defense.html'):
    t = open(f'{OUT}/{f}', encoding='utf-8').read()
    if 'h-favicon.ico' not in t:
        t = re.sub(r'(<meta charset="utf-8">)', lambda m: m.group(1) + ICONHEAD, t, count=1, flags=re.I)
    assert 'h-favicon.ico' in t and 'class="hlogo"' in t, f
    open(f'{OUT}/{f}', 'w', encoding='utf-8').write(t)

# ------------------------------------------------------------------ 2026 actuals view on the Hitters page (tools/add_actuals.py; data in tools/raw)
sys.path.insert(0, '/home/claude/houserllc-site/tools')
import add_actuals
print('hitter lines with 2026 actuals, positional adj:', add_actuals.patch(f'{OUT}/hitters.html'))
