"""Which part of the Nautical Chart a drag pays for: frames a second with everything, without one part, and with everything again, on one machine.
Usage: parts.py <part number>"""
import asyncio, os, pathlib, statistics, sys
from playwright.async_api import async_playwright
C = pathlib.Path(os.environ['CHART']); PAGE = C / 'preview/index.html'; chart = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
P = {'Stamford': (-73.538, 41.012, 13), 'harbor': (-74.02, 40.69, 12.5)}
def hide(test): return ("()=>{const m=window.__mwt.getMap();window.__off=m.getStyle().layers.filter(l=>(l.layout||{}).visibility!=='none'&&("+test+")).map(l=>l.id);for(const i of window.__off)m.setLayoutProperty(i,'visibility','none');return window.__off.length}", "()=>{for(const i of window.__off)window.__mwt.getMap().setLayoutProperty(i,'visibility','visible')}")
def css(c): return ("()=>{const e=document.createElement('style');e.id='tst';e.textContent=`"+c+"`;document.head.append(e)}", "()=>document.getElementById('tst').remove()")
V = [('arrows and pins', *css('.maplibregl-marker{display:none!important}')), ('arrow shadows', *css('.maplibregl-marker,.maplibregl-marker *{filter:none!important;box-shadow:none!important;text-shadow:none!important;transition:none!important}')),
 ('depth numbers', *hide("/hc-pmt-sound/.test(l.id)")), ('all chart text', *hide("l.type==='symbol'&&l.id.startsWith('hc-')")), ('chart lines', *hide("l.type==='line'&&l.id.startsWith('hc-pmt')")), ('chart areas', *hide("l.type==='fill'&&l.id.startsWith('hc-pmt')")),
 ('stripes', *hide("l.id.startsWith('hc-nodepth')")), ('street map', *hide("l.id.startsWith('hc-osm')")), ('buoys and rocks', *hide("l.type==='circle'||/rock|kelpp/.test(l.id)")),
 ('half the sharpness', "()=>window.__mwt.getMap().setPixelRatio(1)", "()=>window.__mwt.getMap().setPixelRatio(2)"), ('the sheet and buttons', *css('body>*:not(#map):not(:has(#map)){display:none!important}')), ('everything of the chart', *hide("l.id.startsWith('hc-')"))]
DRAG = """()=>new Promise(r=>{const m=window.__mwt.getMap(),J=[],o=m._render.bind(m);let f=0,on=true;m._render=(...a)=>{const t=performance.now();const x=o(...a);J.push(performance.now()-t);return x};
 const F=[];let last=0;const tick=t=>{if(last)F.push(t-last);last=t;if(on)requestAnimationFrame(tick)};requestAnimationFrame(tick);const t0=performance.now();m.panBy([140,-260],{duration:2000,easing:x=>x});
 m.once('moveend',()=>{on=false;delete m._render;J.sort((a,b)=>a-b);F.sort((a,b)=>a-b);r({draw:J[J.length>>1],worst:J[Math.floor(J.length*.9)],fps:1000*F.length/(performance.now()-t0)})})})"""
async def main():
    v, on, off = V[int(sys.argv[1])]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page()
        async def pm(route):
            a, z = route.request.headers['range'].split('=')[1].split('-'); a = int(a); z = min(int(z), len(chart) - 1)
            await route.fulfill(status=206, headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(chart)}', 'Content-Type': 'application/octet-stream'}, body=chart[a:z + 1])
        await pg.route('**/*.pmtiles', pm); await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(PAGE.as_uri()); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(8000)
        for n, (lon, lat, z) in P.items():
            out = []
            for step in ('all', 'without', 'all again'):
                if step == 'without': await pg.evaluate(on)
                if step == 'all again': await pg.evaluate(off)
                R = []
                for k in range(3):
                    await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", [lon, lat, z])
                    try: await pg.wait_for_function("window.__mwt.getMap().loaded()&&window.__mwt.getMap().areTilesLoaded()", timeout=9000)
                    except Exception: pass
                    await pg.wait_for_timeout(1200); r = await pg.evaluate(DRAG); k and R.append(r)
                out.append('%s %.1f fps, %.1f ms' % (step, statistics.mean(r['fps'] for r in R), statistics.mean(r['draw'] for r in R)))
            print(f'PART {v} | {n}:', ' | '.join(out))
        await b.close()
asyncio.run(main())
