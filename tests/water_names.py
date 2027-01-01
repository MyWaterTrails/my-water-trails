"""Makes src/data/waterNames.js: the name of the water in every cell of src/data/waterGrid.js, from the named water areas on NOAA's own charts.
One rule for all water, so no place needs its own line (Jan 1, 2027; before, the app took the nearest name on the street map, and Bayonne Bridge was "Brooks Lake"):
  1. A cell takes the name of the charted water area that it lies in, the smallest one: Gowanus Bay inside no other, Flushing Bay beside the East River.
     NOAA's harbor charts decide wherever there is one, its coarser charts only elsewhere. Lakes on land (LAKARE) never name tidal water. Names of reefs,
     shoals, flats, anchorages and federal projects are no names of water.
  2. A channel names its water only where no larger water around it has a name, and only when shores make up enough of its edge (OPEN): Buttermilk Channel is a
     strait, Anchorage Channel a lane through the Upper Bay. Inside Jamaica Bay it is Jamaica Bay.
  3. Three waters have NOAA's name but no outline in its chart files, or only a sliver of one, so each is placed by hand on the water there that no outline names
     (PLACED): the Upper Bay, printed on chart 12327; the Arthur Kill from Ward Point to Fresh Kills, where NOAA's own station is "Tottenville, Arthur Kill River"; and
     Oyster Bay Harbor west of the village. Outlines from NOAA would replace them. No other place has a line of its own.
  4. The rest takes the nearest name that its own water leads to, within one nautical mile, and only from a water at least half as large as the gap itself: a creek
     never names the kill that it runs into. Water farther from any name gets none here.
Usage: water_names.py get <charts.json> <areas.json.gz>   reads NOAA's chart files (needs network and ogr2ogr); charts.json is [[name, scale, west, south, east, north], ...]
       water_names.py make <charts.json> <areas.json.gz>  writes src/data/waterNames.js (needs numpy, scipy and pillow)"""
import collections, concurrent.futures as cf, gzip, io, json, os, pathlib, re, subprocess, sys, time, urllib.request, zipfile
PLACED, OPEN, REACH, OCEAN = {'Upper Bay': (40.66, -74.045), 'Arthur Kill': (40.535, -74.251), 'Oyster Bay Harbor': (40.883, -73.533)}, 0.7, 110, 'North Atlantic Ocean'  # REACH in fifths of a cell: 110 is one nautical mile
A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'

def get(charts, out):
    W = pathlib.Path('/tmp/enc'); W.mkdir(exist_ok=True); C = json.load(open(charts))
    def one(c):
        n = c[0]
        for k in range(4):
            try: z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://www.charts.noaa.gov/ENCs/{n}.zip', headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read())); break
            except Exception as e: last = e; time.sleep(3)
        else: sys.exit(f'{n}: {last}')
        for f in z.namelist():  # the chart and every correction to it
            if (b := os.path.basename(f)).startswith(n + '.0'): (W / b).write_bytes(z.read(f))
        found = []
        for L in ('SEAARE', 'RIVERS', 'CANALS', 'LAKARE'):
            d = W / f'{n}_{L}.json'; subprocess.run(['ogr2ogr', '-q', '-f', 'GeoJSON', '-skipfailures', str(d), str(W / f'{n}.000'), L], env=dict(os.environ, OGR_S57_OPTIONS='SPLIT_MULTIPOINT=ON,RETURN_PRIMITIVES=OFF,LNAM_REFS=ON'), capture_output=True)
            if d.exists() and d.stat().st_size > 2:
                for f in json.load(open(d), parse_float=lambda x: round(float(x), 5)).get('features', []):
                    p, g = f['properties'], f.get('geometry')
                    if g and p.get('OBJNAM'): found.append([p['OBJNAM'], L, p.get('CATSEA'), n, c[1], g['type'], g['coordinates']])
        return found
    with cf.ThreadPoolExecutor(8) as ex: T = [x for o in ex.map(one, C) for x in o]
    with gzip.open(out, 'wt') as f: json.dump(T, f, separators=(',', ':'))
    print(len(C), 'charts,', len(T), 'named areas')

