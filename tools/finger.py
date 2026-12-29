"""A finger drags the Nautical Chart: frames a second, page against page on one machine, in turn, at the sharpness of a recent phone (3 dots a pixel) and with the
processor slowed four times. Usage: finger.py name=page.html ..."""
import asyncio, os, pathlib, statistics, sys
from playwright.async_api import async_playwright
PAGES = dict(a.split('=', 1) for a in sys.argv[1:]); P = {'Stamford': (-73.538, 41.012, 13), 'Oyster Bay': (-73.515, 40.898, 12.4), 'Sound, zoomed out': (-73.575, 40.955, 11), 'harbor': (-74.02, 40.69, 12.5), 'harbor, zoomed out': (-74.03, 40.65, 11)}
P = {k: v for k, v in P.items() if k in os.environ.get('PLACES', k)}
chart = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
async def main():
    R = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); S = {}
        async def pm(route):
            if 'even-photo' in route.request.url: return await route.continue_()
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(chart) - 1)
            await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(chart)}', 'Content-Type': 'application/octet-stream'}, body=chart[a:z + 1])
        for v, f in PAGES.items():
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=3, timezone_id='America/New_York'); pg = await ctx.new_page(); await pg.route('**/*.pmtiles', pm); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(pathlib.Path(f).resolve().as_uri())
            await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.evaluate("window.__mwt.set({base:'%s'})" % os.environ.get('BASE', 'chart') + ""); await pg.wait_for_timeout(8000); S[v] = (pg, await ctx.new_cdp_session(pg))
        for k in range(int(os.environ.get('ROUNDS', 3))):
            for n, q in P.items():
                for v, (pg, c) in S.items():
                    await pg.bring_to_front(); await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", q)
                    try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=9000)
                    except Exception: pass
                    await pg.wait_for_timeout(2500); await c.send('Emulation.setCPUThrottlingRate', {'rate': 4})
                    await pg.evaluate("()=>{const m=window.__mwt.getMap();window.__f=[];m.on('render',window.__r=()=>window.__f.push(performance.now()))}"); await pg.mouse.move(200, 330); await pg.mouse.down()
                    for i in range(1, 16): await pg.mouse.move(200 - i * 8, 330 - i * 13); await pg.wait_for_timeout(45)
                    f = await pg.evaluate("()=>{window.__mwt.getMap().off('render',window.__r);return window.__f}"); await pg.wait_for_timeout(200); await pg.mouse.up(); await c.send('Emulation.setCPUThrottlingRate', {'rate': 1}); await pg.wait_for_timeout(600)
                    if len(f) > 3: R.setdefault((n, v), []).append(1000 * (len(f) - 1) / (f[-1] - f[0]))
        await b.close()
    for n in P: print(f'FINGER {n}:', ' | '.join(f"{v} {statistics.median(R[(n, v)]):.1f} frames a second {[round(x, 1) for x in R[(n, v)]]}" for v in PAGES))
asyncio.run(main())
