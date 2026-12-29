"""The chart cells: the 45 New York harbor charts the app uses now, and the Hudson up to 41.55 N. Prints one name per line."""
import json, pathlib, sys
C = json.load(open(pathlib.Path(__file__).parent.parent / 'out/catalog.json')); N = float(sys.argv[1]) if len(sys.argv) > 1 else 41.55
hit = lambda b, w, s, e, n: b[0] < e - .001 and b[2] > w + .001 and b[1] < n - .001 and b[3] > s + .001
nyc = sorted(c['name'] for c in C if c['name'].startswith('US5NY') and hit(c['box'], -74.325, 40.425, -73.725, 40.95))
hud = sorted(c['name'] for c in C if c['name'].startswith('US5NYC') and hit(c['box'], -74.03, 40.95, -73.8, N))
print('\n'.join(nyc + hud) if '-q' in sys.argv else f'{len(nyc)} {nyc}\n{len(hud)} {hud}')
