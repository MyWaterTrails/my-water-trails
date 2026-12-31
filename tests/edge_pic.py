"""Pictures only: the arrow off Bay Ridge on Nautical Chart, far out, the same time in every version. python edge_pic.py"""
import asyncio, base64
from playwright.async_api import async_playwright
from arrow_land import page, LOOK, READY, chart_on
from edge_look import NEAR
from water import WATER, jump
async def pic(pg, name, **k):
    d = base64.b64encode(await pg.screenshot(type='jpeg', quality=88, **k)).decode(); print(f'P|START {name}')
    for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.04)
async def show(pg, name):
    await pic(pg, name); rows = await pg.evaluate(LOOK, 'chart'); print(name, 'edge: on land', await pg.evaluate(NEAR, ['chart', [r for r in rows if not r['wet']]]), 'edge m2139', await pg.evaluate(NEAR, ['chart', [r for r in rows if r['id'] == 'm2139']]))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True)
        await chart_on(pg); await pg.wait_for_function(READY, timeout=90000)
        for k, t in (('a', '2026-12-30T23:30:00Z'), ('b', '2026-12-31T05:30:00Z')):
            await pg.evaluate("t=>window.__mwt.set({t:Date.parse(t),exact:false})", t); await jump(pg, (-74.06, 40.55), 10.4, 3500)
            await jump(pg, (-73.98, 40.62), 11.3, 5000); await pg.evaluate(WATER + ';0'); await show(pg, k + '-edge')
            await pg.evaluate("window.__mwt.getMap().panBy([-150,-80],{duration:400},{originalEvent:{}})"); await pg.wait_for_timeout(5000); await show(pg, k + '-panned')
        await b.close()
asyncio.run(main())
