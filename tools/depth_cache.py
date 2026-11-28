"""Turn raw/depth.txt (compact RosterResource rows pulled through the browser) into minimal cached pages for tools/depth_charts.py --cache."""
import json, os, sys
TY = {'L': 'mlb-sl', 'B': 'mlb-bn', 'S': 'mlb-sp', 'R': 'mlb-bp', 'IR': 'il-rp', 'IS': 'il-sp', 'RL': 'il-rl', 'IP': 'il-pp'}
out = sys.argv[2]; teams = {}; cur = None; load = None
for line in open(sys.argv[1], encoding='utf-8').read().strip().split('\n'):
    if line.startswith('#'): load = line[1:]; continue
    if line.startswith('@'): cur = line[1:]; teams[cur] = []; continue
    f = (line.split('|') + [''] * 9)[:9]
    t, role, pos, player, h, plat, pos1, notes, inj = f
    teams[cur].append({'type': TY[t], 'role': role, 'position': pos, 'player': player, 'throws': h, 'bats': h, 'platoon': plat,
                       'position1': pos1, 'notes': notes, 'injurynotes': inj, 'loaddate': load})
for s, R in teams.items():
    d = {'props': {'pageProps': {'dehydratedState': {'queries': [{'queryKey': ['depth-charts-all'], 'state': {'data': {'dataRoster': R}}}]}}}}
    open(os.path.join(out, s + '.html'), 'w', encoding='utf-8').write('<script id="__NEXT_DATA__" type="application/json">' + json.dumps(d) + '</script>')
print(len(teams), sum(len(v) for v in teams.values()))
