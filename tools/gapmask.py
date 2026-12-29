"""Where the federal photos have no picture, at zoom 14, over the whole of the even photo's area south of 41.25 N: a mask, 32 dots a tile. Usage: gapmask.py"""
import concurrent.futures as F, io, math, pathlib, urllib.request
from PIL import Image
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); X, Y = range(4800, 4864), range(6112, 6192); s = 32
def get(t):
    for _ in range(4):
        try: return t, Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/14/{t[1]}/{t[0]}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read())).convert('RGBA').getchannel('A').resize((s, s), Image.BOX)
        except Exception as e: err = e
    print('lost', t, err); return t, Image.new('L', (s, s), 255)
m = Image.new('L', (len(X) * s, len(Y) * s), 255)
with F.ThreadPoolExecutor(16) as ex:
    for (x, y), im in ex.map(get, [(x, y) for x in X for y in Y]): m.paste(im, ((x - X[0]) * s, (y - Y[0]) * s))
m.save(KEEP / 'gapmask-14.png'); print('PART', m.size, 'without a photo', round(sum(v < 128 for v in m.getdata()) / m.width / m.height, 3))
