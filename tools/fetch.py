"""NOAA's zipped charts for the names given, and the Coast Guard's buoys and lights in a box, kept for the next build."""
import gzip, json, pathlib, sys, time, urllib.parse, urllib.request
K = pathlib.Path('tests/out/keep/zips'); K.mkdir(parents=True, exist_ok=True)
def get(u):
    for k in range(4):
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read(); return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
        except Exception as e: last = e; time.sleep(3)
    print('FAILED', u, last)
for c in sys.argv[2:]:
    b = get(f'https://www.charts.noaa.gov/ENCs/{c}.zip'); print(c, b and len(b)); b and (K / f'{c}.zip').write_bytes(b)
B = 'https://coast.noaa.gov/arcgis/rest/services/Hosted/AtoNs/FeatureServer'; L = json.loads(get(B + '?f=json'))['layers'][0]['id']; out = []
while True:
    j = json.loads(get(f'{B}/{L}/query?' + urllib.parse.urlencode({'f': 'json', 'where': '1=1', 'geometry': sys.argv[1], 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326, 'outFields': '*', 'returnGeometry': 'true', 'resultOffset': len(out), 'resultRecordCount': 1000})))
    out += j.get('features', [])
    if len(j.get('features', [])) < 1000: break
json.dump(out, open('tests/out/keep/aids-sound.json', 'w')); print(len(out), 'aids', out[:1])
