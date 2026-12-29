"""For a look: what NOAA has up the Hudson, and how big the chart file would get. Not a check."""
import json, os, re, sys, urllib.request as u, xml.etree.ElementTree as X
from concurrent.futures import ThreadPoolExecutor as P
def get(url, head=False):
    r = u.Request(url, method='HEAD' if head else 'GET', headers={'User-Agent': 'Mozilla/5.0'})
    with u.urlopen(r, timeout=90) as f: return int(f.headers.get('Content-Length') or 0) if head else f.read()
M = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type='
def hud(s): la, lo = float(s['lat']), float(s['lng']); return 40.84 < la < 42.8 and (-74.06 < lo < -73.85 if la < 41.3 else -74.1 < lo < -73.6)
for t in ('currentpredictions', 'tidepredictions'):
    seen = {}
    for s in json.loads(get(M + t))['stations']:
        if hud(s): seen.setdefault(s['id'], s)
    for s in sorted(seen.values(), key=lambda s: float(s['lat'])): print('ST', t[:4], s['id'], s['name'], s['lat'], s['lng'], s.get('type'), 'depth', s.get('depth'), s.get('depthType'), 'bin', s.get('currbin'))
for i in ('ACT3671', 'ACT3676', 'HUR0611'):
    try: print('ONE', i, get(M.replace('stations.json?type=', f'stations/{i}.json?type=currentpredictions&expand=currentpredictionoffsets')).decode()[:1500])
    except Exception as e: print('ONE', i, e)
f = os.environ.get('MWT_CHART_FILE'); print('CHART bytes', f and os.path.getsize(f))
if f:
    b = open(f, 'rb').read(); q = lambda o: int.from_bytes(b[o:o + 8], 'little'); s = lambda o: int.from_bytes(b[o:o + 4], 'little', signed=True) / 1e7
    print('CHART header', dict(root=q(16), meta=q(32), leaf=q(48), data=q(64), addressed=q(72), entries=q(80), contents=q(88), z=(b[100], b[101]), box=[s(102), s(106), s(110), s(114)]))
try:
    raw = get('https://www.charts.noaa.gov/ENCs/ENCProdCat.xml'); print('CAT', len(raw)); r = X.fromstring(raw); cells = []
    for c in r.iter():
        if c.tag.split('}')[-1] != 'cell': continue
        d = {k.tag.split('}')[-1]: (k.text or '').strip() for k in c}; pts = [(float(v.find('{*}lat').text), float(v.find('{*}long').text)) for v in c.iter() if v.tag.split('}')[-1] == 'vertex']
        if not pts: continue
        la = [p[0] for p in pts]; lo = [p[1] for p in pts]; cells.append((d.get('name'), d.get('lname'), d.get('cscale'), min(lo), min(la), max(lo), max(la)))
    print('CELLS', len(cells), cells[:1])
    want = [c for c in cells if c[0][2] in '3456' and c[5] > -74.35 and c[3] < -73.55 and c[6] > 40.42 and c[4] < 42.85]
    def size(c):
        try: return get(f'https://www.charts.noaa.gov/ENCs/{c[0]}.zip', True)
        except Exception as e: return -1
    with P(8) as p: z = list(p.map(size, want))
    for c, n in sorted(zip(want, z), key=lambda x: x[0][4]): print('CELL', *c, n)
except Exception as e: print('CAT failed', repr(e))
