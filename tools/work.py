"""What a drag asks of a phone's processor in the Nautical Chart, page against page on one machine, in turn: drawing orders a frame (exact counts), the main thread's
time a frame with the processor slowed four times, and how long new chart pieces take to show after a long drag (the real network, the chart from its own address).
Usage: work.py name=page.html ..."""
import asyncio, os, pathlib, statistics, sys, time
from playwright.async_api import async_playwright
PAGES = dict(a.split('=', 1) for a in sys.argv[1:]); P = {'Stamford': (-73.538, 41.012, 13), 'Sound wide': (-73.575, 40.955, 11), 'harbor': (-74.02, 40.69, 12.5), 'harbor wide': (-74.03, 40.65, 11)}
INIT = """try{localStorage.setItem('mwt14-intro','1')}catch(e){}
window.__gl={draw:0,all:0};for(const C of [window.WebGL2RenderingContext,window.WebGLRenderingContext])if(C)for(const k of Object.getOwnPropertyNames(C.prototype)){const d=Object.getOwnPropertyDescriptor(C.prototype,k);if(!d||typeof d.value!=='function')continue;const o=d.value,w=/^draw(Elements|Arrays)/.test(k);C.prototype[k]=function(...a){__gl.all++;if(w)__gl.draw++;return o.apply(this,a)}}"""
DRAG = """([dx,dy,ms])=>new Promise(r=>{const m=window.__mwt.getMap();let f=0;const c=()=>f++;m.on('render',c);const g={...__gl};m.panBy([dx,dy],{duration:ms,easing:x=>x},{originalEvent:{}});m.once('moveend',()=>{m.off('render',c);r({frames:f,draw:(__gl.draw-g.draw)/f,all:(__gl.all-g.all)/f,mk:document.querySelectorAll('.maplibregl-marker').length})})})"""
FULL = "()=>{const m=window.__mwt.getMap();return m.areTilesLoaded()&&m.isSourceLoaded('hc-pmt')}"
async def main():
    R = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); S = {}
        for v, f in PAGES.items():
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=1, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page(); await pg.add_init_script(INIT); await pg.goto(pathlib.Path(f).resolve().as_uri())
            await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=60000); await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(7000); c = await ctx.new_cdp_session(pg); await c.send('Performance.enable'); S[v] = (pg, c)
        async def met(c): return {x['name']: x['value'] for x in (await c.send('Performance.getMetrics'))['metrics']}
        for k in range(3):
            for n, q in P.items():
                for v, (pg, c) in S.items():
                    await pg.bring_to_front(); await pg.evaluate("([a,b,z])=>window.__mwt.getMap().jumpTo({center:[a,b],zoom:z})", q)
                    try: await pg.wait_for_function(FULL, timeout=12000)
                    except Exception: pass
                    await pg.wait_for_timeout(1500); await c.send('Emulation.setCPUThrottlingRate', {'rate': 4}); a = await met(c); r = await pg.evaluate(DRAG, [110, -200, 1600]); z = await met(c); await c.send('Emulation.setCPUThrottlingRate', {'rate': 1})
                    for m in ('TaskDuration', 'ScriptDuration', 'RecalcStyleDuration', 'LayoutDuration'): r[m] = 1000 * (z[m] - a[m]) / r['frames']
                    t = time.time(); await pg.evaluate("window.__mwt.getMap().panBy([-60,620],{duration:250})"); await pg.wait_for_timeout(260)
                    try: await pg.wait_for_function(FULL, timeout=20000)
                    except Exception: pass
                    r['fill'] = 1000 * (time.time() - t) - 250; R.setdefault((n, v), []).append(r)
        await b.close()
    for (n, v), r in R.items():
        g = lambda k: statistics.median(x[k] for x in r)
        print(f"WORK {n} | {v}: {g('draw'):.0f} drawing orders, {g('all'):.0f} orders in all, {g('mk'):.0f} markers | a frame, slowed: {g('TaskDuration'):.1f} ms (scripts {g('ScriptDuration'):.1f}, styles {g('RecalcStyleDuration'):.1f}, layout {g('LayoutDuration'):.1f}), {g('frames'):.0f} frames | new pieces after a long drag: {g('fill'):.0f} ms")
asyncio.run(main())
