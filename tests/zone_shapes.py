"""Look only: the outlines and names of the NWS marine zones around New York, their forecasts now, and what NWS answers for the rivers."""
import base64, gzip, json, sys
from geo_get import get, places
ids = sorted({z['properties']['id'] for a in ('AN',) for z in (get(f'https://api.weather.gov/zones?type=coastal&area={a}').get('features') or []) if z['properties']['id'][:4] in ('ANZ2', 'ANZ3', 'ANZ4')}); out = {}
print('zones', len(ids), ids)
def ring(r): return [[round(a, 4), round(b, 4)] for a, b in r]
for z in ids:
    if z[3] not in '34' and z not in ('ANZ237', 'ANZ256'): continue
    j = get('https://api.weather.gov/zones/forecast/' + z); g = j.get('geometry') or {}; f = get(f'https://api.weather.gov/zones/forecast/{z}/forecast').get('properties') or {}
    P = g.get('coordinates') or []; P = [P] if g.get('type') == 'Polygon' else P
    if not P and g.get('geometries'): P = [q for x in g['geometries'] for q in ([x['coordinates']] if x['type'] == 'Polygon' else x['coordinates'])]
    out[z] = {'name': (j.get('properties') or {}).get('name'), 'at': f.get('updated'), 'rings': [ring(r[0]) for r in P], 'fc': [(x['name'], x['detailedForecast']) for x in (f.get('periods') or [])[:3]], 'type': g.get('type')}
    print(z, out[z]['name'], g.get('type'), sum(len(r) for r in out[z]['rings']), out[z]['at'], flush=True)
b = base64.b64encode(gzip.compress(json.dumps(out).encode())).decode(); print('BYTES', len(b))
for i in range(0, len(b), 3000): print('Z|' + b[i:i + 3000])
