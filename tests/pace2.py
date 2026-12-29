"""The app branch and the fix on one machine in turn: how fast arrows come, how smooth dragging is, and what takes the time (look only)."""
import asyncio, collections, json, pathlib
from playwright.async_api import async_playwright
from live import open_app
from pace import OBS
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader'])
        for k in range(3):
            for tag, d in (('before', '../base'), ('after', '.')):
                ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page(); await pg.add_init_script(OBS); cdp = await ctx.new_cdp_session(pg); await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
                await pg.add_init_script("window.__first=0;setInterval(()=>{if(!window.__first&&document.querySelector('.mk.cur:not(.model):not(.wait)'))window.__first=Math.round(performance.now())},50)")
                await open_app(pg, 1000, url=pathlib.Path(d, 'index.html').resolve().as_uri() + '#explore', place=False); await pg.wait_for_timeout(16000); r = {'tag': tag, 'try': k, 'firstArrowMs': await pg.evaluate("window.__first")}; prof = k == 2
                for name, a, z, c in (('east river', (-73.965, 40.735), 13.6, (-73.935, 40.785)), ('harlem', (-73.93, 40.81), 13.6, (-73.915, 40.87)), ('harbor', (-74.03, 40.65), 11.5, (-73.93, 40.79))):
                    await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z},{originalEvent:{}})", [a, z]); await pg.wait_for_timeout(11000)
                    if prof: await cdp.send('Profiler.enable'); await cdp.send('Profiler.start')
                    await pg.evaluate("window.__long.length=0")
                    f = await pg.evaluate("""([c])=>new Promise(r=>{const m=window.__mwt.getMap();let n=0,on=true;const t0=performance.now(),k=()=>{n++;if(on)requestAnimationFrame(k)};k();m.once('moveend',()=>{on=false;window.__end=performance.now();r([n,Math.round(performance.now()-t0)])});m.easeTo({center:c,duration:4000,essential:true},{originalEvent:{}})})""", [c])
                    await pg.wait_for_timeout(5000); L = await pg.evaluate("window.__long.map(x=>[Math.round(x[0]-window.__end),x[1]])"); r[name] = {'fps': round(f[0] / f[1] * 1000, 1), 'whileMoving': max([x[1] for x in L if x[0] < 0] or [0]), 'after': sorted([x[1] for x in L if x[0] >= 0])[-3:], 'busy': sum(x[1] for x in L), 'arrows': await pg.evaluate("document.querySelectorAll('.mk.cur:not(.model)').length")}
                    if prof:
                        P = (await cdp.send('Profiler.stop'))['profile']; own = collections.Counter(); N = {n['id']: n for n in P['nodes']}
                        for i, dt in zip(P['samples'], P['timeDeltas']): own[N[i]['callFrame']['functionName'] or '?'] += dt / 1000
                        kids = {c: n['id'] for n in P['nodes'] for c in n.get('children', [])}; tot = collections.Counter()
                        for i, dt in zip(P['samples'], P['timeDeltas']):
                            seen, j = set(), i
                            while j: seen.add(N[j]['callFrame']['functionName'] or '?'); j = kids.get(j)
                            for x in seen: tot[x] += dt / 1000
                        print('PROFILE', tag, name, 'own', [(a, round(v)) for a, v in own.most_common(14)], 'with callees', [(a, round(tot[a])) for a in ('layoutSpeeds', 'planSpeeds', 'placeArrows', 'spot', 'waterMask', 'overWater', 'sameWater', 'shore', 'modelArea', 'renderMap', 'drawSpatial', 'currentReading', 'emit')], flush=True)
                print(json.dumps(r), flush=True); await ctx.close()
        await b.close()
asyncio.run(main())
