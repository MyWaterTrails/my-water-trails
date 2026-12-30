"""Look only: arrows near the edge of the picture and on Nautical Chart far out, before and after a small pan. python edge_look.py"""
import asyncio, base64, json
from playwright.async_api import async_playwright
from arrow_land import page, LOOK, READY, chart_on
from water import WATER, jump
CS = [(-73.98, 40.62), (-74.02, 40.64), (-74.12, 40.62), (-73.84, 40.62), (-74.12, 40.78), (-73.98, 40.78), (-73.84, 40.80), (-73.93, 40.70), (-74.06, 40.55), (-73.75, 40.86)]
async def pic(pg, name):
    d = base64.b64encode(await pg.screenshot(type='jpeg', quality=82)).decode(); print(f'P|START {name}')
    for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.04)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await chart_on(pg); await pg.wait_for_function(READY, timeout=90000); tot = {}
        for base in ('chart', 'standard'):
            await pg.evaluate("b=>window.__mwt.set({base:b,sheet:'map'})", base); await pg.wait_for_timeout(3500)
            for hrs in (0, 3, 6):
                await pg.evaluate("h=>window.__mwt.set({t:Math.round(Date.now()/9e5)*9e5+h*36e5,exact:false})", hrs)
                for z in (10.4, 11.3, 12.2):
                    for i, c in enumerate(CS):
                        if hrs and z != 11.3: continue
                        await jump(pg, c, z, 2500); await pg.evaluate(WATER + ';0'); st = 'std' if base == 'standard' else 'chart'; r0 = await pg.evaluate(LOOK, st); dry0 = [r for r in r0 if not r['wet']]
                        if base == 'chart' and z == 11.3 and i == 0: await pic(pg, f'spot-{hrs}')
                        await pg.evaluate("window.__mwt.getMap().panBy([-70,-50],{duration:300},{originalEvent:{}})"); await pg.wait_for_timeout(3500); r1 = await pg.evaluate(LOOK, st); dry1 = [r for r in r1 if not r['wet']]
                        k = (base, z); a = tot.setdefault(k, [0, 0, 0, 0]); a[0] += len(r0); a[1] += len(dry0); a[2] += len(r1); a[3] += len(dry1)
                        at0 = {r['id']: r['at'] for r in r0 if r['id']}; moved = [r['id'] for r in r1 if r['id'] in at0 and max(abs(r['at'][0] - at0[r['id']][0]), abs(r['at'][1] - at0[r['id']][1])) > .0008]
                        if dry0 or dry1 or moved: print(base, z, c, f'+{hrs} h', '| on land:', [(r['id'] or r['name'], r['x'], r['y'], r['at']) for r in dry0], '| after a pan:', [(r['id'] or r['name'], r['x'], r['y'], r['at']) for r in dry1], '| moved by the pan:', moved, flush=True)
        for k, a in tot.items(): print('TOTAL', *k, 'arrows', a[0], 'on land', a[1], '| after a pan', a[2], 'on land', a[3])
        print('page errors:', errs or 'none'); await b.close()
asyncio.run(main())
