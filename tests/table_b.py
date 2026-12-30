"""Look only: which of the app's stations NOAA refers to Hell Gate (NOAA's Table 3 has its own factors for those, Table B), and whether the plain sine or Table B is
closer to NOAA's own six-minute speeds at the main stations there. Usage: table_b.py"""
import json, math, re, subprocess, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
def get(u):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'My Water Trails test'}), timeout=40))
        except Exception as e: err = e; time.sleep(1.5 * (k + 1))
    return {'error': str(err)[:90]}
M = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations'
L = [s for s in get(M + '.json?type=currentpredictions&units=english')['stations'] if (40.45 < s['lat'] < 41.05 and -74.3 < s['lng'] < -72.9) or (40.88 < s['lat'] < 41.2 and -72.16 < s['lng'] < -71.75)]
seen = {}; [seen.setdefault(s['id'], s) for s in L]; S = [s for s in seen.values() if s['type'] == 'S']; H = [s for s in seen.values() if s['type'] == 'H']; print(len(S), 'secondary,', len(H), 'main')
with ThreadPoolExecutor(6) as ex: off = dict(zip([s['id'] for s in S], ex.map(lambda s: get(f"{M}/{s['id']}/currentpredictionoffsets.json?units=english"), S)))
print('ONE|' + json.dumps(off[S[0]['id']])[:900])
name = {s['id']: s['name'] for s in seen.values()}; by = {}
for i, o in off.items(): by.setdefault(str(o.get('refStationId') or o.get('refStation') or o.get('error')), []).append(i)
for r, l in sorted(by.items(), key=lambda q: -len(q[1])): print('REF|' + json.dumps([r, name.get(r), [[i, name[i], off[i].get('mfcAmpAdj'), off[i].get('mecAmpAdj')] for i in l]]))
U = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=currents_predictions&units=english&time_zone=gmt&format=json&application=MyWaterTrails&begin_date=20261230&range=192&'
from datetime import datetime
T = lambda x: datetime.strptime(x, '%Y-%m-%d %H:%M').timestamp()
def fit(s):
    q = f"station={s['id']}&bin={s.get('currbin') or 1}&"; ev = get(U + q + 'interval=MAX_SLACK').get('current_predictions', {}).get('cp', []); six = get(U + q + 'interval=6').get('current_predictions', {}).get('cp', [])
    ev = [(T(e['Time']), e['Type'], float(e['Velocity_Major'])) for e in ev]; out = {'A': [], 'B': []}
    for r in six:
        t, v = T(r['Time']), float(r['Velocity_Major']); k = next((n for n, e in enumerate(ev) if e[0] > t), 0)
        if not k: continue
        a, b = ev[k - 1], ev[k]
        if (a[1] == 'slack') == (b[1] == 'slack'): continue
        m, f = (b[2], (t - a[0]) / (b[0] - a[0])) if a[1] == 'slack' else (a[2], (b[0] - t) / (b[0] - a[0])); x = math.sin(math.pi / 2 * f)
        out['A'].append(m * x - v); out['B'].append(m * x ** .72 - v)
    sm = lambda d: [len(d), round(sum(map(abs, d)) / len(d), 3), round(sorted(map(abs, d))[int(.95 * len(d))], 3), round(max(map(abs, d)), 2)] if d else None
    return [s['id'], s['name'], round(max([abs(e[2]) for e in ev] or [0]), 1), sm(out['A']), sm(out['B'])]
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(fit, H): print('FIT|' + json.dumps(r))
