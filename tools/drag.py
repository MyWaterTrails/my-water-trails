"""What a drag costs in the Nautical Chart, at phone size with a processor slowed four times: drawing time on the main thread for each frame, and frames a second.
Usage: drag.py [profile]   MWT_PAGE: the page to measure (default preview/index.html)"""
import asyncio, json, os, pathlib, statistics, sys
from playwright.async_api import async_playwright
C = pathlib.Path(os.environ['CHART']); PAGE = pathlib.Path(os.environ.get('MWT_PAGE', C / 'preview/index.html')); chart = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
P = {'Stamford': (-73.538, 41.012, 13), 'Greenwich': (-73.612, 40.992, 12.8), 'whole Sound': (-73.575, 40.955, 11), 'harbor': (-74.02, 40.69, 12.5), 'Tappan Zee': (-73.885, 41.07, 13)}
HIDE = "()=>{const m=window.__mwt.getMap(),ls=m.getStyle().layers;const top=ls.findIndex(l=>l.id.startsWith('hc-'));let n=0;for(const l of ls.slice(0,top)){if(l.id.startsWith('hc-')||l.id.startsWith('base-')||(l.type==='fill'&&l['source-layer']==='water')||(l['source-layer']==='waterway'&&l.type!=='symbol'))continue;m.setLayoutProperty(l.id,'visibility','none');n++}return [n,ls.length]}"
V = {'now': None, 'street map once': HIDE, 'also no arrows sorting': "()=>{const m=window.__mwt.getMap(),l=m._listeners.move;const b=l.length;m._listeners.move=l.filter(f=>!/zIndex|\\(\\)=>\\{[a-zA-Z_$]+=null,[a-zA-Z_$]+\\(\\)\\}/.test(f.toString()));return [b,m._listeners.move.length]}",
     'also no depth numbers': "()=>{const m=window.__mwt.getMap();for(const i of ['hc-pmt-sound','hc-pmt-soundhi'])m.setLayoutProperty(i,'visibility','none')}", 'also no chart lines': "()=>{const m=window.__mwt.getMap();for(const l of m.getStyle().layers)if(l.id.startsWith('hc-pmt')&&l.type==='line')m.setLayoutProperty(l.id,'visibility','none')}",
     'also no street map copy': "()=>{const m=window.__mwt.getMap();for(const l of m.getStyle().layers)if(l.id.startsWith('hc-osm'))m.setLayoutProperty(l.id,'visibility','none')}"}
DRAG = """()=>new Promise(r=>{const m=window.__mwt.getMap(),J=[],o=m._render.bind(m);let f=0,on=true;m._render=(...a)=>{const t=performance.now();const x=o(...a);J.push(performance.now()-t);return x};
 const F=[];let last=0;const tick=t=>{if(last)F.push(t-last);last=t;if(on)requestAnimationFrame(tick)};requestAnimationFrame(tick);const t0=performance.now();m.panBy([140,-260],{duration:2000,easing:x=>x});
 m.once('moveend',()=>{on=false;delete m._render;J.sort((a,b)=>a-b);F.sort((a,b)=>a-b);r({draw:J[J.length>>1],worst:J[Math.floor(J.length*.9)],fps:1000*F.length/(performance.now()-t0)})})})"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page()
        async def pm(route):
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(chart) - 1)
            await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(chart)}', 'Content-Type': 'application/octet-stream'}, body=chart[a:z + 1])
        await pg.route('**/*.pmtiles', pm); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(PAGE.as_uri()); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(9000)
        c = await ctx.new_cdp_session(pg); await c.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        for v, js in (V if len(sys.argv) < 2 else {'now': None}).items():
            print('==', v, await pg.evaluate(js) if js else '')
            for n, (lon, lat, z) in P.items():
                R = []
                for k in range(3 if sys.argv[-1] == 'plain' else 2):
                    await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", [lon, lat, z])
                    try: await pg.wait_for_function("window.__mwt.getMap().loaded()&&window.__mwt.getMap().areTilesLoaded()", timeout=20000)
                    except Exception: pass
                    await pg.wait_for_timeout(1800)
                    if sys.argv[-1] == 'profile' and k: await c.send('Profiler.enable'); await c.send('Profiler.start')
                    R.append(await pg.evaluate(DRAG))
                    if sys.argv[-1] == 'profile' and k:
                        q = (await c.send('Profiler.stop'))['profile']; self = {}; N = {x['id']: x['callFrame'] for x in q['nodes']}
                        for i, d in zip(q['samples'], q['timeDeltas']): f = N[i]; key = f"{f['functionName'] or 'anon'}@{f['url'][-20:]}:{f['lineNumber']}:{f['columnNumber']}"; self[key] = self.get(key, 0) + d
                        print('   top:', [(a, round(t / 1000)) for a, t in sorted(self.items(), key=lambda x: -x[1])[:14]])
                m = {a: round(statistics.mean(r[a] for r in R), 1) for a in R[0]}; print(f'  {n}: drawing {m["draw"]} ms a frame (slow ones {m["worst"]}), {m["fps"]} frames a second')
        await b.close()
asyncio.run(main())
