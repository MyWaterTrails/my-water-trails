"""Montauk (owner, Dec 29: "Add these"): NOAA's 9 current and 3 tide stations within 10 miles are in, every arrow stands on water by its own station and says
what NOAA says, and nothing measured or forecast for New York is shown there as if it were local.
Real street map, live NOAA and NWS. Usage: python3 tests/montauk.py   (needs network)"""
import asyncio, os, re, sys, time
from playwright.async_api import async_playwright
from live import open_app, serve_chart
from station_check import READ
from day_arrows import published, judge, SET
from same_water import MOVE
from water import WATER
CUR = {'ACT2396': False, 'ACT2401': True, 'ACT2406': True, 'ACT2421': True, 'ACT2426': True, 'ACT2451': True, 'ACT2456': True, 'ACT2466': True, 'ACT2471': True, 'ACT2476': True, 'ACT2481': False}  # False: just outside
TIDE = {'8510560', '8510448', '8510502'}
SPOTS = {'Fort Pond Bay': (-71.968, 41.058, 12.6), 'Lake Montauk': (-71.922, 41.065, 13), 'Off Montauk Point': (-71.832, 41.076, 12.6), 'The ocean side': (-71.93, 41.015, 12.6), 'Halfway, off Shinnecock': (-72.45, 40.80, 12)}
NY = r'Battery|harbor entrance|44065|New York Harbor|Robbins Reef|LaGuardia|JFK|Kings Point|Sandy Hook|Outside the harbor|Brooklyn'
OUT = os.environ.get('MWT_PICTURES')
async def main():
    bad = []
    def ok(name, good, detail=''): print('PASS' if good else 'FAIL', name, f'[{detail}]' if detail != '' else '', flush=True); bad.extend([] if good else [name])
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        # a phone that was here last week holds the lists without Montauk
        await pg.add_init_script("for(const k of ['mwt14-cst4','mwt14-cst5','mwt14-tst2','mwt14-obs2'])try{localStorage.setItem(k,JSON.stringify({at:Date.now()-6e8,d:[],types:{}}))}catch(e){}")
        if os.environ.get('MWT_CHART_FILE'): await serve_chart(pg)
        await open_app(pg, place=False); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.tst&&window.__mwt.S.cst.length>40", timeout=90000)
        cst, tst = await pg.evaluate("window.__mwt.S.cst"), await pg.evaluate("window.__mwt.S.tst"); far = [s for s in cst if s['lon'] > -72.9]
        ok("all 9 current stations are in, on a phone that had the old list too", {s['id'] for s in far} == {k for k, v in CUR.items() if v}, len(far)); ok('and the 3 tide stations', {s['id'] for s in tst if s['lon'] > -72.9} == TIDE); ok("New York's 140 are still there", len(cst) - len(far) == 140, len(cst) - len(far))
        async def go(c, z, below):
            """Moves the map as a finger would, and again when the app was still settling and moved it back."""
            for _ in range(4):
                await pg.evaluate(MOVE.replace('bottom:380', f'bottom:{below}'), [c, z]); await pg.wait_for_timeout(2500)
                if await pg.evaluate("([x,y])=>{const c=window.__mwt.getMap().getCenter();return Math.abs(c.lng-x)<.03&&Math.abs(c.lat-y)<.06}", c): return
        await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(4000); n = 0
        for s in far:
            await go([s['lon'], s['lat']], 12.4, 150); row = {}
            for _ in range(12):
                await pg.wait_for_timeout(2000); row = {r['id']: r for r in await pg.evaluate(READ)}
                if s['id'] in row: break
            r = row.get(s['id']); await pg.evaluate(WATER); wet = r and await pg.evaluate("(id)=>{const m=window.__mwt.getMap(),b=m.getContainer().getBoundingClientRect(),r=document.querySelector(`.mk.cur[data-id=\"${id}\"] .arw`).getBoundingClientRect();return window.__wet.std(r.x+r.width/2-b.x,r.y+r.height/2-b.y)}", s['id'])
            say = []
            for day in (0, 3):
                t0 = await pg.evaluate("d=>window.__mwt.dayStart(d)", day); pub = published(s, t0, 1)
                if not pub: say.append('NOAA gave no answer'); continue
                for h in (1, 4, 7, 10, 13, 16, 19, 22):
                    await pg.evaluate(SET, [day, int(t0 + h * 3600000)]); await pg.wait_for_timeout(300); v = None
                    for _ in range(15):
                        v = judge(s, {x['id']: x for x in await pg.evaluate(READ)}.get(s['id']), pub, int(t0 + h * 3600000))
                        if v in (None, 'skip'): break
                        await pg.wait_for_timeout(1000)
                    if v != 'skip': n += 1
                    if v and v != 'skip': say.append(f'day {day}, {h}:00: {v}')
            await pg.evaluate("window.__mwt.set({t:null,day:0,exact:false})")
            ok(f"{s['name']}: on the water, {r and r['movedM']} m from NOAA's point, and says what NOAA says", bool(r) and wet and r['movedM'] <= 60 and not say, say)
        print(n, 'speeds and directions compared with NOAA')
        TXT = "(q)=>(document.querySelector(q)||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()"
        for name, (lon, lat, z) in SPOTS.items():
            await pg.evaluate("location.hash='explore';window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(1500); await go([lon, lat], z, 380); await pg.wait_for_timeout(9000)
            tiles = await pg.evaluate(TXT, '#sheet'); print('SHEET', name, '|', tiles)
            if OUT: await pg.screenshot(path=f"{OUT}/{name.split()[0].lower().strip(',')}-sheet.png")
            await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(9000); full = await pg.evaluate("document.querySelector('#exp').textContent.replace(/\\s+/g,' ')"); print('FULL', name, '|', full[:6000])
            hit = re.findall(NY, full); ok(f"{name}: nothing from New York in the full sheet", not hit, hit)
            tide = re.search(r'Tide station: NOAA ([^(]*)\((85\d+)\)', full); near = name.startswith('Halfway') or 'ocean' in name or 'Point' in name  # no NOAA tide station within 4 miles over the water
            ok(f"{name}: the tide is Montauk's own, or none" if not near else f'{name}: no tide from a station that far away', (tide and tide[2] in TIDE) if not near else not tide, tide and tide[0])
        await pg.evaluate("location.hash='notifications-marine'"); await pg.wait_for_timeout(5000); print('MARINE NOTICES |', await pg.evaluate(TXT, '#screen'))
        ok('no page errors', not errs, errs); await b.close()
    print(len(bad), 'failed', bad); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
