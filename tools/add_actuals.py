"""Add a "2026 actuals" view to the BL Mock Draft Hitters page (switch with the View menu).
Same lines as the projections; 2026 MLB stats from FanGraphs (raw/actual_bat_2026.txt, raw/actual_fld_2026.txt) and
Baseball Savant xwOBA (raw/xwoba_2026.txt). Scoresheet WAR uses the projections' formula with actual OBP/SLG/SB/CS, and
fielding runs = average of DRS and Statcast fielding runs (OAA in runs; for catchers, Statcast catcher runs) at that position.
Usage: python3 -I add_actuals.py <hitters.html>   (also called at the end of build_mock_pages.py, after add_xwoba)"""
import json, os, re, sys

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raw')
LG_OBP, LG_SLG = .3184, .4005          # all 2026 MLB hitters (FanGraphs), PA-weighted OBP and AB-weighted SLG
TPG, RPW, REPL = 38.0, 9.4, 20.0       # same as the projections' WAR
XW_MIN = 50
POOL_MIN = 300                         # positional adjustment: starter pools use lines with 300+ PA
OFP = {'LF', 'CF', 'RF'}


def _rows(name):
    return [t.split(',') for t in open(os.path.join(RAW, name)).read().split('\n', 1)[1].split()]


def patch(path):
    h = open(path, encoding='utf-8').read()
    if 'const CA=' in h:
        return 0
    C = json.loads(re.search(r'const C=(\[.*?\]);', h, re.S).group(1))
    D = json.loads(re.search(r'const D=(\[.*?\]);', h, re.S).group(1))
    PIN = json.loads(re.search(r'const PIN=(\[.*?\]);', h, re.S).group(1))
    IX = {c['n']: i for i, c in enumerate(C)}
    BAT = {int(r[0]): dict(pa=int(r[1]), obp=int(r[2]) / 1000, slg=int(r[3]) / 1000, sb=int(r[4]), cs=int(r[5])) for r in _rows('actual_bat_2026.txt')}
    FLD = {}
    for i, p, inn, drs, oaa, frp in _rows('actual_fld_2026.txt'):
        k = (int(i), 'OF' if p in OFP else p); f = FLD.setdefault(k, [0, 0, None, 0.0])
        f[0] += int(inn); f[1] += int(drs or 0); f[3] += float(frp or 0)
        if oaa != '': f[2] = (f[2] or 0) + int(oaa)
    XW = {int(r[0]): int(r[2]) / 1000 for r in _rows('xwoba_2026.txt') if int(r[1]) >= XW_MIN}
    # SB adj (OPS points per 600 PA) from the page's own SB/CS -> SB adj values, so actual steals count like projected ones
    SBT = sorted({(r[IX['SB']], r[IX['CS']], r[IX['SB adj']]) for r in D if r[IX['SB']] is not None and r[IX['SB adj']] is not None})
    sba = lambda sb, cs: min(SBT, key=lambda t: abs(t[0] - sb) + 2 * abs(t[1] - cs))[2]
    K = 600 / TPG
    L = []
    for r, p in zip(D, PIN):
        b = BAT.get(p); pos = r[IX['Pos']]
        if not b or b['pa'] == 0:
            L.append(None); continue
        s6 = 600 / b['pa']
        off = K * (14.7 * (b['obp'] - LG_OBP) + 10.4 * (b['slg'] - LG_SLG)) + K * 12.55 * sba(b['sb'] * s6, b['cs'] * s6)
        f = FLD.get((p, pos)) if pos != 'DH' else None
        L.append(dict(b, ops=round(b['obp'] + b['slg'], 3), off=off, pos=pos, drs=f[1] if f else None, oaa=f[2] if f else None,
                      fr=((f[1] + f[3]) / 2 if f else 0.0)))
    # positional adjustment from 2026 offense: each position's starter pool (top 24 lines by OPS, 72 in OF, 300+ PA) vs. all starters
    pools = {}
    for q in ['C', '1B', '2B', '3B', 'SS', 'OF']:
        v = sorted((x for x in L if x and x['pos'] == q and x['pa'] >= POOL_MIN), key=lambda x: -x['ops'])[:72 if q == 'OF' else 24]
        pools[q] = [x['off'] for x in v]
    allm = sum(sum(v) for v in pools.values()) / sum(len(v) for v in pools.values())
    PADJ = {q: allm - sum(v) / len(v) for q, v in pools.items()}; PADJ['DH'] = PADJ['1B']
    col = lambda n, f, t, d='desc', g=False: {'n': n, 'f': f, 't': t, 'd': d, 'g': g}
    CA = [C[IX[n]] for n in ['Rk', 'Pos Rk', 'Player', 'Team', 'Age', 'Pos', 'Other Pos', 'Status']]
    CA = [dict(c) for c in CA]; CA[0]['t'] = 'Rank on this page by 2026 WAR'; CA[1]['t'] = 'Rank at this position by 2026 WAR'
    CA += [col('PA', 'int', '2026 MLB plate appearances', g=True), col('OBP', 'f3', '2026 OBP'), col('SLG', 'f3', '2026 SLG'), col('OPS', 'f3', '2026 OPS'),
           col('xwOBA', 'f3', f'2026 Statcast expected wOBA (Baseball Savant); blank under {XW_MIN} PA. League average is about .315', g=True),
           col('SB', 'int', '2026 stolen bases'), col('CS', 'int', '2026 caught stealing'),
           col('DRS', 'int', '2026 Defensive Runs Saved at this position (Sports Info Solutions via FanGraphs); OF = LF + CF + RF', g=True),
           col('OAA', 'int', '2026 Outs Above Average at this position (Statcast); OF = LF + CF + RF; none for catchers'),
           col('WAR', 'f1', 'Scoresheet WAR on 2026 stats: batting and stolen-base runs from Scoresheet run values, fielding runs (average of DRS and Statcast fielding runs at this position), positional adjustment, and replacement level', g=True),
           col('WAR/600', 'f1', 'Scoresheet WAR per 600 PA in 2026')]
    DA = []
    for r, x in zip(D, L):
        row = [r[IX[n]] for n in ['Rk', 'Pos Rk', 'Player', 'Team', 'Age', 'Pos', 'Other Pos', 'Status']]
        if x is None:
            row += [None] * 11
        else:
            p = PIN[len(DA)]
            war = ((x['off'] + PADJ[x['pos']] + REPL) * x['pa'] / 600 + x['fr']) / RPW
            row += [x['pa'], x['obp'], x['slg'], x['ops'], XW.get(p), x['sb'], x['cs'], x['drs'], x['oaa'], round(war, 2), round(war * 600 / x['pa'], 2)]
        DA.append(row)
    WI = len(CA) - 2
    js = ('const CA=' + json.dumps(CA, ensure_ascii=False, separators=(',', ':')) + ';\nconst DA=' + json.dumps(DA, ensure_ascii=False, separators=(',', ':')) +
          f';\nconst CAW={WI};\n')
    # --- page script: swap C/D between the projections and the actuals
    def rep(a, b):
        nonlocal h
        assert h.count(a) == 1, a[:70]; h = h.replace(a, b)
    rep('const C=[', 'let C=['); rep('\nconst D=[', '\nlet D=[')
    rep('const IX=Object.fromEntries(C.map((c,i)=>[c.n,i]));', 'const IX=Object.fromEntries(C.map((c,i)=>[c.n,i]));\n' + js + 'const CP=C,DP=D;')
    rep('const RIX=new Map(D.map((r,i)=>[r,i]));', 'const RIX=new Map(D.map((r,i)=>[r,i]));DA.forEach((r,i)=>{r[STI]=D[i][STI];RIX.set(r,i)});')
    rep("if(k===RKI||k===PRI||C[k].f==='txt')k=AI;", "if(k===RKI||k===PRI||C[k].f==='txt')k=C===CA?CAW:AI;")
    rep("(i===RI&&r[PI]==='OF'", "(C===CP&&i===RI&&r[PI]==='OF'")
    rep("function recalc(){setProj();applyW();calcWAR();render()}",
        "function recalc(){if(C!==CP){render();return}setProj();applyW();calcWAR();render()}\n"
        "function drawHead(){document.querySelector('#t thead tr').innerHTML=C.map((c,i)=>`<th data-k=\"${i}\" class=\"${c.f==='txt'?'l':''} ${c.g?'grp':''}\" title=\"${c.t}\">${c.n}</th>`).join('');\n"
        " document.querySelectorAll('#t thead th').forEach(th=>th.addEventListener('click',()=>{const k=+th.dataset.k;if(k===key)dir=-dir;else{key=k;dir=(C[k].d==='asc')?1:-1}render()}))}\n"
        "let VW='P';try{if(localStorage.getItem('mock_vw')==='A')VW='A'}catch(e){}\n"
        "function setView(v){VW=v;try{localStorage.setItem('mock_vw',v)}catch(e){}const a=v==='A';C=a?CA:CP;D=a?DA:DP;key=0;dir=1;\n"
        " const pm=document.getElementById('pm');pm.disabled=a;pm.parentElement.style.opacity=a?.45:1;\n"
        " document.querySelectorAll('.projonly').forEach(e=>e.hidden=a);document.querySelectorAll('.actonly').forEach(e=>e.hidden=!a);\n"
        " drawHead();if(a)render();else recalc()}\n"
        "document.getElementById('vw').value=VW;document.getElementById('vw').addEventListener('change',e=>setView(e.target.value));")
    rep('recalc();</script>', 'recalc();if(VW==="A")setView("A");</script>')
    rep('<label>Projections <select id="pm">', '<label>View <select id="vw"><option value="P">2027 projections</option><option value="A">2026 actuals</option></select></label><label>Projections <select id="pm">')
    ptxt = ', '.join(f"{q} {v:+.1f}".replace('-', '&minus;') for q, v in PADJ.items() if q != 'DH')
    note = ('<p class="sub actonly" hidden><b>2026 actuals:</b> real 2026 MLB stats for the same lines (FanGraphs; xwOBA from Baseball Savant, '
            f'{XW_MIN}+ PA). <b>DRS</b> and <b>OAA</b> are at the line&rsquo;s position (OF adds LF, CF, and RF). <b>WAR</b> is Scoresheet WAR on 2026 stats: '
            f'batting runs against the 2026 league (.318/.401), stolen-base runs on the same scale as the projections, fielding runs as the average of DRS and Statcast '
            f'fielding runs at that position (Statcast catcher runs for catchers), a positional adjustment from 2026 offense ({ptxt} runs per 600 PA; DH uses 1B), '
            f'and replacement level 20 runs per 600 PA below average. A player listed at several positions gets only that position&rsquo;s fielding on each line. '
            'Blank rows had no 2026 MLB plate appearances.</p>')
    m = re.search(r'</h1>\s*<p class="sub">.*?</p>\s*<p class="sub">.*?</p>', h, re.S); assert m
    h = h[:m.end()] + '\n' + note + h[m.end():]
    h = h.replace('PA are Steamer (Dec 11;', '2026 actuals: FanGraphs batting and fielding, Baseball Savant xwOBA (pulled Dec 31, 2026). PA are Steamer (Dec 11;', 1)
    open(path, 'w', encoding='utf-8').write(h)
    return sum(x is not None for x in L), PADJ


if __name__ == '__main__':
    print(patch(sys.argv[1]))
