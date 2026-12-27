"""Can a browser read NOAA's own speed and direction (vel_type speed_dir), and which way of asking gets it?
Asks from inside the built app's page and prints what came back.
Usage: python3 tests/noaa_direction_test.py   (needs network)"""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright

ASK = """async(o)=>{const u='https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'+new URLSearchParams(o),t0=Date.now();
  try{const r=await fetch(u),h=[...r.headers].filter(([k])=>/cache|age|etag|expires|modified/i.test(k)),cp=(await r.json()).current_predictions?.cp||[];return {status:r.status,ms:Date.now()-t0,rows:cp.length,keys:Object.keys(cp[0]||{}).join(),first:JSON.stringify(cp[0]),h}}catch(e){return {error:String(e),ms:Date.now()-t0}}}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(); await pg.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await pg.wait_for_timeout(9000)
        sts = [s for s in await pg.evaluate("window.__mwt.S.cst||[]") if s['type'] == 'H'][:8]
        d = await pg.evaluate("new Date().toISOString().slice(0,10).replace(/-/g,'')")
        base = lambda s: {'product': 'currents_predictions', 'station': s['id'], 'bin': str(s['bin']), 'begin_date': d, 'range': '60', 'interval': '6', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
        A, V = {'application': 'MyWaterTrails'}, {'vel_type': 'speed_dir'}
        ways = [('direction first, with application', [{**A, **V}, A, {**A, **V}]), ('direction first, no application', [V, {}, V]), ('series first, no application', [{}, V]), ('series first, with application, then direction without it', [A, V]),
                ('direction with application, range 61', [{**A}, {**A, **V, 'range': '61'}]), ('direction with vel_type first', [{**A}, 'front']), ('direction, other application name', [A, {**V, 'application': 'MyWaterTrails.direction'}]), ('default then direction, with application', [{**A, 'vel_type': 'default'}, {**A, **V}])]
        for s, (name, asks) in zip(sts, ways):
            print(f"{name}: {s['id']}")
            for x in asks:
                q = {**V, **A, **base(s)} if x == 'front' else {**base(s), **x}
                print('   ', {k: v for k, v in q.items() if k in ('application', 'vel_type', 'range')}, '->', await pg.evaluate(ASK, q))
        await b.close()

asyncio.run(main())
