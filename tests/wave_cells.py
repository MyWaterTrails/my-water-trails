"""Look only: for every launch, Shore Stop and Montauk water, what NWS and the wave model hold around it: its own forecast cell and the 24 around it
(middle, and whether there is a wave forecast, one flat 0, or nothing), the wave model's cell, and the marine zone. Usage: wave_cells.py"""
import json, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
SPOTS = {'x0': (41.0505, -71.962), 'x1': (41.085, -71.905), 'x2': (41.066, -71.92), 'x3': (41.055, -71.915), 'x4': (41.03, -72.04), 'x5': (41.075, -71.85), 'x6': (41.035, -71.917), 'x7': (41.02, -71.95), 'x8': (40.985, -72.06), 'x9': (41.14, -71.8), 'x10': (41.02, -72.185), 'x11': (40.82, -72.48), 'x12': (40.665, -73.25), 'x13': (40.628, -73.3), 'x14': (40.59, -73.575), 'x15': (40.565, -73.65), 'x16': (40.57, -73.82), 'x17': (40.615, -73.84), 'x18': (40.835, -73.71), 'x19': (40.89, -73.52), 'x20': (41.02, -73.54), 'x21': (40.61, -73.58), 'x22': (40.44, -74.05),
  'inland-prospect-park': (40.66, -73.97), 'inland-forest-park': (40.70, -73.85), 'inland-jamaica': (40.705, -73.79), 'inland-central-park': (40.782, -73.965)}
for p in json.load(open('src/data/places.json')): SPOTS[p['id']] = (p['lat'], p['lon'])
def get(u):
    err = None
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'My Water Trails test', 'Accept': 'application/geo+json'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 404: return {'gone': 404}
            err = e
        except Exception as e: err = e
        time.sleep(1.5 * (k + 1))
    return {'error': str(err)[:80]}
def cell(k):
    j = get(f'https://api.weather.gov/gridpoints/{k}')
    if 'properties' not in j: return [None, None, 'error' if 'error' in j else 'gone', None]
    c = j['geometry']['coordinates'][0][:-1]; v = [x['value'] for x in j['properties'].get('waveHeight', {}).get('values', [])]; w = [x for x in v if x is not None]
    # the app's own reading (src/data/nws.js): one flat 0 for the whole week is a shoreline or land cell
    kind = 'none' if not w else 'flat' if len(set(w)) == 1 and w[0] == 0 else 'waves'
    return [round(sum(p[1] for p in c) / len(c), 4), round(sum(p[0] for p in c) / len(c), 4), kind, round(max(w) * 3.28084, 1) if w else None]
with ThreadPoolExecutor(6) as ex:
    pts = dict(zip(SPOTS, ex.map(lambda q: get(f'https://api.weather.gov/points/{q[0]:.4f},{q[1]:.4f}'), SPOTS.values())))
    own = {i: (p['properties']['gridId'], p['properties']['gridX'], p['properties']['gridY']) for i, p in pts.items() if 'properties' in p}
    keys = sorted({f'{o}/{x+dx},{y+dy}' for o, x, y in own.values() for dx in range(-2, 3) for dy in range(-2, 3)}); print(len(own), 'places,', len(keys), 'cells', flush=True)
    cells = dict(zip(keys, ex.map(cell, keys)))
    om = dict(zip(SPOTS, ex.map(lambda q: get(f'https://marine-api.open-meteo.com/v1/marine?latitude={q[0]:.4f}&longitude={q[1]:.4f}&hourly=wave_height&forecast_days=2&cell_selection=sea'), SPOTS.values())))
    zone = dict(zip(SPOTS, ex.map(lambda q: get(f'https://api.weather.gov/zones?type=marine&point={q[0]:.4f},{q[1]:.4f}'), SPOTS.values())))
for k, v in cells.items(): print('CELL|' + json.dumps([k, *v]))
for i, q in SPOTS.items():
    o = om[i]; h = [x for x in o.get('hourly', {}).get('wave_height', []) if x is not None]; z = zone[i].get('features')
    print('PLACE|' + json.dumps([i, *q, '%s/%d,%d' % own[i] if i in own else None, [o.get('latitude'), o.get('longitude'), len(h), max(h) if h else None, o.get('reason') or o.get('error')], [[f['properties']['id'], f['properties']['name']] for f in z] if z is not None else zone[i]]))
