"""Makes the app's small picture of where the water is: one bit for each cell of about 85 m, from the street map's own water areas.
Usage: water_grid.py <part> <parts>. Prints rows of water share, 0 to 9, for each cell (look only)."""
import asyncio, sys, zlib, base64
from playwright.async_api import async_playwright
from live import open_app
from water import jump
S, N, W, E, DY, DX = 40.45, 41.05, -74.30, -73.60, 0.00075, 0.001
SHARE = """([s,w,ny,nx,dy,dx])=>{const m=window.__mwt.getMap(),c=m.getContainer(),Wd=c.clientWidth,H=c.clientHeight,ids=m.getStyle().layers.filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id);
  const fs=m.queryRenderedFeatures({layers:ids}).filter(f=>!['swimming_pool'].includes(f.properties.class)),cv=document.createElement('canvas');cv.width=Wd;cv.height=H;const x=cv.getContext('2d',{willReadFrequently:true});
  for(const f of fs)for(const poly of f.geometry.type==='MultiPolygon'?f.geometry.coordinates:f.geometry.type==='Polygon'?[f.geometry.coordinates]:[]){x.beginPath();for(const r of poly){r.forEach((p,i)=>{const q=m.project(p);i?x.lineTo(q.x,q.y):x.moveTo(q.x,q.y)});x.closePath()}x.fill('evenodd')}
  const d=x.getImageData(0,0,Wd,H).data,out=[];
  for(let j=0;j<ny;j++){let row='';for(let i=0;i<nx;i++){const a=m.project([w+i*dx,s+(j+1)*dy]),b=m.project([w+(i+1)*dx,s+j*dy]);let n=0,k=0;for(let y=Math.round(a.y);y<Math.round(b.y);y++)for(let z=Math.round(a.x);z<Math.round(b.x);z++){k++;if(y<0||z<0||y>=H||z>=Wd)return 'off '+[y,z,H,Wd];if(d[(y*Wd+z)*4+3]>127)n++}row+=k?Math.min(9,Math.ceil(9*n/k)):0}out.push(row)}return out}"""
async def main():
    part, parts = int(sys.argv[1]), int(sys.argv[2]); ny, nx = 100, 100
    tiles = [(r, c) for r in range(0, round((N - S) / DY), ny) for c in range(0, round((E - W) / DX), nx)][part::parts]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 1300, 'height': 1300}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard',layers:{...window.__mwt.S.layers,currents:false,data:false,spatial:false}})"); await pg.wait_for_timeout(2500)
        await pg.evaluate("window.__mwt.getMap().jumpTo({center:[-73.9,40.7]},{originalEvent:{}})"); await pg.wait_for_timeout(1500)
        for r, c in tiles:
            s, w = S + r * DY, W + c * DX; await jump(pg, [w + nx * DX / 2, s + ny * DY / 2], 13.1, 900)
            o = await pg.evaluate(SHARE, [s, w, ny, nx, DY, DX])
            if isinstance(o, str): sys.exit(o)
            print(f'G|{r}|{c}|' + base64.b64encode(zlib.compress('\n'.join(o).encode(), 9)).decode(), flush=True); await asyncio.sleep(0.05)
        await b.close()
asyncio.run(main())
