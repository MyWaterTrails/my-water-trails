"""Look only: one trip over the live map, Bear Mountain to Montauk and back, with what the page says at each stop, and whether anything of the place before
stays. Measured wind is compared with the station's own answer from NOAA. Usage: python3 tests/trip.py   (needs network)"""
import asyncio, json, math, os, re, sys, urllib.request
from playwright.async_api import async_playwright
from live import open_app
STOPS = [('Bear Mountain', -73.985, 41.318), ('Haverstraw', -73.945, 41.19), ('Brooklyn', -73.9977, 40.7062), ('The Battery', -74.020, 40.697), ('Jamaica Bay', -73.835, 40.617), ('Montauk', -71.935, 41.078)]
TRIP = STOPS + STOPS[-2::-1]
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z,duration:300,essential:true,padding:{top:0,left:0,right:0,bottom:380}},{originalEvent:{}})})"
READ = """()=>{const t=(s)=>(document.querySelector(s)||{textContent:''}).textContent.replace(/\\s+/g,' ').trim(),S=window.__mwt.S;
  const li=[...document.querySelectorAll('#exp li, #sheet li')].map(e=>e.textContent.replace(/\\s+/g,' ').trim());
  return {title:t('#loc-name'),h1:t('#exp h1, .x-head h1'),tiles:['current','wind','tide','weather'].map(k=>t('#readings [data-go='+k+']')),wline:t('.wline'),li:[...new Set(li)],measured:S.measured&&{wind:Object.fromEntries(Object.entries(S.measured.wind).map(([k,v])=>[k,{ok:v.ok,latest:v.rec&&v.rec.latest}])),temp:Object.fromEntries(Object.entries(S.measured.temp).map(([k,v])=>[k,v.ok]))},errors:document.body.innerText.match(/NaN|undefined/g)}}"""
def noaa(station, t):
    try:
        u = f'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind&station={station}&date=today&units=english&time_zone=gmt&format=json&application=MyWaterTrails'
        for r in json.load(urllib.request.urlopen(u, timeout=30)).get('data', []):
            if r['t'] == t: return float(r['s']), r['d']
    except Exception as e: return str(e)
    return 'no such time'
async def main():
    import datetime as dt
    out, bad = [], 0
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); await open_app(pg, place=False)
        await pg.wait_for_function("window.__mwt.S.cst&&window.__mwt.S.cst.length>40", timeout=90000)
        before = None
        for name, x, y in TRIP:
            await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.evaluate(MOVE, [[x, y], 12.6]); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(700)
            early = await pg.evaluate(READ); await pg.wait_for_timeout(14000); r = await pg.evaluate(READ)
            pick = lambda v: [s for s in v['li'] if re.search(r'Wind before now|high and low|Tide Height:|[Cc]urrent.*NOAA|Water temp|Swell|Waves|wave|Blend|rain', s)]
            far = [s for s in r['li'] for d in re.findall(r'(?:Wind before now|high and low).*?([\d.]+) nmi', s) if float(d) > 15]
            wind = next((s for s in r['li'] if s.startswith('Wind before now')), None); cmp = None
            m = wind and re.search(r'NOAA (.+?), ([\d.]+) nmi', wind)
            for k, v in (r['measured'] or {}).get('wind', {}).items():
                if m and v['latest'] and k.isdigit() and {'8518750': 'The Battery', '8530973': 'Robbins Reef', '8531680': 'Sandy Hook', '8516945': 'Kings Point'}[k] == m[1]:
                    t = dt.datetime.fromtimestamp(v['latest']['t'] / 1000, dt.timezone.utc).strftime('%Y-%m-%d %H:%M'); cmp = [m[1], t, 'app', v['latest'].get('kt'), v['latest'].get('dir'), 'NOAA', noaa(k, t)]
            bad += bool(far or r['errors'])
            print('\n==', name, '\n title:', r['title'], '|', r['h1'], '\n tiles:', r['tiles'], '\n wind line:', r['wline'], '\n at once, while it loads:', early['title'], '|', early['wline'], '|', next((s for s in early['li'] if s.startswith('Wind before now')), 'no measured wind named')[:160])
            print(' compared with NOAA:', cmp, '| over 15 nmi:', far, '| broken words:', r['errors'])
            for s in pick(r): print('   -', s[:330])
            before = name
        print('\npage errors:', errs); await b.close()
    print(bad, 'stops with a fault'); return 0
if __name__ == '__main__': sys.exit(asyncio.run(main()))
