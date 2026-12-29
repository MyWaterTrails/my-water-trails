"""Every depth number (sounding) in the chart file against NOAA's own chart server, one chart at a time: the Hudson's, or with "sound" those of western Long Island Sound."""
import collections, gzip, json, os, sys, time, urllib.parse, urllib.request
from pmtiles.reader import MmapSource, all_tiles
import mapbox_vector_tile as mvt, math
ENC = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer'
def ask(path, **q):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(f"{ENC}{path}?{urllib.parse.urlencode({'f': 'json', **q})}", timeout=60))
        except Exception as e: last = e; time.sleep(2)
    return {'error': str(last)}
L = {l['name'].split('.')[-1]: l['id'] for l in ask('')['layers']}; S = L['Sounding_point']; i = ask(f'/{S}'); print('server fields', [f['name'] for f in i['fields']], 'most per reply', i.get('maxRecordCount'))
SOUND = sys.argv[-1] == 'sound'; ours = lambda b: b[0] >= -73.726 and b[2] <= -73.424 and b[1] >= 40.79 if SOUND else b[1] >= 40.949 and b[2] < -73.79
own = collections.defaultdict(set)
with open(os.environ['MWT_CHART_FILE'], 'rb') as f:
    for (z, x, y), d in all_tiles(MmapSource(f)):
        if z != 16: continue
        n = 2 ** z; top = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
        if top < (40.79 if SOUND else 40.94) or SOUND and (x + 1) / n * 360 - 180 < -73.73: continue
        t = mvt.decode(gzip.decompress(d)).get('sounding')
        for q in (t or {}).get('features', []): own[q['properties']['cell']].add((round(((x + q['geometry']['coordinates'][0] / t['extent']) / n * 360 - 180), 4), round(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - q['geometry']['coordinates'][1] / t['extent']) / n)))), 4), round(q['properties']['DEPTH'], 1)))
cells = {c['name']: c['box'] for c in json.load(open(os.environ['CHART'] + '/out/catalog.json'))}; bad = 0
for c in sorted(k for k in own if ours(cells[k])):
    w, s, e, n = cells[c]; got, off = [], 0
    while True:
        j = ask(f'/{S}/query', geometry=f'{w},{s},{e},{n}', geometryType='esriGeometryEnvelope', inSR=4326, outSR=4326, outFields='*', returnGeometry='true', returnZ='true', resultOffset=off, resultRecordCount=1000)
        if 'features' not in j: print('  no answer', c, str(j)[:200]); break
        got += j['features']; off += len(j['features'])
        if not j['features'] or not (j.get('exceededTransferLimit') or len(j['features']) == 1000): break
    if c.endswith(('HH', 'AB')) and got: print('  sample', json.dumps(got[0])[:700])
    val = lambda f: next((float(v) for k, v in f['attributes'].items() if k.upper().split('.')[-1] in ('DEPTH', 'Z_VAL', 'VALSOU', 'SOUNDG', 'Z') and v is not None), f['geometry'].get('z'))
    ref = [(f['geometry']['x'], f['geometry']['y'], val(f)) for f in got if 'x' in f['geometry']]; miss = diff = 0; mine = list(own[c]); grid = collections.defaultdict(list)
    for q in mine: grid[(round(q[0], 3), round(q[1], 3))].append(q)
    for x, y, v in ref:
        near = [q for dx in (-.001, 0, .001) for dy in (-.001, 0, .001) for q in grid[(round(round(x, 3) + dx, 3), round(round(y, 3) + dy, 3))] if abs(q[0] - x) < .00015 and abs(q[1] - y) < .00015]
        if not near: miss += 1
        elif v is not None and min(abs(q[2] - v) for q in near) > .11: diff += 1
    bad += miss + diff; print(f'{c}: file {len(mine)}, NOAA server {len(ref)}; {miss} of NOAA\'s not in the file, {diff} with another depth', flush=True)
print('TOTAL file', sum(len(v) for k, v in own.items() if ours(cells[k])), 'problems', bad)
