"""The depth area at 300 points on the Hudson, or with "sound" at 450 in western Long Island Sound, from the chart file itself (its closest zoom), against NOAA's own chart server."""
import asyncio, gzip, json, math, os, random, sys
from concurrent.futures import ThreadPoolExecutor
from pmtiles.reader import MmapSource, Reader
import mapbox_vector_tile as mvt
sys.path.insert(0, 'tests')
SOUND = sys.argv[-1] == 'sound'
from hudson import NORTH, SOUTH, ask, middle
layers = {l['name'].split('.')[-1]: l['id'] for l in ask('')['layers']}; ids = {k: v for k, v in layers.items() if k.startswith(('Depth_Area', 'Dredged')) and not k.endswith('_line')}; print('NOAA layers', ids)
R = Reader(MmapSource(open(os.environ['MWT_CHART_FILE'], 'rb')))
def inside(px, py, rings):
    hit = False
    for r in rings:
        for (x0, y0), (x1, y1) in zip(r, r[1:]):
            if (y0 > py) != (y1 > py) and px < (x1 - x0) * (py - y0) / (y1 - y0) + x0: hit = not hit
    return hit
def own(lon, lat):
    n = 2 ** 16; X = (lon + 180) / 360 * n; Y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n; d = R.get(16, int(X), int(Y))
    if not d: return []
    t = mvt.decode(gzip.decompress(d)); out = []
    for l in ('depth_area', 'dredged'):
        L = t.get(l)
        for f in (L or {}).get('features', []):
            g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates'] if g['type'] == 'MultiPolygon' else []
            if any(inside((X % 1) * L['extent'], (1 - Y % 1) * L['extent'], p) for p in P): out.append(f['properties'].get('DRVAL1'))
    return out
def noaa(q):
    out = []
    for k, i in ids.items():
        j = ask(f'/{i}/query', geometry=f'{q[0]},{q[1]}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='*', returnGeometry='false')
        if 'features' not in j: return None
        out += [(next((v for a, v in f['attributes'].items() if a.upper().endswith('DRVAL1')), None), f['attributes'].get('DSNM')) for f in j['features']]
    return out
random.seed(7); pts = []
for i in range(300): lat = SOUTH + .002 + (NORTH - SOUTH - .004) * i / 299; c, w = middle(lat); pts.append((round(c + random.uniform(-1.02, 1.02) * w, 6), round(lat, 6)))
if SOUND: pts = [(round(random.uniform(-73.724, -73.426), 6), round(random.uniform(40.802, 41.098), 6)) for _ in range(450)]
with ThreadPoolExecutor(8) as x: T = list(x.map(noaa, pts))
same = dry = 0; bad = []
for q, t in zip(pts, T):
    o = own(*q)
    if t is None: bad.append((q, 'NOAA did not answer')); continue
    ref = [v for v, _ in t]
    if not o and not ref: dry += 1
    elif sorted({round(float(v), 1) for v in o if v is not None}) == sorted({round(float(v), 1) for v in ref if v is not None}): same += 1
    else: bad.append((q, 'file', o, 'NOAA', t))
print(f'{len(pts)} points: {same} the same depth area, {dry} land in both, {len(bad)} differ'); [print('  DIFFERS', b) for b in bad]
