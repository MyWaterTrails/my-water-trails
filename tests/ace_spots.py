"""Look only: what the app shows at Montauk's waters, beside what NOAA and NWS say when asked directly. Usage: ace_spots.py <part> <parts>"""
import asyncio, json, re, sys, time, urllib.request, datetime as dt
from playwright.async_api import async_playwright
from live import open_app
SPOTS = [('Fort Pond Bay', 41.0505, -71.962), ('Off Gin Beach, north shore', 41.085, -71.905), ('Lake Montauk', 41.066, -71.920), ('Lake Montauk, south end', 41.055, -71.915), ('Napeague Bay', 41.030, -72.040), ('Off Montauk Point', 41.075, -71.850), ('Ace: south of Montauk', 41.015, -71.95), ('Ace: 1.2 miles east of the Point', 41.071, -71.834), ('Ace: 1 mile northeast of the Point', 41.0813, -71.8433),
         ('Ditch Plains, ocean', 41.035, -71.917), ('Off Montauk village, ocean', 41.020, -71.950), ('Napeague, ocean', 40.985, -72.060), ('Block Island Sound', 41.140, -71.800), ('Shinnecock, ocean', 40.82, -72.48), ('Three Mile Harbor', 41.020, -72.185),
         ('Great South Bay', 40.665, -73.25), ('Fire Island Inlet', 40.628, -73.30), ('Off Long Beach, ocean', 40.565, -73.65), ('Jamaica Bay, middle', 40.615, -73.84), ('Off Rockaway Beach, ocean', 40.57, -73.82), ('Stamford', 41.02, -73.54)]
NY = r'Battery|harbor entrance|44065|New York Harbor|Robbins Reef|LaGuardia|JFK|Kings Point|Sandy Hook|Outside the harbor|Brooklyn|Upper New York Bay|Narrows|Ambrose'
TXT = "(q)=>[...document.querySelectorAll(q)].map(e=>e.innerText||e.textContent).join(' ').replace(/\\s+/g,' ').trim()"
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'MyWaterTrails tests', 'Accept': 'application/geo+json, application/json'}), timeout=30))
        except Exception as e: err = e; time.sleep(2 + 2 * i)
    return {'err': str(err)}
def at_hour(layer, t):
    for v in (layer or {}).get('values') or []:
        a, d = v['validTime'].split('/'); a = dt.datetime.fromisoformat(a); m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?', d); h = int(m[1] or 0) * 24 + int(m[2] or 0)
        if a <= t < a + dt.timedelta(hours=max(1, h)): return v['value']
def direct(la, lo, now):
    p = get(f'https://api.weather.gov/points/{la:.4f},{lo:.4f}').get('properties') or {}; g = (get(p['forecastGridData']).get('properties') if p.get('forecastGridData') else None) or {}
    h = now.replace(minute=0, second=0, microsecond=0); w = at_hour(g.get('windSpeed'), h); t = at_hour(g.get('temperature'), h); last = lambda k: max([dt.datetime.fromisoformat(v['validTime'].split('/')[0]) for v in (g.get(k) or {}).get('values') or []] or [h])
    z = (get(f'https://api.weather.gov/zones?type=coastal&point={la:.4f},{lo:.4f}').get('features') or [{}])[0].get('properties', {})
    return {'cell': f"{p.get('gridId')} {p.get('gridX')},{p.get('gridY')}", 'wind kt': w and round(w / 1.852), 'from': at_hour(g.get('windDirection'), h), 'temp F': None if t is None else round(t * 1.8 + 32), 'rain amounts end, hours ahead': round((last('quantitativePrecipitation') - h).total_seconds() / 3600), 'rain chance ends': round((last('probabilityOfPrecipitation') - h).total_seconds() / 3600), 'gusts end': round((last('windGust') - h).total_seconds() / 3600), 'zone': (z.get('id'), z.get('name'))}
async def main():
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await open_app(pg, place=False); await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.tst", timeout=90000)
        if part == 0:
            wt = get('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=water_temperature&station=8510560&date=latest&units=english&time_zone=gmt&format=json'); print('NOAA water temperature at Montauk:', wt.get('data') or wt); wt = get('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=water_temperature&station=8518750&date=latest&units=english&time_zone=gmt&format=json'); print('and at The Battery:', wt.get('data') or wt)
        for name, la, lo in SPOTS[part::parts]:
            await pg.evaluate("p=>window.__mwt.set({sheet:'expanded',day:0,t:null,tideView:'charts',focus:p})", {'kind': 'water', 'id': f'w{la}{lo}', 'name': name, 'sub': '', 'lat': la, 'lon': lo})
            for _ in range(20):
                await pg.wait_for_timeout(1500); a = await pg.evaluate(TXT, '#readings'); full = await pg.evaluate("document.querySelector('#exp').textContent.replace(/\\s+/g,' ')")
                if 'Loading' not in a and 'Loading' not in full: break
            src = await pg.evaluate("[...document.querySelectorAll('#srcacc .srclist li')].map(e=>e.textContent).join(' ¶ ')"); now = dt.datetime.now(dt.timezone.utc); d = await asyncio.to_thread(direct, la, lo, now)
            print(f'\n## {name}\n  tiles: {a}\n  small: ' + await pg.evaluate(TXT, '.sec') + '\n  swell: ' + (await pg.evaluate(TXT, '#g-swell .swsub, #g-swell .swm, #g-swell .swbuoy, #g-swell .note'))[:700] + f'\n  NWS says: {d}\n  sources: ' + ' ¶ '.join(x[:210] for x in src.split(' ¶ ')[:12]))
            m = re.search(r'from the nearest|Tide station:[^¶]*\((\w+)\)', src); print('  New York words in the sheet:', sorted(set(re.findall(NY, full))), '| still loading:', 'Loading' in full)
            await pg.evaluate("window.__mwt.set({tideView:'list'})"); await pg.wait_for_timeout(1500); print('  list:', (await pg.evaluate(TXT, '#g-tidal'))[:260]); 
            await pg.evaluate("window.__mwt.set({day:4,atmoTab:'precip'})"); await pg.wait_for_timeout(1500); print('  rain, 4 days on:', (await pg.evaluate(TXT, '#g-weather'))[52:330], '| bars', await pg.evaluate("document.querySelectorAll('#ch-rain .bar,#ch-rain rect').length"), flush=True)
        print('page errors', errs); await b.close()
asyncio.run(main())
