"""What NOAA has from the app's eastern edge to Montauk and Block Island, and how much of it answers (look only)."""
import json, math, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
MD = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type='; API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'
def get(u):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(u, timeout=60))
        except Exception as e: err = str(e); time.sleep(2)
    return {'error': err}
M = (41.0359, -71.9545)
def mi(a, b): return 3958.8 * 2 * math.asin(math.sqrt(math.sin(math.radians(b[0]-a[0])/2)**2 + math.cos(math.radians(a[0]))*math.cos(math.radians(b[0]))*math.sin(math.radians(b[1]-a[1])/2)**2))
for typ in ('currentpredictions', 'tidepredictions', 'waterlevels', 'met', 'watertemp'):
    L = [s for s in get(MD + typ).get('stations', []) if 40.3 < float(s['lat']) < 41.6 and -73.0 < float(s.get('lng', s.get('lon'))) < -71.2]
    seen = {}
    for s in L:
        k = str(s['id']); 
        if k not in seen or (s.get('depth') or 99) < (seen[k].get('depth') or 99): seen[k] = s
    def answer(s):
        q = {'station': s['id'], 'begin_date': '20270103', 'range': '48', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
        if typ == 'currentpredictions': q |= {'product': 'currents_predictions', 'interval': 'MAX_SLACK'}; q |= {'bin': s['currbin']} if s.get('currbin') is not None else {}
        elif typ == 'tidepredictions': q |= {'product': 'predictions', 'datum': 'MLLW', 'interval': 'hilo'}
        else: return ''
        r = get(API + urllib.parse.urlencode(q)); c = (r.get('current_predictions') or {}).get('cp') or r.get('predictions')
        return (len(c), max((abs(float(x.get('Velocity_Major', 0) or 0)) for x in c), default=0), c[0].get('meanFloodDir'), c[0].get('meanEbbDir')) if isinstance(c, list) and c else str(r.get('error', r))[:90]
    with ThreadPoolExecutor(4) as ex: A = dict(zip(seen, ex.map(answer, seen.values())))
    print('TYPE', typ, len(seen))
    for k, s in sorted(seen.items(), key=lambda x: mi(M, (float(x[1]['lat']), float(x[1].get('lng', x[1].get('lon')))))): p = (float(s['lat']), float(s.get('lng', s.get('lon')))); print('ST', typ, json.dumps({'id': k, 'name': s.get('name'), 'type': s.get('type'), 'lat': p[0], 'lon': p[1], 'depth': s.get('depth'), 'bin': s.get('currbin'), 'mi': round(mi(M, p), 1), 'a': A[k]}), flush=True)
