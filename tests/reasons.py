"""Look only: at every launch and Shore Stop, and at some waters, what the app says where it has no waves or no tide, the line for a modeled speed, and whose marine forecast it shows. Usage: reasons.py <part> <parts>"""
import asyncio, sys
from playwright.async_api import async_playwright
ARGV, sys.argv = sys.argv, sys.argv[:1]
from live import open_app
WATERS = [('Fort Pond Bay', 41.0505, -71.962), ('Off Gin Beach', 41.085, -71.905), ('Lake Montauk', 41.066, -71.920), ('Ditch Plains, ocean', 41.035, -71.917), ('South of Montauk', 41.015, -71.95), ('East of the Point', 41.071, -71.834), ('Block Island Sound', 41.140, -71.800), ('Jamaica Bay, middle', 40.615, -73.84), ('Central Park Reservoir', 40.7857, -73.9625), ('Meadow Lake', 40.7365, -73.8395), ('Stamford', 41.02, -73.54), ('Shinnecock, ocean', 40.82, -72.48)]
TXT = "(q)=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()"
async def main():
    part, parts = int(ARGV[1]), int(ARGV[2])
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await open_app(pg, place=False); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.tst", timeout=90000)
        ids = await pg.evaluate("window.__mwt.placeIds()"); todo = (ids + [{'kind': 'water', 'id': 'w' + n, 'name': n, 'sub': '', 'lat': a, 'lon': o} for n, a, o in WATERS])[part::parts]
        for i in todo:
            await pg.evaluate("i=>{const M=window.__mwt;if(typeof i==='string')M.pick(i);else M.set({focus:i});M.set({sheet:'expanded',day:0,t:null})}", i)
            for _ in range(24):
                await pg.wait_for_timeout(700); s, t, c = [await pg.evaluate(TXT, q) for q in ('#g-swell', '#p-tide', '#cur-modeled')]
                if 'Loading' not in s + t + c: break
            why = await pg.evaluate("[...document.querySelectorAll('#g-swell .none,#p-tide .none')].map(e=>(e.closest('#p-tide')?'TIDE ':'WAVES ')+e.innerText.replace(/\\s+/g,' ').trim()).join(' ¶ ')")
            await pg.evaluate("location.hash='#notifications-marine'"); await pg.wait_for_timeout(3500); m = await pg.evaluate("(document.querySelector('#screen').innerText.replace(/\\s+/g,' ').match(/(Marine forecast( ·| No| Marine).{0,190})/)||['NOTHING'])[0]"); await pg.evaluate("location.hash='#explore'"); await pg.wait_for_timeout(500)
            print(f"{i if isinstance(i, str) else i['name']} | {why or 'waves and tide shown'} | {c or '-'} | {m}", flush=True)
        print('page errors', errs); await b.close()
asyncio.run(main())
