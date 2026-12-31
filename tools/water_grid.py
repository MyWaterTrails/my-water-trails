"""Makes the app's small picture of where the water is: one bit for each cell of about 85 m, from the street map's own water areas.
Usage: water_grid.py <part> <parts> prints the share of water, 0 to 9, in each cell of that part (needs network, about 5 minutes each).
Then: water_grid.py make <its printed output, one file or more> writes src/data/waterGrid.js.
To reach further north: raise N, print only the new rows (water_grid.py <part> <parts> <first new row>), then water_grid.py add <output> puts them
on top and leaves every row the app already has as it is."""
import asyncio, collections, re, sys, zlib, base64
from playwright.async_api import async_playwright
from live import open_app
from water import jump
S, N, W, E, DY, DX = 40.30, 41.575, -74.30, -71.80, 0.00075, 0.001
SHARE = """([s,w,ny,nx,dy,dx])=>{const m=window.__mwt.getMap(),c=m.getContainer(),Wd=c.clientWidth,H=c.clientHeight,ids=m.getStyle().layers.filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id);
  const fs=m.queryRenderedFeatures({layers:ids}).filter(f=>!['swimming_pool'].includes(f.properties.class)),cv=document.createElement('canvas');cv.width=Wd;cv.height=H;const x=cv.getContext('2d',{willReadFrequently:true});
  for(const f of fs)for(const poly of f.geometry.type==='MultiPolygon'?f.geometry.coordinates:f.geometry.type==='Polygon'?[f.geometry.coordinates]:[]){x.beginPath();for(const r of poly){r.forEach((p,i)=>{const q=m.project(p);i?x.lineTo(q.x,q.y):x.moveTo(q.x,q.y)});x.closePath()}x.fill('evenodd')}
  const d=x.getImageData(0,0,Wd,H).data,out=[];
  for(let j=0;j<ny;j++){let row='';for(let i=0;i<nx;i++){const a=m.project([w+i*dx,s+(j+1)*dy]),b=m.project([w+(i+1)*dx,s+j*dy]);let n=0,k=0;for(let y=Math.round(a.y);y<Math.round(b.y);y++)for(let z=Math.round(a.x);z<Math.round(b.x);z++){k++;if(y<0||z<0||y>=H||z>=Wd)return 'off '+[y,z,H,Wd];if(d[(y*Wd+z)*4+3]>127)n++}row+=k?Math.min(9,Math.ceil(9*n/k)):0}out.push(row)}return out}"""
A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
def make(files, add=False):
    ny, nx = round((N - S) / DY), round((E - W) / DX); share = [[0] * nx for _ in range(ny)]; seen = [[0] * nx for _ in range(ny)]; tiles = 0
    text = open('src/data/waterGrid.js').read(); old = re.search(r"ROWS = '([^']*)'", text)[1].split('.') if add else []
    for j, row in enumerate(old):
        at = on = 0
        for i in range(0, len(row), 2):
            k = A.index(row[i]) * 64 + A.index(row[i + 1])
            if on: seen[j][at:at + k] = [1] * k
            at += k; on ^= 1
    for f in files:
        for m in re.finditer(r'G\|(\d+)\|(\d+)\|(\S+)', open(f).read()):
            tiles += 1
            for j, row in enumerate(zlib.decompress(base64.b64decode(m[3])).decode().split('\n')):
                for i, ch in enumerate(row): share[int(m[1]) + j][int(m[2]) + i] = int(ch)
    if tiles != ((ny - len(old)) // 100) * (nx // 100): sys.exit(f'{tiles} parts found, not all of them')
    # only water that reaches the Upper Bay is kept
    q = collections.deque([(len(old) - 1, c) for c in range(nx) if seen[len(old) - 1][c]] if add else [(int((40.65 - S) / DY), int((-74.05 - W) / DX))]); seen[q[0][0]][q[0][1]] = 1
    while q:
        r, c = q.popleft()
        for x in (r - 1, r, r + 1):
            for y in (c - 1, c, c + 1):
                if len(old) <= x < ny and 0 <= y < nx and share[x][y] and not seen[x][y]: seen[x][y] = 1; q.append((x, y))
    rows = []
    for r in seen:
        s, on, k = '', 0, 0
        for v in r:
            if v != on: s += A[k // 64] + A[k % 64]; on ^= 1; k = 0
            k += 1
        rows.append(s + (A[k // 64] + A[k % 64] if on else ''))
    text = re.sub(r'ny: \d+', f'ny: {ny}', re.sub(r"ROWS = '[^']*'", lambda _: "ROWS = '" + '.'.join(rows) + "'", text)); open('src/data/waterGrid.js', 'w').write(text)
async def main():
    part, parts, first = int(sys.argv[1]), int(sys.argv[2]), int((sys.argv + [0])[3]); ny, nx = 100, 100
    tiles = [(r, c) for r in range(first, round((N - S) / DY), ny) for c in range(0, round((E - W) / DX), nx)][part::parts]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 1300, 'height': 1300}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard',layers:{...window.__mwt.S.layers,currents:false,data:false,spatial:false}})"); await pg.wait_for_timeout(2500)
        await pg.evaluate("window.__mwt.getMap().jumpTo({center:[-73.0,40.8]},{originalEvent:{}})"); await pg.wait_for_timeout(1500)
        for r, c in tiles:
            s, w = S + r * DY, W + c * DX; await jump(pg, [w + nx * DX / 2, s + ny * DY / 2], 13.1, 900)
            o = await pg.evaluate(SHARE, [s, w, ny, nx, DY, DX])
            if isinstance(o, str): sys.exit(o)
            print(f'G|{r}|{c}|' + base64.b64encode(zlib.compress('\n'.join(o).encode(), 9)).decode(), flush=True); await asyncio.sleep(0.05)
        await b.close()
if sys.argv[1] in ('make', 'add'): make(sys.argv[2:], sys.argv[1] == 'add')
else: asyncio.run(main())
