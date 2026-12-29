"""An area first looked at on a later date, then Today again: do the arrows come back? Usage: back_today.py name page.html [rounds]. Prints what NOAA answered when they do not."""
import asyncio, pathlib, sys, time, collections
sys.path.insert(0, 'tests')
from playwright.async_api import async_playwright
from live import open_app
NAME, F = sys.argv[1], sys.argv[2]; ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
SETTLED = "()=>{const m=window.__mwt.getMap();return !m.isMoving()&&m.areTilesLoaded()}"
COUNT = "()=>({st:document.querySelectorAll('.mk.cur:not(.model)').length,model:document.querySelectorAll('.mk.cur.model:not(.still)').length})"
WHY = "()=>{const M=window.__mwt,S=M.S,m=M.getMap(),b=m.getBounds(),v=(S.cst||[]).filter(s=>b.contains([s.lon,s.lat]));return {day:S.day,t:S.t,exact:S.exact,now:Date.now(),sheet:S.sheet,zoom:m.getZoom(),list:(S.cst||[]).length,view:v.length,have:v.filter(s=>S.cev[s.id]).length,cover:v.slice(0,4).map(s=>{const e=S.cev[s.id]||[];return [s.id,e.length,e[0]&&new Date(e[0].t).toISOString(),e.at(-1)&&new Date(e.at(-1).t).toISOString()]}),fail:Object.keys(S.cfail||{}).length,all:document.querySelectorAll('.mk').length,hidden:document.querySelectorAll('.mk.cur[hidden],.mk.cur.off').length,layers:S.layers,keys:Object.keys(S).join(' ')}}"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for r in range(ROUNDS):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); net = []
            t0 = time.time(); pg.on('response', lambda x: net.append((round(time.time() - t0, 1), x.status)) if 'currents_predictions' in x.url else None); pg.on('requestfailed', lambda x: net.append((round(time.time() - t0, 1), str(x.failure)[:40])) if 'currents_predictions' in x.url else None)
            await open_app(pg, url=pathlib.Path(F).resolve().as_uri() + '#explore'); await pg.evaluate("window.__mwt.set({sheet:'map'})")
            async def jump(c, z, w):
                await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z})", [c, z])
                try: await pg.wait_for_function(SETTLED, timeout=15000)
                except Exception: pass
                await pg.wait_for_timeout(w)
            async def pick(d):
                await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1000); await pg.locator(f'[data-day="{d}"]').first.click(); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(10000)
            await jump([-74.0, 40.70], 13, 5000); await pick(3); await jump([-73.99, 40.70], 10, 45000); c3 = (await pg.evaluate(COUNT))['st']; mark = time.time() - t0; await pick(0); c0 = (await pg.evaluate(COUNT)); w = 10
            while c0['st'] < c3 and w < 100: await pg.wait_for_timeout(5000); w += 5; c0 = await pg.evaluate(COUNT)
            n = collections.Counter((('before' if t < mark else 'after'), s) for t, s in net); print(('PASS ' if c0['st'] >= c3 else 'FAIL ') + f'{NAME} round {r}: {c3} arrows on day 3, {c0} back on Today after {w} s', dict(n), errs, flush=True)
            if c0['st'] < c3: print('  WHY', await pg.evaluate(WHY), [x for x in net if x[0] >= mark][:30], flush=True); await pg.screenshot(path=f'tests/out/keep/back-{NAME}-{r}.png')
            await ctx.close()
        await b.close()
pathlib.Path('tests/out/keep').mkdir(parents=True, exist_ok=True); asyncio.run(main())
