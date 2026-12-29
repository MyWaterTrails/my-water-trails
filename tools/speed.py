"""How fast the Nautical Chart opens and moves at 393 px, before and after, on the same test phone: a middling mobile network and a
slowed processor. Three rounds each, in turn; the middle one counts. The chart file comes from disk in both, so only the app and the file differ."""
import asyncio, os, pathlib, statistics, subprocess, urllib.request
from playwright.async_api import async_playwright
subprocess.run('git fetch -q --depth 1 origin import/app && git show FETCH_HEAD:index.html > before.html', shell=True, check=True)
V8 = 'https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-enc-nyc-v8.pmtiles'
FILES = {'before': ('before.html', urllib.request.urlopen(urllib.request.Request(V8, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read()), 'after': ('index.html', pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes())}
IDLE = "()=>new Promise(r=>{const m=window.__mwt.getMap(),t=performance.now(),go=()=>{if(window.__mwt.chartStatus()==='ok'&&m.loaded()&&m.areTilesLoaded()&&!m.isMoving())r(Math.round(performance.now()-t));else if(performance.now()-t>60000)r(60000);else setTimeout(go,30)};setTimeout(go,60)})"
MOVES = {'harbor': (-74.02, 40.69, 12.5), 'George Washington Bridge': (-73.955, 40.85, 13), 'Tappan Zee': (-73.885, 41.07, 13), 'West Point': (-73.955, 41.39, 13.5), 'Stamford': (-73.538, 41.012, 13), 'Greenwich': (-73.612, 40.992, 12.8), 'whole Sound': (-73.575, 40.955, 10.3), 'whole harbor': (-74.0, 40.7, 10.3)}
async def main():
    R = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for k in range(3):
            for ver, (f, data) in FILES.items():
                ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page(); n = [0, 0]
                def serve(data, n):
                  async def chart(route):
                        r = route.request.headers.get('range'); h = {'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Content-Type': 'application/octet-stream'}
                        a, z = r.split('=')[1].split('-'); a = int(a); z = min(int(z), len(data) - 1); h['Content-Range'] = f'bytes {a}-{z}/{len(data)}'; n[0] += 1; n[1] += z - a + 1; await asyncio.sleep(.08); await route.fulfill(status=206, headers=h, body=data[a:z + 1])
                  return chart
                await pg.route('**/*.pmtiles', serve(data, n)); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")
                c = await ctx.new_cdp_session(pg); await c.send('Emulation.setCPUThrottlingRate', {'rate': 2})
                import time; t0 = time.time(); await pg.goto(pathlib.Path(f).resolve().as_uri() + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000); R.setdefault(('page open to first map', ver), []).append((round((time.time() - t0) * 1000), 0, 0)); await pg.wait_for_timeout(9000); t0 = time.time(); await pg.evaluate("window.__mwt.set({base:'chart',sheet:'map'})"); await pg.evaluate(IDLE); R.setdefault(('Nautical Chart chosen to drawn', ver), []).append((round((time.time() - t0) * 1000), *n)); await pg.wait_for_timeout(5000)
                for name, q in MOVES.items():
                    n[0] = n[1] = 0; await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", q); ms = await pg.evaluate(IDLE); R.setdefault((name, ver), []).append((ms, *n)); await pg.wait_for_timeout(2500)
                    fps = await pg.evaluate("()=>new Promise(r=>{const m=window.__mwt.getMap();let k=0,on=true;const t=performance.now(),f=()=>{k++;if(on)requestAnimationFrame(f)};requestAnimationFrame(f);m.panBy([0,-220],{duration:1500});m.once('moveend',()=>{on=false;r(Math.round(k/(performance.now()-t)*10000)/10)})})"); R.setdefault((name + ', frames a second while dragging', ver), []).append((fps, 0, 0))
                await ctx.close()
        await b.close()
    for name in dict.fromkeys(k for k, _ in R):
        print(f'{name}:', ' | '.join(f"{v} {statistics.median(x[0] for x in R[(name, v)])} (each {[x[0] for x in R[(name, v)]]}; {R[(name, v)][-1][1]} chart requests, {R[(name, v)][-1][2] // 1024} KB)" for v in ('before', 'after')))
asyncio.run(main())
