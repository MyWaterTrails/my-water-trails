"""The harbor model arrow by Bay Ridge that a check found on land: is it there on both branches, and is it when NOAA leaves the stations beside it out? (look only)"""
import asyncio, base64, json, sys
from playwright.async_api import async_playwright
from arrow_land import page, LOOK, READY, chart_on
from water import WATER, jump
SPOT = (-74.03284, 40.64561)
INFO = "([x,y])=>{const S=window.__mwt.S,d=(s)=>Math.hypot((s.lon-x)*45.5,(s.lat-y)*60),c=S.model.cells.map((q,i)=>[i,q.lon,q.lat,+d(q).toFixed(2)]).sort((a,b)=>a[3]-b[3]).slice(0,4);return {cells:c,stations:S.cst.map(s=>[s.id,s.name,+d(s).toFixed(2)]).filter(s=>s[2]<2).sort((a,b)=>a[2]-b[2]),run:S.model.meta&&S.model.meta.issue}}"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True)
        await chart_on(pg); await pg.wait_for_function(READY, timeout=90000); print(json.dumps(await pg.evaluate(INFO, list(SPOT))))
        for when in ('as it is', 'stations beside it missing'):
            for base in ('chart', 'standard'):
                await pg.evaluate("b=>window.__mwt.set({base:b,sheet:'map'})", base); await pg.wait_for_timeout(3000)
                if when != 'as it is': await pg.evaluate("([x,y])=>{const M=window.__mwt,S=M.S;for(const s of S.cst)if(Math.hypot((s.lon-x)*45.5,(s.lat-y)*60)<2){S.cgone[s.id]=M.dayStart();S.dload['c'+s.id+'|'+M.dayStart()]='error';S.cfail[s.id]='test';delete S.cev[s.id];delete S.cser[s.id]}}", list(SPOT))
                for z, c in ((11.3, (-73.98, 40.62)), (11.3, (-74.02, 40.64)), (12.2, (-74.03, 40.645)), (13, (-74.03, 40.645)), (14, (-74.03, 40.645))):
                    await jump(pg, (-73.7, 40.8), z, 800); await jump(pg, c, z, 3500); await pg.evaluate(WATER + ';0'); rows = await pg.evaluate(LOOK, 'std' if base == 'standard' else 'chart')
                    near = [r for r in rows if abs(r['at'][0] - SPOT[0]) < .012 and abs(r['at'][1] - SPOT[1]) < .012]; print(when, '|', base, z, c, '| on land:', [r for r in rows if not r['wet']], '| beside it:', [(r['id'], r['wet'], r['at']) for r in near], flush=True)
                    if when != 'as it is' and z in (13, 14):
                        d = base64.b64encode(await pg.screenshot(type='jpeg', quality=70)).decode(); print(f'P|START {base}-{z}')
                        for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.05)
        await b.close()
asyncio.run(main())
