"""How does NOAA answer the app's questions? Every request while the whole harbor loads, with its times, and then the same kind of question
asked a few or many at a time. Usage: python3 tests/noaa_timing.py page.html (needs network)"""
import asyncio, pathlib, statistics as st, sys, time
from urllib.parse import parse_qs, urlparse
from playwright.async_api import async_playwright

ASK = """async([ids,lanes,day])=>{const out=[],q=ids.slice(),t0=performance.now();await Promise.all(Array.from({length:lanes},async()=>{while(q.length){const [id,bin,range]=q.shift(),a=performance.now();let ok=0;try{const r=await fetch('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?'+new URLSearchParams({units:'english',time_zone:'gmt',format:'json',application:'MyWaterTrails',product:'currents_predictions',station:id,begin_date:day,range,interval:'MAX_SLACK',...(bin!=null?{bin}:{})}));const j=await r.json();ok=r.ok&&!!(j.current_predictions&&j.current_predictions.cp.length)?1:0}catch(e){ok=-1}out.push([Math.round(performance.now()-a),ok])}}));return [Math.round(performance.now()-t0),out]}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); t0, rows = time.time(), []
        def done(r):
            if 'datagetter' not in r.url: return
            t = r.timing; q = {k: v[0] for k, v in parse_qs(urlparse(r.url).query).items()}; rows.append((t['startTime'] / 1000 - t0, t['requestStart'], t['responseStart'], t['responseEnd'], q.get('station'), q.get('product'), q.get('interval'), q.get('range'), q.get('vel_type', '')))
        pg.on('requestfinished', done); bad = []; pg.on('requestfailed', lambda r: bad.append(r.url[-120:] + ' ' + str(r.failure)) if 'datagetter' in r.url else None)
        await pg.goto(pathlib.Path(sys.argv[1]).resolve().as_uri() + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().loaded()", timeout=60000)
        await pg.evaluate("(c)=>{window.__mwt.set({sheet:'map'});window.__mwt.getMap().jumpTo({center:c,zoom:9.9,padding:{top:0,bottom:0,left:0,right:0}})}", [-73.93, 40.72]); await pg.wait_for_timeout(40000)
        for r in sorted(rows): print('%6.2f s  sent +%5.0f  first byte +%5.0f  end +%5.0f ms  %s' % (*r[:4], ' '.join(str(x) for x in r[4:])))
        print(len(rows), 'requests,', len(bad), 'failed', bad[:5]); w = [r[2] - r[1] for r in rows if r[1] >= 0]; print('NOAA took', st.median(w), 'ms in the middle,', max(w), 'at most')
        ids = await pg.evaluate("window.__mwt.S.cst.map(s=>[s.id,s.bin])"); print(len(ids), 'stations')
        for k, lanes in enumerate((4, 8, 16, 32, 4, 8, 16, 32)):
            T, out = await pg.evaluate(ASK, [[[*i, str(101 + k)] for i in ids[:40]], lanes, time.strftime('%Y%m%d', time.gmtime(time.time() + 86400 * 3))]); ms = [q[0] for q in out]
            print(f'{lanes} at a time: 40 answers in {T / 1000:.1f} s, each {st.median(ms):.0f} ms in the middle, {max(ms)} at most, {sum(q[1] != 1 for q in out)} without an answer', flush=True); await pg.wait_for_timeout(3000)
        await b.close()

asyncio.run(main())