WATER = re.compile(r'\b(river|bay|creek|harbou?r|cove|inlet|sound|kills?|kull|channel|basin|canal|gut|gulf|ocean|race|gate|narrows|passage|zee|straits?|bight|lagoon|roads|slip|lake|ponds?|millpond)\b', re.I)
NO_WATER = re.compile(r'anchorage|anchorae|naval|scheme|zone|federal|\block\b|station|marina|,|\b(?:bar|rocks?|reef|shoals?|flats|ledge)$', re.I)
BOTTOM = {'3', '8', '9', '10', '13', '14', '36'}  # NOAA's own word for the area (CATSEA): bank, mud flats, reef, ledge, shoal, knoll, hole
def named(n, layer, cat): return layer != 'LAKARE' and cat not in BOTTOM and WATER.search(n) and not NO_WATER.search(n) and not (layer != 'SEAARE' and re.search(r'\b(lake|ponds?)\b', n, re.I))

def make(charts, areas):
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy import ndimage as nd
    text = open('src/data/waterGrid.js').read(); G = {k: float(v) for k, v in re.findall(r'(\w+): (-?[\d.]+)', re.search(r'GRID = \{(.*?)\}', text)[1])}; s, w, dy, dx, ny, nx = G['s'], G['w'], G['dy'], G['dx'], int(G['ny']), int(G['nx'])
    wet = np.zeros((ny, nx), bool); R8 = np.ones((3, 3), int)
    for j, row in enumerate(re.search(r"ROWS = '([^']*)'", text)[1].split('.')):
        at = on = 0
        for i in range(0, len(row), 2):
            k = A.index(row[i]) * 64 + A.index(row[i + 1])
            if on: wet[j, at:at + k] = 1
            at += k; on ^= 1
    fine = np.zeros((ny, nx), bool)
    for n, _, a, b, c, d in json.load(open(charts)):
        if n.startswith('US5'): fine[max(0, round((b - s) / dy)):max(0, round((d - s) / dy)), max(0, round((a - w) / dx)):max(0, round((c - w) / dx))] = 1
    def cells(rings):
        """Which cells an area touches, and how much of each, in sixteenths."""
        xs, ys = [p[0] for p in rings[0]], [p[1] for p in rings[0]]; c0, c1 = max(0, int((min(xs) - w) / dx)), min(nx, int((max(xs) - w) / dx) + 1); r0, r1 = max(0, int((min(ys) - s) / dy)), min(ny, int((max(ys) - s) / dy) + 1)
        if c1 <= c0 or r1 <= r0: return None
        im = Image.new('L', ((c1 - c0) * 4, (r1 - r0) * 4)); d = ImageDraw.Draw(im)
        for i, ring in enumerate(rings):
            if len(ring) > 2: d.polygon([((x - w - c0 * dx) / dx * 4 - .5, (y - s - r0 * dy) / dy * 4 - .5) for x, y, *_ in ring], fill=int(i == 0))
        return (slice(r0, r1), slice(c0, c1)), np.asarray(im).reshape(r1 - r0, 4, c1 - c0, 4).sum((1, 3)).astype(np.uint8)
    share, lane = {}, {}
    for n, layer, cat, chart, _, kind, rings in json.load(gzip.open(areas, 'rt')):
        n = re.sub(r'\s+', ' ', n).strip(); n = n[0].upper() + n[1:]
        if kind != 'Polygon' or not named(n, layer, str(cat)): continue
        f = cells(rings)
        if not f: continue
        z, a = f; a = np.where(fine[z] == chart.startswith('US5'), a, 0).astype(np.uint8)
        if a.any(): share.setdefault(n, np.zeros((ny, nx), np.uint8)); np.maximum(share[n][z], a, out=share[n][z]); lane[n] = lane.get(n) or str(cat) == '44' or bool(re.search(r'\bchannel\b', n, re.I))
    parts = []  # each place by itself: there are several Mill Creeks
    for n, b in share.items():
        lab, _ = nd.label((b > 0) & wet, R8)
        for i, z in enumerate(nd.find_objects(lab), 1): m = lab[z] == i; parts.append((n, int(m.sum()), z, np.where(m, b[z], 0)))
    def open_edge(z, m):
        """How much of an area's edge is water: 1 for a lane through a bay, 0 for shores all around."""
        a, b = max(0, z[0].start - 1), max(0, z[1].start - 1); q = (slice(a, min(ny, z[0].stop + 1)), slice(b, min(nx, z[1].stop + 1))); M = np.zeros((q[0].stop - a, q[1].stop - b), bool); M[z[0].start - a:z[0].stop - a, z[1].start - b:z[1].stop - b] = m > 0
        ring = nd.binary_dilation(M) & ~M; return (ring & wet[q]).sum() / max(1, ring.sum())
    names, name = [''], np.zeros((ny, nx), np.int16)
    def give(n, z, m, full=99):  # an area that fills less than a third of a cell names it only when nothing else does
        if n not in names: names.append(n)
        v = name[z]; v[(m >= full) | ((m > 0) & (v == 0))] = names.index(n)
    for n, size, z, m in sorted((p for p in parts if not lane[p[0]] and p[0] != OCEAN), key=lambda p: (-p[1], p[0])): give(n, z, m, 5)
    for n, size, z, m in sorted((p for p in parts if lane[p[0]]), key=lambda p: (p[1], p[0])):
        if open_edge(z, m) < OPEN: give(n, z, m)
    lab, _ = nd.label(wet & (name == 0), R8)
    for n, (la, lo) in PLACED.items():
        r, c = int((la - s) / dy), int((lo - w) / dx); around = lab[r - 2:r + 3, c - 2:c + 3]
        if n not in names: names.append(n)
        name[lab == np.bincount(around[around > 0]).argmax()] = names.index(n)
    for n, size, z, m in parts:
        if n == OCEAN: give('Atlantic Ocean', z, m)
    gaps, n_gaps = nd.label(wet & (name == 0), R8); gap = np.append(0, nd.sum(gaps > 0, gaps, range(1, n_gaps + 1))); size = np.bincount(name[wet], minlength=len(names))
    steps, cost = [collections.deque() for _ in range(REACH + 8)], np.where(name > 0, 0, 9999)
    for r, c in zip(*np.where((name > 0) & nd.binary_dilation(wet & (name == 0), R8))): steps[0].append((r, c))
    at = lambda r, c: 0 <= r < ny and 0 <= c < nx and wet[r, c]
    for k in range(REACH + 1):
        while steps[k]:
            r, c = steps[k].popleft()
            if cost[r, c] != k: continue
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = k + (7 if a and b else 5)
                    if (a or b) and at(r + a, c + b) and (not (a and b) or at(r + a, c) or at(r, c + b)) and q <= REACH and q < cost[r + a, c + b] and 2 * size[name[r, c]] > gap[gaps[r + a, c + b]]: cost[r + a, c + b] = q; name[r + a, c + b] = name[r, c]; steps[q].append((r + a, c + b))
    if os.environ.get('GAPS'):  # to look at: what the larger pieces of water without an outline are called now
        for i in sorted(range(1, n_gaps + 1), key=lambda i: -gap[i]):
            if gap[i] < 60: break
            y, x = np.where(gaps == i); print(int(gap[i]), f'{s + y.min() * dy:.3f}..{s + y.max() * dy:.3f} {w + x.min() * dx:.3f}..{w + x.max() * dx:.3f}', collections.Counter(names[k] or '-' for k in name[gaps == i]).most_common(4))
    use = [0] + [i for i, _ in collections.Counter(int(x) for x in name[wet]).most_common() if i]; to = {i: k for k, i in enumerate(use)}; rows = []
    for r in range(ny):
        v, row, i = [to[int(x)] for x in name[r][wet[r]]], '', 0
        while i < len(v):
            j = i
            while j < len(v) and v[j] == v[i]: j += 1
            n = j - i; row += A[v[i] // 64] + A[v[i] % 64] + (A[n] if n < 48 else A[48 + n // 64 // 64] + A[n // 64 % 64] + A[n % 64]); i = j
        rows.append(row)
    open('src/data/waterNames.js', 'w').write("// The name of the water in each cell of waterGrid.js, from the named water areas on NOAA's charts. Made by tests/water_names.py, which has the rule. Do not edit by hand.\n"
        "// A row gives its water cells from west to east: two characters for the name, its place in NAMES, and one or three for how many cells. Names are NOAA's own spelling.\n"
        'export const NAMES = ' + json.dumps([names[i] for i in use], ensure_ascii=False, separators=(',', ':')).replace("'", "\\'").replace('"', "'") + ";\nexport const NAME_ROWS = '" + '.'.join(rows) + "';\n")
    print(len(use) - 1, 'names,', int((wet & (name == 0)).sum()), 'water cells of', int(wet.sum()), 'without one,', os.path.getsize('src/data/waterNames.js'), 'bytes')
if __name__ == '__main__': {'get': get, 'make': make}[sys.argv[1]](*sys.argv[2:])
