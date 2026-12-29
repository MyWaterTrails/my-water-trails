"""The blue-tinted square in the federal photos near Stamford: the same ground at zoom 13 to 16, at one scale. Usage: tint.py"""
import concurrent.futures as F, io, math, pathlib, urllib.request
from PIL import Image
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); B = (-73.52, 41.045, -73.41, 41.14)
fx = lambda lon, z: (lon + 180) / 360 * 2 ** z; fy = lambda lat, z: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** z
for z in (13, 14, 15, 16):
    s = 2 ** (22 - z); x0, x1, y0, y1 = fx(B[0], z), fx(B[2], z), fy(B[3], z), fy(B[1], z); T = [(x, y) for x in range(int(x0), int(x1) + 1) for y in range(int(y0), int(y1) + 1)]
    def get(t):
        for _ in range(3):
            try: return t, Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{t[1]}/{t[0]}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read())).convert('RGB')
            except Exception as e: err = e
        print(z, t, err); return t, Image.new('RGB', (256, 256))
    m = Image.new('RGB', (int((x1 - x0) * s), int((y1 - y0) * s)))
    with F.ThreadPoolExecutor(12) as ex:
        for (x, y), im in ex.map(get, T): m.paste(im.resize((s, s), Image.BOX if s < 256 else Image.NEAREST), (round((x - x0) * s), round((y - y0) * s)))
    m.save(KEEP / f'tint-{z}.jpg', quality=92); print('PART', z, len(T), m.size)
