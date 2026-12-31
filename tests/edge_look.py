"""Look only: arrows near the edge of the picture and on Nautical Chart far out, before and after a small pan. python edge_look.py chart|standard 0/4"""
import asyncio, base64, json, sys
from playwright.async_api import async_playwright
from arrow_land import page, LOOK, READY, chart_on
from water import WATER, jump
CS = [(-73.98, 40.62), (-74.02, 40.64), (-74.12, 40.62), (-73.84, 40.62), (-74.12, 40.78), (-73.98, 40.78), (-73.84, 40.80), (-73.93, 40.70), (-74.06, 40.55), (-73.75, 40.86)]
async def pic(pg, name):
    d = base64.b64encode(await pg.screenshot(type='jpeg', quality=82)).decode(); print(f'P|START {name}')
    for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000], flush=True); await asyncio.sleep(.04)
NEAR = """([style,rows])=>{const m=window.__mwt.getMap(),w=window.__wet;return rows.map(r=>{const e=[...document.querySelectorAll('.mk.cur')].find(k=>(k.dataset.mid||k.getAttribute('aria-label'))===r.id);
  const q=m.project(r.at),g=(s)=>[-4,-2,0,2,4].map(dy=>[-4,-2,0,2,4].map(dx=>w[s](q.x+dx,q.y+dy)?'~':'#').join('')).join('/');return {id:r.id,tier:e?.dataset.tier,wz:e?.dataset.wz,seen:e?.dataset.seen,compact:e?.classList.contains('compact'),px:[q.x.toFixed(1),q.y.toFixed(1)],std:g('std'),chart:g('chart')}})}"""
COST = """()=>{const m=window.__mwt.getMap(),ls=m.getStyle().layers.filter(l=>l.type==='fill'&&/^hc-(pmt-(depth|dredged|unsurv)$|nodepth)/.test(l.id)||l.id.startsWith('hc-')&&l['source-layer']==='water'&&l.type==='fill').map(l=>l.id);if(!ls.length)return 0;const t=performance.now();const n=m.queryRenderedFeatures({layers:ls}).length;return [Math.round(performance.now()-t),n]}"""
async def main():
    base, part = sys.argv[1], sys.argv[2].split('/')
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx, pg = await page(b, True); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        if base == 'chart': await chart_on(pg)
        else: await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_timeout(3000)
        await pg.wait_for_function(READY, timeout=90000); st = 'std' if base == 'standard' else 'chart'; tot = {}
        views = [(z, c) for z in (11.3, 10.4, 12.2) for c in CS][int(part[0])::int(part[1])]
        for z, c in views:
            await jump(pg, c, z, 2500); await pg.evaluate(WATER + ';0'); r0 = await pg.evaluate(LOOK, st); dry0 = [r for r in r0 if not r['wet']]; near0 = await pg.evaluate(NEAR, [st, dry0])
            if (z, c) == (11.3, CS[0]): await pic(pg, 'spot')
            cost = await pg.evaluate(COST) if base == 'chart' else 0
            await pg.evaluate("window.__mwt.getMap().panBy([-70,-50],{duration:300},{originalEvent:{}})"); await pg.wait_for_timeout(3500); r1 = await pg.evaluate(LOOK, st); dry1 = [r for r in r1 if not r['wet']]; near1 = await pg.evaluate(NEAR, [st, dry1])
            a = tot.setdefault(z, [0, 0, 0, 0]); a[0] += len(r0); a[1] += len(dry0); a[2] += len(r1); a[3] += len(dry1)
            at0 = {r['id']: r['at'] for r in r0 if r['id']}; moved = [r['id'] for r in r1 if r['id'] in at0 and max(abs(r['at'][0] - at0[r['id']][0]), abs(r['at'][1] - at0[r['id']][1])) > .0008]
            print(base, z, c, len(r0), 'arrows, chart lookup', cost, '| on land', near0, '| after a pan', near1, '| moved by the pan:', len(moved), flush=True)
        for k, a in tot.items(): print('TOTAL', base, k, 'arrows', a[0], 'on land', a[1], '| after a pan', a[2], 'on land', a[3])
        print('page errors:', errs or 'none'); await b.close()
if __name__ == '__main__': asyncio.run(main())
