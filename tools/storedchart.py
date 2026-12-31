"""The stored chart: is it the same file as ours, and does it hand out parts to the test page? Usage: storedchart.py our-file"""
import hashlib, sys, urllib.request
U = 'https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/'; N = sys.argv[1].split('/')[-1]; bad = 0; mine = open(sys.argv[1], 'rb').read()
get = lambda n, h={}: urllib.request.urlopen(urllib.request.Request(U + n, headers={'User-Agent': 'Mozilla/5.0', **h}), timeout=180)
d = get(N).read(); same = d == mine; print('STORED', 'PASS' if same else 'FAIL', 'same file, byte for byte:', len(d), 'of', len(mine), hashlib.sha256(d).hexdigest()); bad += not same
for a, z in ((0, 16383), (1000000, 1099999), (len(mine) - 5000, len(mine) - 1)):
    r = get(N, {'Origin': 'https://raw.githack.com', 'Range': f'bytes={a}-{z}'}); b = r.read(); ok = r.status == 206 and b == mine[a:z + 1] and r.headers.get('Access-Control-Allow-Origin') in ('*', 'https://raw.githack.com'); bad += not ok; print('STORED', 'PASS' if ok else 'FAIL', 'part', a, z, r.status, r.headers.get('Access-Control-Allow-Origin'), r.headers.get('Content-Range'))
for n in ('mwt-enc-nyc-v8.pmtiles', 'mwt-even-photo-nyc-hudson-sound-v1.pmtiles'):
    r = get(n, {'Range': 'bytes=0-99'}); print('STORED the others are still there:', n, r.status, r.headers.get('Content-Range'))
sys.exit(bool(bad))
