"""Where every station arrow is drawn against NOAA's position, at many zooms, and whether land lies between the two (look only)."""
import asyncio, json, math, sys
from playwright.async_api import async_playwright
from live import open_app
from water import WATER, jump
ARGS = ['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']
def dist(a, b): return math.hypot((a[0] - b[0]) * math.cos(math.radians(40.72)) * 111320, (a[1] - b[1]) * 111320)
async def fresh(pg, c, z):
    await pg.evaluate("document.querySelectorAll('.mk.cur').forEach(e=>{delete e.dataset.wz;delete e.dataset.ws})"); await jump(pg, c, z, 2600)
async def land(pg, a, b):
    """At zoom 15 (14 when far apart): is each end on water, and the longest piece of land on the straight line between them, in metres."""
    z = 15.2 if dist(a, b) < 900 else 14.2
    await jump(pg, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], z, 500); await pg.evaluate(WATER + ';0')
    return await pg.evaluate("""([a,b])=>{const m=window.__mwt.getMap(),p=m.project(a),q=m.project(b),N=Math.max(2,Math.round(Math.hypot(p.x-q.x,p.y-q.y)/2)),mpp=40075016.686*Math.cos(40.72*Math.PI/180)/(512*2**m.getZoom());let run=0,best=0,sum=0;
      for(let i=0;i<=N;i++){const w=window.__wet.std(p.x+(q.x-p.x)*i/N,p.y+(q.y-p.y)*i/N);if(w)run=0;else{run++;sum++}best=Math.max(best,run)}const k=Math.hypot(p.x-q.x,p.y-q.y)/N*mpp;return {noaaWet:window.__wet.std(p.x,p.y),drawnWet:window.__wet.std(q.x,q.y),longest:Math.round(best*k),all:Math.round(sum*k)}}""", [a, b])
async def main():
    zooms = [float(x) for x in sys.argv[1:]]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 1280, 'height': 960}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg)
        await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000)
        st = await pg.evaluate("window.__mwt.S.cst.map(s=>({id:s.id,name:s.name,type:s.type,ll:[s.lon,s.lat]}))"); print('stations', len(st), flush=True)
        await jump(pg, [-73.9, 40.72], 10, 45000)  # every station's times come in
        for z in zooms:
            got = {}
            for s in st:
                if s['id'] in got: continue
                await fresh(pg, s['ll'], z)
                rows = await pg.evaluate("()=>{const m=window.__mwt.getMap(),c=m.getContainer();return window.__arrows().filter(a=>a.k==='cur'&&a.full&&!a.wait).filter(a=>{const p=m.project(a.orig);return p.x>110&&p.y>110&&p.x<c.clientWidth-110&&p.y<c.clientHeight-110})}")
                for r in rows: got.setdefault(r['id'], r)
            print(f'ZOOM {z}: {len(got)} of {len(st)} arrows placed; no arrow:', [s['name'] for s in st if s['id'] not in got], flush=True)
            for r in got.values():
                f, k = dist(r['orig'], r['full']), dist(r['orig'], r['small'] or r['full'])
                far = r['full'] if f >= k else r['small']; ln = await land(pg, r['orig'], far) if max(f, k) > 60 else None
                other = min((dist(o['ll'], far), o['name']) for o in st if o['id'] != r['id'])
                print('D|' + json.dumps({'z': z, 'id': r['id'], 'name': next(s['name'] for s in st if s['id'] == r['id']), 'full': round(f), 'small': round(k), 'drawnAs': 'small' if r['compact'] else 'full', 'tier': r['tier'], 'noaa': [round(x, 5) for x in r['orig']], 'far': [round(x, 5) for x in far], 'line': ln, 'other': [round(other[0]), other[1]]}), flush=True); await asyncio.sleep(0.02)
        await b.close()
asyncio.run(main())
