"""How much of the Satellite view's photos exist. Usage: sat.py <usgs|nys> <zoom> [round]
Every tile over the chart's area (Beacon to the harbor to Stamford): answer, time, share of the tile without a photo. Keeps a mosaic (gaps magenta)."""
import concurrent.futures as F, io, json, math, pathlib, sys, time, urllib.request, collections
from PIL import Image
src, z = sys.argv[1], int(sys.argv[2]); BOX = (-74.325, 40.425, -73.425, 41.55)
if z >= 15: BOX = (-73.70, 40.88, -73.50, 41.02)
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); W = 20037508.342789244
tx = lambda lon: int((lon + 180) / 360 * 2 ** z); ty = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** z)
X = range(tx(BOX[0]), tx(BOX[2]) + 1); Y = range(ty(BOX[3]), ty(BOX[1]) + 1); s = 64 if z <= 13 else 32
def url(x, y):
    if src == 'usgs': return f'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}'
    r = 2 * W / 2 ** z; a, b = -W + x * r, W - y * r
    return f'https://orthos.its.ny.gov/arcgis/rest/services/wms/Latest/MapServer/export?bbox={a},{b - r},{a + r},{b}&bboxSR=3857&imageSR=3857&size=128,128&format=png32&transparent=true&f=image'
def get(t):
    x, y = t; t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url(x, y), headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r: d, st, ct = r.read(), r.status, r.headers.get('content-type')
    except Exception as e: return x, y, str(getattr(e, 'code', type(e).__name__)), None, None, time.time() - t0, None
    dt = time.time() - t0
    try: im = Image.open(io.BytesIO(d)); mode = im.format + ' ' + im.mode; im = im.convert('RGBA').resize((s, s), Image.NEAREST)
    except Exception: return x, y, st, ct, None, dt, None
    px = list(im.getdata()); gone = sum(p[3] < 128 for p in px) / len(px); white = sum(p[3] >= 128 and min(p[:3]) >= 253 for p in px) / len(px); black = sum(p[3] >= 128 and max(p[:3]) <= 2 for p in px) / len(px)
    return x, y, st, mode, (gone, white, black), dt, im
T = [(x, y) for y in Y for x in X]
with F.ThreadPoolExecutor(12) as ex: R = list(ex.map(get, T))
c = collections.Counter((str(r[2]), r[3]) for r in R); times = sorted(r[5] for r in R); m = Image.new('RGB', (len(X) * s, len(Y) * s), (255, 0, 0)); g = [0, 0, 0]; full = 0
for r in R:
    if r[6]:
        i = Image.new('RGBA', (s, s), (255, 0, 255, 255)); i.alpha_composite(r[6]); m.paste(i.convert('RGB'), ((r[0] - X[0]) * s, (r[1] - Y[0]) * s)); full += r[4][0] > .99
        for k in range(3): g[k] += r[4][k]
m.save(KEEP / f'sat-{src}-{z}.jpg', quality=85)
print(src, 'zoom', z, len(T), 'tiles', dict(c), '| no photo %.1f%%, white %.1f%%, black %.1f%% | tiles with no photo at all' % tuple(100 * v / len(T) for v in g), full, '| seconds half', round(times[len(times) // 2], 2), 'slowest tenth', round(times[-len(times) // 10], 2), '| origin tile', X[0], Y[0])
