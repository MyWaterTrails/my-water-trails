"""Look only: the built page with NOAA's live answers, water temperature at all 80 places and 12 other waters, beside NOAA's own reading for the sensor the rule gives. python temp_live.py <folder of the built app>"""
import asyncio, json, pathlib, re, sys, urllib.request
from playwright.async_api import async_playwright
APP = pathlib.Path(sys.argv[1]).resolve(); PL = json.loads((APP / 'src/data/places.json').read_text())
W = [('Fort Pond Bay', 41.05, -71.96), ('Lake Montauk', 41.066, -71.92), ('Ditch Plains', 41.035, -71.917), ('Off Montauk Point', 41.071, -71.834), ('Montauk Point, ocean side', 41.06, -71.86), ('Off Montauk village', 41.02, -71.95), ('Napeague Bay', 41.03, -72.04), ('Sandy Hook Bay', 40.47, -74.03), ('Middle of Jamaica Bay', 40.63, -73.86), ('Rockaway Inlet', 40.573, -73.885), ('Off Rockaway Beach', 40.57, -73.82), ('Off Shinnecock', 40.8, -72.45)]
def noaa(i):
    for k in range(4):
        try:
            j = json.load(urllib.request.urlopen(f'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=water_temperature&units=english&time_zone=gmt&format=json&range=8&station={i}', timeout=40)); return {x['t']: x['v'] for x in j.get('data', [])} or j
        except Exception as e: err = str(e)
    return {'error': err}
LOOK = "()=>({t:[...document.querySelectorAll('.sec>div')].at(-1).innerText.replace(/\\s+/g,' '),src:(document.querySelector('.srclist')?.textContent.match(/Water temperature: NOAA .*?\\((\\d+)\\)/)||[])[1]||null,h:document.querySelector('#exp h1')?.textContent})"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await pg.route('https://cdn.jsdelivr.net/**', lambda r: r.abort())
        async def calm(r):  # NOAA turns away a runner that asks for hundreds of predictions in a minute, as this walk over 92 places would: only the lists and the temperatures go through
            u = r.request.url; await (r.continue_() if 'stations.json' in u or 'product=water_temperature' in u else r.abort())
        await pg.route('https://api.tidesandcurrents.noaa.gov/**', calm)
        await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){};window.__mwtPlace='pier-4-beach'"); await pg.goto((APP / 'index.html').as_uri() + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.wst!=null&&window.__mwt.S.cst", timeout=90000)
        print('sensors in the app:', await pg.evaluate("JSON.stringify(window.__mwt.S.wst.map(s=>[s.id,s.name]))")); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(3000); rows = []
        for q in [dict(kind='place', id=x['id'], name=x['name'], lat=x['lat'], lon=x['lon'], g=x['waterway']) for x in PL] + [dict(kind='water', id='w%d' % i, name=n, lat=a, lon=o, g='other') for i, (n, a, o) in enumerate(W)]:
            await pg.evaluate("q=>window.__mwt.set({focus:{sub:'',...q}})", q); r = None
            for _ in range(25):
                await pg.wait_for_timeout(300); r = await pg.evaluate(LOOK)
                if r['h'] == q['name'] and 'Loading' not in r['t']: break
            rows.append((q, r))
        S = await pg.evaluate("JSON.parse(JSON.stringify(window.__mwt.S.wtemp))"); ids = sorted({r['src'] for _, r in rows if r['src']} | set(S)); N = {i: noaa(i) for i in ids}; bad = 0; count = {}
        for i in ids:
            r = S.get(i); t = r and __import__('time').strftime('%Y-%m-%d %H:%M', __import__('time').gmtime(r['t'] / 1000)); print('SENSOR', i, 'app', r and (r['f'], t), 'NOAA at that minute', N[i].get(t) if t else list(N[i].items())[-2:]); bad += bool(r) and str(r['f']) != str(float(N[i].get(t) or 'nan'))
        for q, r in rows:
            k = r['src'] or re.sub('Water temp ', '', r['t']); count[k] = count.get(k, 0) + (q['kind'] == 'place')
            if 'Jamaica' in q['g'] and r['src']: bad += 1; print('WRONG WATER', q['name'], r)
            if q['kind'] == 'water' or 'Loading' in r['t'] or r['h'] != q['name']: print('AT', q['name'], r['t'], r['src'], '' if r['h'] == q['name'] else 'heading ' + str(r['h']))
        print('80 PLACES', count, 'differences from NOAA or wrong water:', bad)
        await pg.evaluate("window.__mwt.set({focus:null})"); await b.close()
async def normal(root):
    """The page as anyone opens it, everything live: how long until the water temperature shows at three places, each in a new browser."""
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for id in ('pier-4-beach', 'fort-totten-kayak-launch', 'canarsie-pier-kayak-launch'):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); no = []; pg.on('response', lambda r: no.append(r.status) if 'noaa.gov' in r.url and r.status >= 400 else None)
            await pg.route('https://cdn.jsdelivr.net/**', lambda r: r.abort()); await pg.add_init_script(f"try{{localStorage.setItem('mwt14-intro','1')}}catch(e){{}};window.__mwtPlace='{id}'"); await pg.goto((pathlib.Path(root).resolve() / 'index.html').as_uri() + '#explore'); await pg.wait_for_function('window.__mwt', timeout=60000); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); t0 = asyncio.get_event_loop().time(); r = None
            while asyncio.get_event_loop().time() - t0 < 80:
                await pg.wait_for_timeout(500); r = await pg.evaluate(LOOK) if await pg.query_selector('.sec') else None
                if r and re.search('°F|No station', r['t']): break
            print('NORMAL', root, id, round(asyncio.get_event_loop().time() - t0, 1), 's', r and r['t'], 'NOAA refusals', len(no), flush=True); await ctx.close(); await asyncio.sleep(45)
        await b.close()
async def both():
    await normal(sys.argv[1]); await normal(sys.argv[2]); await main()
asyncio.run(both())
