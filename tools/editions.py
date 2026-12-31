"""NOAA's chart list today against the list our chart file was made from (out/catalog.json, Dec 28): a newer edition or update of any of the
75 charts. Keeps today's list and, for charts that changed, the new files."""
import json, pathlib, subprocess, sys, urllib.request
H = pathlib.Path(__file__).parent; K = pathlib.Path('tests/out/keep'); K.mkdir(parents=True, exist_ok=True)
b = urllib.request.urlopen(urllib.request.Request('https://www.charts.noaa.gov/ENCs/ENCProdCat.xml', headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read()
pathlib.Path('cat.xml').write_bytes(b); subprocess.run([sys.executable, str(H / 'catalog.py'), 'cat.xml', str(K / 'catalog-new.json')], check=True, stdout=subprocess.DEVNULL)
now = {c['name']: c for c in json.loads((K / 'catalog-new.json').read_text())}; was = {c['name']: c for c in json.load(open(H.parent / 'out/catalog.json'))}
names = subprocess.run([sys.executable, str(H / 'cells.py'), '41.55', '-q'], capture_output=True, text=True).stdout.split(); key = lambda c: {k: c.get(k) for k in ('edtn', 'updn', 'uadt', 'isdt', 'status')} if c else None
new = [n for n in names if key(now.get(n)) != key(was.get(n))]; print(len(names), 'charts,', len(new), 'newer'); [print('NEWER', n, key(was.get(n)), '->', key(now.get(n))) for n in new]
print('charts NOAA added in the box:', sorted(set(now) - set(was)), 'taken away:', sorted(set(was) - set(now)))
print('files rewritten on the server since:', sum(now[n]['zipfile_datetime'] != was[n]['zipfile_datetime'] for n in names if n in now), 'newest', max(now[n]['zipfile_datetime_iso8601'] for n in names if n in now))
if new: subprocess.run([sys.executable, str(H / 'fetch.py'), '-73.73,40.79,-73.42,41.11', *new])
