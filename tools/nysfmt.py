"""New York State's photos: the same tile as the app asks for it (PNG) and in the lighter mixed format the service offers. Usage: nysfmt.py"""
import io, math, pathlib, time, urllib.request
from PIL import Image, ImageChops
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); W = 20037508.342789244
def get(lon, lat, z, fmt):
    r = 2 * W / 2 ** z; x = int((lon + 180) / 360 * 2 ** z); y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** z); a, b = -W + x * r, W - y * r
    t = time.time(); q = urllib.request.urlopen(urllib.request.Request(f'https://orthos.its.ny.gov/arcgis/rest/services/wms/Latest/MapServer/export?bbox={a},{b - r},{a + r},{b}&bboxSR=3857&imageSR=3857&size=512,512&format={fmt}&transparent=true&f=image', headers={'User-Agent': 'Mozilla/5.0', 'Origin': 'https://example.com'}), timeout=60); d = q.read(); return d, q.headers.get('content-type'), q.headers.get('access-control-allow-origin'), time.time() - t
for n, q in {'harbor': (-74.0, 40.698, 14), 'close': (-74.0, 40.698, 17), 'state line': (-73.655, 40.99, 14), 'gap': (-73.55, 40.97, 14), 'river edge': (-74.03, 40.75, 15)}.items():
    A = None
    for f in ('png32', 'jpgpng', 'png32', 'jpgpng'):
        d, ct, co, s = get(*q, f); im = Image.open(io.BytesIO(d)); print(f'WORK {n}: {f}', im.format, im.mode, len(d) // 1000, 'kB', ct, 'open to pages:', co, round(s, 1), 's', '| clear share', round(sum(v < 128 for v in im.convert('RGBA').getchannel('A').getdata()) / im.width / im.height, 3)); i = im.convert('RGBA').convert('RGB')
        if A is None: A = i; i.save(KEEP / f'nys-{n[:5]}-png.png')
        elif f == 'jpgpng': i.save(KEEP / f'nys-{n[:5]}-jpg.png')
