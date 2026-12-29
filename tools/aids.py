"""The Coast Guard's Hudson buoys and lights with their Light List numbers, from NOAA's copy of the Light List; and which edition of two
charts NOAA's chart server holds."""
import collections, json, pathlib, time, urllib.parse, urllib.request
def get(u, **q):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u + '?' + urllib.parse.urlencode({'f': 'json', **q}), headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))
        except Exception as e: last = e; time.sleep(2)
    return {'error': str(last)}
B = 'https://coast.noaa.gov/arcgis/rest/services/Hosted/AtoNs/FeatureServer'
r = get(B); print(json.dumps(r)[:600]); L = (r.get('layers') or [{'id': 0}])[0]['id']; m = get(f'{B}/{L}'); print([f['name'] for f in m.get('fields', [])], m.get('maxRecordCount'), m.get('editingInfo'))
out, off = [], 0
while True:
    j = get(f'{B}/{L}/query', where='1=1', geometry='-74.1,40.9,-73.75,41.65', geometryType='esriGeometryEnvelope', inSR=4326, outSR=4326, outFields='*', returnGeometry='true', resultOffset=off, resultRecordCount=1000)
    if 'features' not in j: print(str(j)[:300]); break
    out += j['features']; off += len(j['features'])
    if len(j['features']) < 1000 and not j.get('exceededTransferLimit'): break
pathlib.Path('tests/out/keep').mkdir(parents=True, exist_ok=True); json.dump(out, open('tests/out/keep/aids.json', 'w')); print(len(out), out[:1])
E = 'https://encdirect.noaa.gov/arcgis/rest/services/encdirect/'
for l in get(E + 'enc_coverage/MapServer').get('layers', []):
    q = get(f"{E}enc_coverage/MapServer/{l['id']}/query", geometry='-73.9,41.06', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='*', returnGeometry='false'); print(l['name'], [f['attributes'] for f in q.get('features', [])][:4])
i = next(l['id'] for l in get(E + 'enc_harbour/MapServer')['layers'] if l['name'].endswith('Sounding_point'))
for c in ('US5NYCIH', 'US5NYCII', 'US5NYCJH'):
    j = get(f'{E}enc_harbour/MapServer/{i}/query', where=f"DSNM='{c}.000'", outFields='SORDAT', returnGeometry='false'); print(c, sorted(collections.Counter(str(f['attributes']['SORDAT'])[:8] for f in j.get('features', [])).items()))
