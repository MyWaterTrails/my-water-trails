"""Dredged channels: the depth in the new file and in today's (v8), beside NOAA's chart server, at points inside each channel area NOAA has in the harbor charts."""
import collections, gzip, json, math, os, random, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pmtiles.reader import MmapSource, Reader
import mapbox_vector_tile as mvt
B = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer'
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90))
        except Exception as e: last = e
    return {'error': str(last)}
open('v8.pmtiles', 'wb').write(urllib.request.urlopen(urllib.request.Request('https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-enc-nyc-v8.pmtiles', headers={'User-Agent': 'Mozilla/5.0'}), timeout=180).read())
I = next(l['id'] for l in get(B + '?f=json')['layers'] if 'Dredged' in l['name'] and l.get('geometryType', '').endswith('Polygon'))
inside = lambda x, y, R: sum((a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for r in R for a, b in zip(r, r[1:])) % 2 == 1
F, off = [], 0
while True:
    j = get(f'{B}/{I}/query?' + urllib.parse.urlencode({'f': 'json', 'where': '1=1', 'geometry': '-74.32,40.43,-73.43,41.54', 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326, 'outFields': '*', 'resultOffset': off, 'resultRecordCount': 500})); f = j.get('features', []); F += f; off += len(f)
    if len(f) < 500 and not j.get('exceededTransferLimit'): break
def at(R, lon, lat, c):
    n = 2 ** 15; X = (lon + 180) / 360 * n; Y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n; k = (int(X), int(Y))
    if k not in c: d = R.get(15, *k); c[k] = mvt.decode(gzip.decompress(d)) if d else {}
    L = c[k].get('dredged'); return sorted({f['properties'].get('DRVAL1') for f in (L or {}).get('features', []) for g in [f['geometry']] for P in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']) if inside((X % 1) * L['extent'], (1 - Y % 1) * L['extent'], P)}, key=str)
new, old = Reader(MmapSource(open(os.environ['MWT_CHART_FILE'], 'rb'))), Reader(MmapSource(open('v8.pmtiles', 'rb'))); cn, co = {}, {}; random.seed(5); N = collections.Counter(); bad = []; where = collections.Counter()
for f in F:
    R = f['geometry'].get('rings') or []; a = f['attributes']; v = a.get('DRVAL1'); xs = [p[0] for r in R for p in r]; ys = [p[1] for r in R for p in r]; q = None
    for _ in range(300):
        p = random.uniform(min(xs), max(xs)), random.uniform(min(ys), max(ys))
        if inside(*p, R) and all(math.hypot((p[0] - s[0]) * .757, p[1] - s[1]) > 3e-5 for r in R for s in r): q = p; break
    if not q or v is None: N['no point'] += 1; continue
    x, y = at(new, *q, cn), at(old, *q, co); ok = any(z is not None and abs(z - v) < .06 for z in x); N['new right' if ok else 'new differs'] += 1
    if y and not any(z is not None and abs(z - v) < .06 for z in y): N['today differs'] += 1; where[a.get('DSNM')] += 1; min(z for z in y if z is not None) > v and N.update(['today too deep'])
    if not ok: bad.append((a.get('DSNM'), a.get('OBJNAM'), [round(c, 4) for c in q], 'NOAA', v, 'new', x, 'today', y))
print('DREDGED', len(F), 'channel areas', dict(N)); print('DREDGED today differs in', where.most_common(30)); [print('DREDGED BAD', b) for b in bad[:40]]
