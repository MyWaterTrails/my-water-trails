"""The chart cells: the 45 New York harbor charts the app uses now, the Hudson up to 41.55 N and western Long Island Sound to
Stamford and Oyster Bay (73.425 W). Prints one name per line."""
import json, pathlib, sys
C = json.load(open(pathlib.Path(__file__).parent.parent / 'out/catalog.json')); N = float(sys.argv[1]) if len(sys.argv) > 1 else 41.55
hit = lambda b, w, s, e, n: b[0] < e - .001 and b[2] > w + .001 and b[1] < n - .001 and b[3] > s + .001
nyc = sorted(c['name'] for c in C if c['name'].startswith('US5NY') and hit(c['box'], -74.325, 40.425, -73.725, 40.95))
hud = sorted(c['name'] for c in C if c['name'].startswith('US5NYC') and hit(c['box'], -74.03, 40.95, -73.8, N))
snd = sorted(c['name'] for c in C if c['name'].startswith('US5') and hit(c['box'], -73.725, 40.8, -73.425, 41.1) and c['name'] not in nyc + hud)
print('\n'.join(nyc + hud + snd) if '-q' in sys.argv else f'{len(nyc)} {nyc}\n{len(hud)} {hud}\n{len(snd)} {snd}')
