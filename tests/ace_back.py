"""Look only: from Montauk back to New York with NOAA and NWS answering as usual, slowly, or not at all. Every look at the sheet is checked for anything of
Montauk's, and in the end it is compared with the same place in an app that was never at Montauk. Usage: ace_back.py usual|slow|fail 0|1"""
import asyncio, re, sys, time
from playwright.async_api import async_playwright
from live import open_app
HOW = sys.argv[1]
MTK = r'Montauk|Fort Pond|Shagwong|Block Island|85105\d\d|8510448|ACT24\d\d|Napeague'
TO = ['return', 'pier-4-beach', 'pier-40-public-access-dock', 'muscota-marsh-dock', 'canarsie-pier-kayak-launch', 'rockaway-point-kayak-launch', 'fort-totten-kayak-launch', 'conference-house-park-kayak-launch'][int(sys.argv[2])::2]
TXT = "(q)=>[...document.querySelectorAll(q)].map(e=>e.textContent).join(' ').replace(/\\s+/g,' ').trim()"
STATE = "()=>{const S=window.__mwt.S,p=S.focus||S.view||S.ref,t=q=>[...document.querySelectorAll(q)].map(e=>e.textContent).join(' ').replace(/\\s+/g,' ').trim();return {p:p.name,at:[p.lat,p.lon],away:!!(S.focus||S.view),tiles:t('#readings'),head:t('#loc-name'),full:t('#exp'),sec:t('.sec'),src:t('#srcacc .srclist'),map:S.windObs&&S.windObs.name}}"
async def page(b, how):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); st = {'on': False}
    async def h(route):
        if st['on'] and how == 'fail': return await route.abort()
        if st['on'] and how == 'slow': await asyncio.sleep(7)
        try: await route.continue_()
        except Exception: pass
    for u in ('https://api.tidesandcurrents.noaa.gov/**', 'https://api.weather.gov/**', 'https://marine-api.open-meteo.com/**', 'https://data.neracoos.org/**'): await pg.route(u, h)
    await open_app(pg, place=False); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.tst", timeout=90000); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(5000); return pg, st
MT = {'kind': 'water', 'id': 'wmt', 'name': 'Fort Pond Bay', 'sub': 'Montauk', 'lat': 41.0505, 'lon': -71.962}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); pg, st = await page(b, HOW); ref, _ = await page(b, 'usual')
        for to in TO:
            st['on'] = False; await pg.evaluate("p=>window.__mwt.set({focus:p,sheet:'expanded',t:null,day:0})", MT)
            for _ in range(16):
                await pg.wait_for_timeout(1500); s = await pg.evaluate(STATE)
                if 'Loading' not in s['tiles'] and 'Loading' not in s['full']: break
            m = s; st['on'] = True
            go = "document.querySelector('#x-ret').click()" if to == 'return' else f"window.__mwt.pick({to!r})"
            await pg.evaluate(go); t0 = time.time(); bad = []; seen = []
            for w in (0.15, 0.4, 1, 2, 4, 8, 14):
                await pg.wait_for_timeout(max(0, int((w - (time.time() - t0)) * 1000))); s = await pg.evaluate(STATE); hit = sorted(set(re.findall(MTK, s['head'] + s['tiles'] + s['full']))); seen.append((w, s['tiles'][:150]))
                if hit: bad.append((w, hit))
            await pg.wait_for_timeout(14000 if HOW == 'slow' else 3000); s = await pg.evaluate(STATE)
            await ref.evaluate("window.__mwt.set({focus:null,view:null})" if to == 'return' else go); await ref.wait_for_timeout(9000); r = await ref.evaluate(STATE)
            tiles = lambda x: re.sub(r'\s+', ' ', x['tiles'])
            print(f"\n## {to} ({s['p']}) {HOW}: Montauk words {bad or 'none'} | at Montauk: {tiles(m)}\n   first looks: {seen[:4]}\n   in the end : {tiles(s)} | {s['sec'][-70:]}\n   never away : {tiles(r)} | {r['sec'][-70:]}\n   same tiles {tiles(s) == tiles(r)}, same small row {s['sec'] == r['sec']}, same sources {s['src'] == r['src']}, wind measured at {s['map']} / {r['map']}", flush=True)
            if s['src'] != r['src']: a, c = s['src'].split('. '), r['src'].split('. '); print('   sources differ:', [x for x in a if x not in c][:4], '||', [x for x in c if x not in a][:4])
        await b.close()
asyncio.run(main())
