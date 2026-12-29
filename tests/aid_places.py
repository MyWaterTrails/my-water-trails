"""Are the buoys and lights where NOAA lists them? Reads NOAA's copy of the Coast Guard Light List (coast.noaa.gov, Hosted/AtoNs)
for the waters of the two Coast Guard sectors whose notices the app has, and compares it with AID_AT and AID_FAR in
src/data/aidPlaces.js. Writes what NOAA has now to tests/out/arrows/, in the app's own form, so the tables can be made again from it.
Changes nothing in the app. Run it by itself on GitHub: "Current arrow and chart depth pictures", with aid_places as the check.
Usage: python3 tests/aid_places.py   (needs network)"""
import json, pathlib, re, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
API = 'https://coast.noaa.gov/arcgis/rest/services/Hosted/AtoNs/FeatureServer/0/query?'
ROOT = pathlib.Path(__file__).resolve().parent.parent; OUT = ROOT / 'tests/out/arrows'; OUT.mkdir(parents=True, exist_ok=True)
W, S, E, N = -74.52, 40.25, -71.75, 43.2  # Long Branch, NJ to Rhode Island, and the Hudson to Troy
def get(q, tries=4):
    for k in range(tries):
        try: return json.load(urllib.request.urlopen(API + urllib.parse.urlencode(q), timeout=60))
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(4)
base = {'where': '1=1', 'geometry': f'{W},{S},{E},{N}', 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'spatialRel': 'esriSpatialRelIntersects', 'f': 'json'}
total = get({**base, 'returnCountOnly': 'true'})['count']; got = []
while len(got) < total:
    page = get({**base, 'outFields': '*', 'outSR': 4326, 'orderByFields': 'lightlistnumber', 'resultOffset': len(got), 'resultRecordCount': 500})['features']
    if not page: break
    got += page
print(total, 'aids listed,', len(got), 'read; fields', sorted(got[0]['attributes']))
num = lambda v: ('%.1f' % v).rstrip('0').rstrip('.')
name = next(k for k in got[0]['attributes'] if 'name' in k.lower())
noaa, twice = {}, []
for f in got:
    a, g = f['attributes'], f.get('geometry')
    if not g or a.get('lightlistnumber') is None: continue
    n = num(a['lightlistnumber']); row = (round(g['y'], 3), round(g['x'], 3), str(a[name]))
    if n in noaa and noaa[n][:2] != row[:2]: twice.append((n, noaa[n], row))
    noaa[n] = row
json.dump(noaa, open(OUT / 'aids.json', 'w'), indent=0)
src = (ROOT / 'src/data/aidPlaces.js').read_text(encoding='utf-8'); ours = {}
for table in ('AID_AT', 'AID_FAR'):
    m = re.search(r'export const %s = \[(.*?)\]\.join' % table, src, re.S)
    for s in ''.join(re.findall(r"'([^']*)'", m[1])) and re.findall(r"'([^']*)'", m[1]) if m else []:
        for r in s.split('|'):
            n, la, lo = r.split(' '); ours[n] = (40 + int(la) / 1000, -(70 + int(lo) / 1000), table)
moved = [(n, v, noaa[n]) for n, v in ours.items() if n in noaa and max(abs(v[0] - noaa[n][0]), abs(v[1] - noaa[n][1])) > .0015]
gone = [n for n in ours if n not in noaa]
print('numbers NOAA has twice with two positions:', twice)
print('in the app:', len(ours), '| moved:', moved, '| no longer listed:', gone)
print('listed and not in the app (five-digit numbers):', sum(1 for n in noaa if len(n.split('.')[0]) == 5 and n not in ours))
print('DONE' if not moved else 'FAIL: some aids are not where NOAA has them'); sys.exit(1 if moved else 0)
