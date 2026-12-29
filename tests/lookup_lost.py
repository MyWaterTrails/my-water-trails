"""What the arrows do when the map cannot tell water from land, for each way that can really happen (look only)."""
import asyncio, base64, json, sys
from playwright.async_api import async_playwright
from live import open_app, APP
from water import WATER, jump
ARGS = ['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']
PLACES = {'Brooklyn Bridge': [-74.0005, 40.6975, 13.6], 'Hell Gate': [-73.9235, 40.7790, 13.6], 'Harlem River': [-73.9330, 40.8080, 13.6], 'The Kills': [-74.1300, 40.6450, 12.6], 'Hudson': [-73.9750, 40.8250, 13.6], 'whole harbor': [-74.0, 40.70, 10.4]}
ROWS = "()=>{const m=window.__mwt.getMap();if(!m)return null;const c=m.getContainer();return (window.__arrows?window.__arrows():[]).filter(a=>!a.off&&a.vis&&!a.wait).filter(a=>{const p=m.project(a.at);return p.x>4&&p.y>4&&p.x<c.clientWidth-4&&p.y<c.clientHeight-4}).map(a=>({k:a.k,id:a.id,name:a.name,at:a.at,orig:a.orig}))}"
THROW = "()=>{const m=window.__mwt.getMap();m.queryRenderedFeatures=()=>{throw new Error('test: water lookup failed')}}"
NOCANVAS = "const g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,o){return t==='2d'&&o&&o.willReadFrequently?null:g.call(this,t,o)}"
async def main(mode):
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); lost = {'on': False}
        street = lambda u: 'openfreemap' in u and u.split('?')[0].endswith('.pbf') and '/fonts/' not in u
        async def tile(route):
            if lost['on'] == 'all' or (lost['on'] == 'some' and hash(route.request.url) % 3 == 0): return await route.abort()
            if lost['on'] == 'slow': await asyncio.sleep(25)
            try: await route.continue_()
            except Exception: pass
        await ctx.route(street, tile)
        if mode == 'canvas': await pg.add_init_script(NOCANVAS)
        if mode == 'start':
            lost['on'] = 'all'; await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(APP)
            for s in (10, 30, 60): await pg.wait_for_timeout(10000 if s == 10 else 20000 if s == 30 else 30000); print(f'START WITH NO STREET MAP after {s} s:', await pg.evaluate("document.querySelector('#map-status')?.innerText||'no message'"), '· arrows shown', await pg.evaluate("document.querySelectorAll('.mk.cur').length"), flush=True)
            return await b.close()
        await open_app(pg); await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_function("(()=>{const S=window.__mwt.S;return !!(S.model&&S.cst&&S.cst.some(s=>S.cev[s.id]))})()", timeout=90000)
        if mode != 'cold': 
            for c in PLACES.values(): await jump(pg, c[:2], 12, 9000)   # times come in, and coarse tiles with them
        if mode == 'throw': await pg.evaluate(THROW)
        if mode in ('all', 'some', 'slow', 'cold'): lost['on'] = 'all' if mode == 'cold' else mode
        out = []
        for n, c in PLACES.items():
            await pg.evaluate("document.querySelectorAll('.mk.cur').forEach(e=>{delete e.dataset.wz;delete e.dataset.ws})")
            await pg.evaluate("([x,y,z])=>window.__mwt.getMap().jumpTo({center:[x,y],zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", c)
            for wait in (4, 14):
                await pg.wait_for_timeout(4000 if wait == 4 else 10000); rows = await pg.evaluate(ROWS); out.append((n, c, wait, rows))
            shot = await pg.screenshot(type='jpeg', quality=50, scale='css'); out[-1] += (shot, await pg.evaluate("document.querySelector('#map-status')?.innerText||''"))
        # the same map with everything back: which of those arrows were on land?
        lost['on'] = False; good = await ctx.new_page(); await open_app(good); await good.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); seen = {}
        for n, c, wait, rows, *rest in out:
            land = []
            for r in rows or []:
                k = tuple(round(x, 5) for x in r['at'])
                if k not in seen:
                    await jump(good, r['at'], 15.4, 350); await good.evaluate(WATER + ';0'); seen[k] = await good.evaluate("a=>{const q=window.__mwt.getMap().project(a);return window.__wet.std(q.x,q.y)}", r['at'])
                if not seen[k]: land.append(f"{r['name'] if r['k']=='cur' else 'model ' + r['id']}")
            print(f"{mode} · {n} · after {wait} s: {sum(r['k']=='cur' for r in rows or [])} station and {sum(r['k']=='model' for r in rows or [])} model arrows, {len(land)} with the middle on land: {land}" + (f" · message: {rest[1]!r}" if rest else ''), flush=True)
            if rest:
                d = base64.b64encode(rest[0]).decode(); print(f"P|START {mode}-{n.replace(' ', '-')}")
                for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(0.06)
        await b.close()
asyncio.run(main(sys.argv[1]))
