"""For every current station in the waters the app covers: whether NOAA gives a Flood and an Ebb direction with its predictions, and where it gives
both, how far the reverse of its Flood is from its Ebb. Same request as the app's."""
import json, math, urllib.parse, urllib.request, time, pathlib
from concurrent.futures import ThreadPoolExecutor
G = 'https://api.tidesandcurrents.noaa.gov/'
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(u, timeout=40))
        except Exception as e: last = e; time.sleep(2 + 3 * k)
    return {'error': str(last)}
def nm(a, o, b, p): return math.hypot(a - b, (o - p) * math.cos(math.radians(a))) * 60
IN = lambda a, o: (40.45 < a < 41.05 and -74.3 < o < -72.9) or (41 < a < 41.1 and -73.65 < o < -73.425) or (41 < a < 41.55 and -74.05 < o < -73.8) or nm(a, o, 41.0359, -71.9545) * 1.15078 <= 10.5
S = {}
for s in get(G + 'mdapi/prod/webapi/stations.json?type=currentpredictions')['stations']:
    if IN(s['lat'], s['lng']) and (s['id'] not in S or (s.get('depth') or 0) < (S[s['id']].get('depth') or 0)): S[s['id']] = s
day = time.strftime('%Y%m%d')
def one(s):
    q = dict(product='currents_predictions', station=s['id'], interval='MAX_SLACK', begin_date=day, range=72, units='english', time_zone='gmt', format='json', application='MyWaterTrails')
    if s.get('currbin'): q['bin'] = s['currbin']
    j = get(G + 'api/prod/datagetter?' + urllib.parse.urlencode(q)); c = (j.get('current_predictions') or {}).get('cp') or []
    r = next((x for x in c if 'meanFloodDir' in x), {}); return {'id': s['id'], 'name': s['name'], 'type': s['type'], 'lat': s['lat'], 'lon': s['lng'], 'n': len(c), 'fd': r.get('meanFloodDir'), 'ed': r.get('meanEbbDir'), 'err': (j.get('error') or {}) if not c else None, 'maxebb': min([float(x['Velocity_Major']) for x in c] or [0])}
with ThreadPoolExecutor(6) as x: R = list(x.map(one, S.values()))
K = pathlib.Path('tests/out/keep'); K.mkdir(parents=True, exist_ok=True); (K / 'directions.json').write_text(json.dumps(R))
ok = lambda v: isinstance(v, (int, float)) and 0 <= v <= 360
both = [(abs((r['fd'] + 180 - r['ed'] + 180) % 360 - 180), r) for r in R if ok(r['fd']) and ok(r['ed'])]
print(len(R), 'stations,', sum(r['n'] > 0 for r in R), 'with predictions,', len(both), 'with both directions; off by:', {k: sum(d <= k for d, _ in both) for k in (5, 10, 15, 20, 25, 30, 45, 60, 180)})
for d, r in sorted(both, key=lambda x: -x[0]): d > 20 and print('  OFF', round(d), r['id'], r['name'], round(r['lat'], 3), round(r['lon'], 3), r['type'], 'flood', r['fd'], 'ebb', r['ed'], 'max ebb', r['maxebb'])
for r in R: r['n'] and not (ok(r['fd']) and ok(r['ed'])) and print('  LACKS', r['id'], r['name'], round(r['lat'], 3), round(r['lon'], 3), r['type'], 'flood', r['fd'], 'ebb', r['ed'], 'max ebb', r['maxebb'])
