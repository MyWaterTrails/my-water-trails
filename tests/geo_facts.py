"""Look only: NOAA's station lists, the sea cell the wave model answers for, and the NWS marine zone around each place. No browser."""
import json, math, urllib.request, urllib.parse, time, base64, zlib
from concurrent.futures import ThreadPoolExecutor as T
H = {'User-Agent': 'MyWaterTrails tests', 'Accept': 'application/geo+json, application/json'}
def get(u, n=4):
    for i in range(n):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40))
        except Exception as e:
            err = str(e); time.sleep(2 + 3 * i)
    return {'err': err}
M = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type='
out = {}
box = lambda x: 40.2 < x[2] < 41.6 and -74.6 < x[3] < -71.4
for t in ['currentpredictions', 'tidepredictions', 'met', 'watertemp', 'wind', 'physocean']:
    j = get(M + t); out[t] = [r for r in ([str(x['id']), x['name'], float(x['lat']), float(x.get('lng') or x.get('lon') or 0), x.get('type'), x.get('currbin'), x.get('depth')] for x in j.get('stations') or []) if box(r)]
    print(t, len(out[t]), j.get('err'), flush=True)
P = [(p['id'], p['name'], p['lat'], p['lon']) for p in json.load(open('src/data/places.json'))]
X = [('Fort Pond Bay', 41.0505, -71.962), ('Off Gin Beach (north shore)', 41.085, -71.905), ('Lake Montauk', 41.066, -71.920), ('Lake Montauk south', 41.055, -71.915), ('Napeague Bay', 41.030, -72.040), ('Off Montauk Point', 41.075, -71.850), ('Ditch Plains (ocean)', 41.035, -71.917), ('Off Montauk village (ocean)', 41.020, -71.950), ('Napeague (ocean)', 40.985, -72.060), ('Block Island Sound', 41.140, -71.800),
     ('Three Mile Harbor', 41.020, -72.185), ('Shinnecock (ocean)', 40.82, -72.48), ('Great South Bay', 40.665, -73.25), ('Fire Island Inlet', 40.628, -73.30), ('Jones Inlet', 40.59, -73.575), ('Off Long Beach (ocean)', 40.565, -73.65), ('Off Rockaway Beach (ocean)', 40.57, -73.82), ('Jamaica Bay middle', 40.615, -73.84), ('Port Washington', 40.835, -73.71), ('Oyster Bay', 40.89, -73.52), ('Stamford', 41.02, -73.54), ('Hempstead Bay', 40.61, -73.58), ('Sandy Hook Bay', 40.44, -74.05)]
P += [('x' + str(i), *x) for i, x in enumerate(X)]
def om(a):
    k, n, la, lo = a
    j = get(f'https://marine-api.open-meteo.com/v1/marine?latitude={la:.4f}&longitude={lo:.4f}&hourly=wave_height,swell_wave_height,wave_period&timeformat=unixtime&timezone=GMT&forecast_days=1&cell_selection=sea')
    h = (j.get('hourly') or {}).get('wave_height') or []
    return k, [j.get('latitude'), j.get('longitude'), h[12] if len(h) > 12 else None, j.get('err')]
def zone(la, lo):
    j = get(f'https://api.weather.gov/zones?type=coastal&point={la:.4f},{lo:.4f}'); f = j.get('features') or []
    return f[0]['properties']['id'] if f else (None if 'err' not in j else 'ERR')
def zones(a):
    k, n, la, lo = a; o = [zone(la, lo)]
    if not o[0]:
        for r in (.25, .5):
            o.append([zone(la + r / 60 * math.cos(math.radians(d)), lo + r / 60 / math.cos(math.radians(la)) * math.sin(math.radians(d))) for d in range(0, 360, 45)])
            if any(o[-1]): break
    return k, o
with T(6) as ex: out['om'] = dict(ex.map(om, P)); print('om', flush=True)
with T(12) as ex: out['zones'] = dict(ex.map(zones, P)); print('zones', flush=True)
out['P'] = P
b = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
for i in range(0, len(b), 4000): print('D|' + b[i:i + 4000])
