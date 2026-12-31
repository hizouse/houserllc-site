"""Add a 2026 xwOBA column (Baseball Savant expected stats) to the BL Mock Draft Hitters page.
Usage: python3 -I add_xwoba.py <hitters.html> [<xwoba file>]   (also called at the end of build_mock_pages.py)"""
import json, os, re, sys

MIN_PA = 50   # smaller 2026 samples are left blank


def patch(path, src=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raw', 'xwoba_2026.txt')):
    XW = {}
    for t in open(src).read().split('\n', 1)[1].split():
        i, pa, xw, _ = t.split(',')
        if int(pa) >= MIN_PA:
            XW[int(i)] = (int(xw) / 1000, int(pa))
    h = open(path, encoding='utf-8').read()
    mc = re.search(r'const C=(\[.*?\]);', h, re.S); C = json.loads(mc.group(1))
    if any(c['n'] == 'xwOBA 26' for c in C):
        return 0
    md = re.search(r'const D=(\[.*?\]);', h, re.S); D = json.loads(md.group(1))
    PIN = json.loads(re.search(r'const PIN=(\[.*?\]);', h, re.S).group(1))
    k = [c['n'] for c in C].index('OPS') + 1
    C.insert(k, {'n': 'xwOBA 26', 'f': 'f3', 'd': 'desc',
                 't': f'2026 MLB expected wOBA (Statcast, Baseball Savant); blank under {MIN_PA} PA. League average is about .315'})
    n = 0
    for r, p in zip(D, PIN):
        v = XW.get(p); r.insert(k, v[0] if v else None); n += v is not None
    # D first (it comes after C in the page), then C, so the earlier match positions stay valid
    h = h[:md.start(1)] + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + h[md.end(1):]
    h = h[:mc.start(1)] + json.dumps(C, ensure_ascii=False, separators=(',', ':')) + h[mc.end(1):]
    h = h.replace('PA are Steamer (Dec 11;', f'xwOBA 26 is 2026 Statcast expected wOBA (Baseball Savant, Dec 31; {MIN_PA}+ PA). PA are Steamer (Dec 11;', 1)
    open(path, 'w', encoding='utf-8').write(h)
    return n


if __name__ == '__main__':
    print('lines with xwOBA:', patch(*sys.argv[1:]))
