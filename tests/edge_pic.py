"""Pictures only: the arrow off Bay Ridge on Nautical Chart, far out, the same time in every version. python edge_pic.py"""
import asyncio, base64
from playwright.async_api import async_playwright
from arrow_land import page, LOOK, READY, chart_on
from water import WATER, jump
async def pic(pg, name, **k):
    d = base64.b64encode(await pg.screenshot(type='jpeg', quality=88, **k)).decode(); print(f'P|START {name}')
    for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.04)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True)
        await chart_on(pg); await pg.wait_for_function(READY, timeout=90000); await pg.evaluate("window.__mwt.set({t:Date.parse('2026-12-31T02:30:00Z'),exact:false})")
        await jump(pg, (-73.98, 40.62), 11.3, 5000); await pic(pg, 'edge'); await pg.evaluate(WATER + ';0'); print('edge', [r for r in await pg.evaluate(LOOK, 'chart') if not r['wet']])
        await pg.evaluate("window.__mwt.getMap().panBy([-150,-80],{duration:400},{originalEvent:{}})"); await pg.wait_for_timeout(5000); await pic(pg, 'panned'); rows = await pg.evaluate(LOOK, 'chart'); print('panned', [r for r in rows if not r['wet']])
        for r in rows:
            if r['id'] == 'm2139': print('m2139 at', r)
        await b.close()
asyncio.run(main())
