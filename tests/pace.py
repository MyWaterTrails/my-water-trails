"""How fast arrows come and how smooth dragging is, with a phone-like slow processor (look only)."""
import asyncio, json
from playwright.async_api import async_playwright
from live import open_app
OBS = "window.__long=[];new PerformanceObserver(l=>{for(const e of l.getEntries())window.__long.push([Math.round(e.startTime),Math.round(e.duration)])}).observe({type:'longtask',buffered:true});"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader'])
        for k in range(3):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); await pg.add_init_script(OBS); cdp = await ctx.new_cdp_session(pg); await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4}); n = [0]
            pg.on('request', lambda r: n.__setitem__(0, n[0] + ('datagetter' in r.url)))
            await pg.add_init_script("window.__t0=performance.now();window.__first=0;setInterval(()=>{if(!window.__first&&[...document.querySelectorAll('.mk.cur:not(.model):not(.wait)')].length)window.__first=Math.round(performance.now()-window.__t0)},50)")
            await open_app(pg, 1000, place=False); await pg.wait_for_timeout(20000); r = {'try': k, 'firstArrowMs': await pg.evaluate("window.__first"), 'noaaAsked': n[0]}
            for name, a, z, c in (('east river', (-73.965, 40.735), 13.6, (-73.935, 40.785)), ('harlem', (-73.93, 40.81), 13.6, (-73.915, 40.87)), ('harbor', (-74.03, 40.65), 11.5, (-73.93, 40.79))):
                await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z},{originalEvent:{}})", [a, z]); await pg.wait_for_timeout(12000); await pg.evaluate("window.__long.length=0")
                f = await pg.evaluate("""([c])=>new Promise(r=>{const m=window.__mwt.getMap();let n=0,on=true;const t0=performance.now(),k=()=>{n++;if(on)requestAnimationFrame(k)};k();m.once('moveend',()=>{on=false;r([n,Math.round(performance.now()-t0)])});m.easeTo({center:c,duration:4000,essential:true},{originalEvent:{}})})""", [c])
                await pg.wait_for_timeout(5000); L = await pg.evaluate("window.__long.map(x=>x[1])"); r[name] = {'framesPerSec': round(f[0] / f[1] * 1000, 1), 'longest': max(L or [0]), 'busyMs': sum(L), 'arrows': await pg.evaluate("document.querySelectorAll('.mk.cur:not(.model)').length")}
            r['sheetMs'] = await pg.evaluate("()=>{const t=performance.now();for(let i=0;i<20;i++)window.__mwt.set({});return Math.round((performance.now()-t)/20)}"); print(json.dumps(r), flush=True); await ctx.close()
        await b.close()
if __name__ == '__main__': asyncio.run(main())
