"""Do NOAA's own directions reach the live app? Opens the built app in a browser with the real NOAA service, waits for the
stations in view, and counts the main (harmonic) stations whose series carries NOAA's own speed and direction (vel_type speed_dir).
First it asks NOAA for both kinds with the same length, the way that went wrong on Dec 27, and prints what came back.
Usage: python3 tests/noaa_direction_test.py   (needs network)"""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright

ASK = """async(o)=>{const r=await fetch('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'+new URLSearchParams(o)),cp=(await r.json()).current_predictions?.cp||[];return Object.keys(cp[0]||{}).join()}"""
ROWS = """()=>{const M=window.__mwt,S=M.S;return (S.cst||[]).filter(s=>s.type==='H'&&(S.cser[s.id]||[]).length).map(s=>[s.name,S.cser[s.id].length,S.cser[s.id].filter(e=>e.sp!=null).length])}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(viewport={'width': 900, 'height': 900}); await pg.goto(pathlib.Path('index.html').resolve().as_uri() + '#explore'); await pg.wait_for_timeout(12000)
        for x in range(4): await pg.evaluate("(x)=>window.__mwt.getMap().jumpTo({center:[-73.97+x*0.02,40.72],zoom:10})", x); await pg.wait_for_timeout(8000)
        d = await pg.evaluate("new Date().toISOString().slice(0,10).replace(/-/g,'')"); q = {'product': 'currents_predictions', 'station': 'NYH1919', 'bin': '1', 'begin_date': d, 'range': '71', 'interval': '6', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
        q['bin'] = str(await pg.evaluate("(window.__mwt.S.cst.find(s=>s.id==='NYH1919')||{bin:1}).bin"))
        print('same length, flood and ebb first:', await pg.evaluate(ASK, q)); print('same length, then speed_dir:     ', await pg.evaluate(ASK, {**q, 'vel_type': 'speed_dir'}))
        rows = await pg.evaluate(ROWS); await b.close()
    bad = [r for r in rows if r[2] < 0.95 * r[1]]
    print(f'{len(rows)} main stations loaded, {len(rows) - len(bad)} with NOAA\'s own direction'); [print('  WITHOUT', r) for r in bad]
    sys.exit(1 if bad or len(rows) < 15 else 0)

asyncio.run(main())
