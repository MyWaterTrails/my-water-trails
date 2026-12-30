"""Look only: for every place, the wave height the app shows (the wave model's sea cell), NWS's own grid there, and the nearest NWS water cells. No browser."""
import json, re, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor as T
import geo_get
get = geo_get.get; now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); grids = {}
def val(layer, t):
    for v in (layer or {}).get('values') or []:
        a, d = v['validTime'].split('/'); a = dt.datetime.fromisoformat(a); m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?', d); h = int(m[1] or 0) * 24 + int(m[2] or 0)
        if a <= t < a + dt.timedelta(hours=max(1, h)): return v['value']
def cell(o, x, y):
    k = (o, x, y)
    if k not in grids:
        j = get(f'https://api.weather.gov/gridpoints/{o}/{x},{y}'); p = j.get('properties') or {}; w = (p.get('waveHeight') or {}).get('values') or []; r = ((j.get('geometry') or {}).get('coordinates') or [[]])[0][:-1]
        ends = lambda n: max([dt.datetime.fromisoformat(v['validTime'].split('/')[0]) for v in (p.get(n) or {}).get('values') or []] or [now])
        grids[k] = {'use': any(v['value'] is not None for v in w) and not (not any((v['value'] or 0) > 0 for v in w) and len(w) <= 1), 'ft': (lambda v: None if v is None else round(v * 3.281, 1))(val(p.get('waveHeight'), now)), 'max': max([v['value'] or 0 for v in w] or [0]) * 3.281, 'at': [round(sum(c[1] for c in r) / len(r), 4), round(sum(c[0] for c in r) / len(r), 4)] if r else None, 'qpf': round((ends('quantitativePrecipitation') - now).total_seconds() / 3600), 'pop': round((ends('probabilityOfPrecipitation') - now).total_seconds() / 3600), 'gust': round((ends('windGust') - now).total_seconds() / 3600), 'n': {k: len((p.get(k) or {}).get('values') or []) for k in ('windGust', 'windDirection', 'windSpeed', 'visibility', 'quantitativePrecipitation')}}
    return grids[k]
P = geo_get.places()
def one(a):
    k, n, la, lo = a; p = (get(f'https://api.weather.gov/points/{la:.4f},{lo:.4f}').get('properties') or {}); o, x, y = p.get('gridId'), p.get('gridX'), p.get('gridY')
    if not o: return k, None
    out = {'cell': [o, x, y], 'own': cell(o, x, y), 'near': []}
    for r in (1, 2):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if max(abs(dx), abs(dy)) == r:
                    c = cell(o, x + dx, y + dy)
                    if c['use'] and c['at']: out['near'].append([r, c['at'], c['ft']])
    return k, out
with T(12) as ex: R = dict(ex.map(one, P))
import base64, zlib
b = base64.b64encode(zlib.compress(json.dumps(R).encode(), 9)).decode()
for i in range(0, len(b), 4000): print('D|' + b[i:i + 4000])
for z in ('ANZ338', 'ANZ335', 'ANZ355', 'ANZ345', 'ANZ332', 'ANZ350', 'ANZ237'):
    j = get(f'https://api.weather.gov/zones/forecast/{z}/forecast'); print(z, [(q['name'], q['detailedForecast'][:200]) for q in ((j.get('properties') or {}).get('periods') or [])[:2]])
