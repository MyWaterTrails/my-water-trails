"""NOAA's weak and variable stations: no arrow, and no notice that something failed to load."""
import asyncio, os, subprocess, sys
from playwright.async_api import async_playwright
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8124', '--bind', '127.0.0.1'], cwd=os.environ['CHART'] + '/preview', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); bad = 0
        pg = await (await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')).new_page(); F = []; pg.on('requestfailed', lambda r: F.append((r.failure, r.url[:150])) if 'noaa' in r.url else None); pg.on('response', lambda r: F.append((r.status, r.url[:150])) if 'noaa' in r.url and r.status != 200 else None); await pg.goto('http://127.0.0.1:8124/index.html?sound'); await pg.wait_for_timeout(20000)
        for lat, lon in ((40.845, -73.665), (40.94, -73.715), (40.88, -73.47), (40.955, -73.575)):
            await pg.evaluate("([a,o])=>window.__mwt.getMap().easeTo({center:[o,a],zoom:a>40.95?10.6:13,duration:300},{originalEvent:{}})", [lat, lon]); await pg.wait_for_timeout(35000)
            t = await pg.evaluate("document.body.innerText.split('\\n').filter(x=>/load|No prediction/.test(x)).join(' | ')"); w = await pg.evaluate("(window.__mwt.S.cst||[]).filter(s=>s.type==='W'&&s.lat>40.8).map(s=>s.name+': '+(window.__mwt.S.cfail[s.id]||'not asked'))"); print(lat, lon, '|', t, '|', w); print('  failed:', len(F), F[:4], F[-3:]); F.clear(); bad += any(x in t for x in ('Hempstead', 'Mamaroneck', 'Cold Spring', 'Current d'))
        await b.close(); return bad
bad = asyncio.run(main()); srv.terminate(); print(bad, 'views with a false notice'); sys.exit(bool(bad))
