"""What the open sheet says up the river and in the Sound: tide, current, waves, water temperature, marine forecast, weather, notices. Read off the page, then
beside NWS and NOAA. Usage: upriver.py page.html"""
import asyncio, json, pathlib, re, sys, urllib.request
from playwright.async_api import async_playwright
sys.path.insert(0, 'tests')
from live import open_app
P = {'Yonkers': (40.945, -73.905), 'Tappan Zee': (41.08, -73.888), 'Haverstraw Bay': (41.19, -73.93), 'Peekskill Bay': (41.284, -73.95), 'Bear Mountain': (41.32, -73.982), 'West Point': (41.385, -73.952), 'Cornwall Bay': (41.44, -73.985), 'Newburgh': (41.5, -73.997), 'Beacon': (41.53, -73.99), 'Stamford': (41.01, -73.535), 'Greenwich': (41.0, -73.612), 'Rowayton': (41.035, -73.46), 'Oyster Bay': (40.9, -73.51), 'mid Sound': (40.96, -73.58), 'Brooklyn Bridge': (40.7035, -73.998), 'Jamaica Bay': (40.62, -73.84), 'Montauk Harbor': (41.066, -71.92)}
PART = int(sys.argv[2])
def get(u):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'MyWaterTrails tests', 'Accept': 'application/geo+json'}), timeout=40))
    except Exception as e: return {'error': str(e)}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); gate = asyncio.Semaphore(1)
        async def one(n, la, lo):  # a page of its own for each place
            async with gate:
                ctx = await b.new_context(viewport={'width': 393, 'height': 1600}, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: print('PAGE Error', n, e)); await open_app(pg, url=pathlib.Path(sys.argv[1]).resolve().as_uri() + '#explore', place=False)
                await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(1500)
                for _ in range(5):
                    await pg.evaluate("([o,a])=>window.__mwt.getMap().easeTo({center:[o,a],zoom:13,duration:200,padding:{top:0,bottom:0,left:0,right:0}},{originalEvent:{}})", [lo, la]); await pg.wait_for_timeout(5000)
                    if await pg.evaluate("([o,a])=>{const c=window.__mwt.getMap().getCenter();return Math.abs(c.lat-a)<.003&&Math.abs(c.lng-o)<.003}", [lo, la]): break
                await pg.wait_for_timeout(6000); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(15000)
                for _ in range(8):  # NOAA is asked again when it did not answer
                    if not re.search('could not be loaded|Loading', await pg.evaluate("document.querySelector('#sheet').innerText")): break
                    await pg.wait_for_timeout(15000)
                await pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)"); t = await pg.evaluate("(document.querySelector('#sheet')||document.body).innerText"); at = await pg.evaluate("(()=>{const c=window.__mwt.getMap().getCenter();return [c.lat.toFixed(4),c.lng.toFixed(4)]})()")
                t = re.sub(r'\s*\n+\s*', ' / ', t); cut = lambda a, z, k=420: (re.search(a + '.*?(?=' + z + ')', t) or [''])[0][:k]
                print(f"\n===== {n} asked {la},{lo} shown {at}\n  TOP {t[:90]}\n  CURRENT {cut('Current / ', '/ kt', 160)} ... {cut('Now ', 'Modeled speed', 120)}\n  TIDE {cut('Tide Height', '/ ft', 160)}\n  TEMP {cut('Water temp', 'Swell', 90)}\n  WAVES {cut('Swell & Wave', 'Marine Activity', 260)} ... {cut('NWS marine forecast', 'Ocean swell', 200)}\n  NOTICES {cut('Ferries', 'Hide details|Show details', 60)}\n  NEAR {cut('Nearby launches', 'Data, Sources', 140)}", flush=True); await ctx.close()
        await asyncio.gather(*[one(n, *q) for n, q in list(P.items())[PART::4]]); await b.close()
    for n, (la, lo) in list(P.items())[PART::4]:
        j = get(f'https://api.weather.gov/points/{la},{lo}').get('properties', {}); a = get(f'https://api.weather.gov/alerts/active?point={la},{lo}'); print('NWS', n, j.get('forecastZone', '').split('/')[-1], j.get('gridId'), j.get('gridX'), j.get('gridY'), 'alerts:', [f['properties']['event'] for f in a.get('features', [])])
asyncio.run(main())
