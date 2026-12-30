"""Look only: how close the app's own reckoning of a neighboring NWS cell's middle is to the middle NWS gives. Usage: python tests/ace_cells.py"""
import json, subprocess, urllib.request
def get(u):
    for _ in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'My Water Trails test', 'Accept': 'application/geo+json'}), timeout=30))
        except Exception as e: err = e
    raise err
mid = lambda j: [sum(c[i] for c in j['geometry']['coordinates'][0][:-1]) / (len(j['geometry']['coordinates'][0]) - 1) for i in (1, 0)]
for name, lat, lon in (('Pier 4', 40.6967, -73.9991), ('Bronx River', 40.804, -73.864), ('Yonkers', 40.94, -73.90), ('Montauk', 41.05, -71.96)):
    p = get(f'https://api.weather.gov/points/{lat},{lon}')['properties']; x, y, o = p['gridX'], p['gridY'], p['gridId']; c = mid(get(p['forecastGridData'])); worst = 0
    for dx, dy in ((2, 0), (0, 2), (-2, -2), (2, -1), (1, 1)):
        r = mid(get(f'https://api.weather.gov/gridpoints/{o}/{x+dx},{y+dy}')); e = json.loads(subprocess.run(['node', '--input-type=module', '-e', f"import {{cellNear}} from './src/water.js';console.log(JSON.stringify(cellNear({{lat:{c[0]},lon:{c[1]}}},{dx},{dy})))"], capture_output=True, text=True).stdout)
        off = ((e['lat'] - r[0]) ** 2 + ((e['lon'] - r[1]) * .757) ** 2) ** .5 * 60; worst = max(worst, off); print(name, (dx, dy), [round(v, 4) for v in r], [round(e['lat'], 4), round(e['lon'], 4)], f'{off:.3f} nmi off')
    print(name, 'worst', round(worst, 3), 'nmi')
