"""What does the app spend its time on while the whole harbor's arrows load? Usage: python3 tests/arrow_profile.py dev.html (a build that is not shortened; needs network)"""
import asyncio, collections, pathlib, sys
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page()
        await pg.goto(pathlib.Path(sys.argv[1]).resolve().as_uri() + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().loaded()", timeout=60000)
        cdp = await ctx.new_cdp_session(pg); await cdp.send('Profiler.enable'); await cdp.send('Profiler.setSamplingInterval', {'interval': 1000}); await cdp.send('Profiler.start')
        await pg.evaluate("(c)=>{window.__mwt.set({sheet:'map'});window.__mwt.getMap().jumpTo({center:c,zoom:9.9,padding:{top:0,bottom:0,left:0,right:0}})}", [-73.93, 40.72]); await pg.wait_for_timeout(9000)
        pr = (await cdp.send('Profiler.stop'))['profile']; nodes = {n['id']: n for n in pr['nodes']}; parent = {c: n['id'] for n in pr['nodes'] for c in n.get('children', [])}
        own, total = collections.Counter(), collections.Counter()
        for i, d in zip(pr['samples'], pr['timeDeltas']):
            f = nodes[i]['callFrame']; own[f['functionName'] or '?'] += d; seen, n = set(), i
            while n is not None:
                k = nodes[n]['callFrame']; k = (k['functionName'] or '?') + ':' + str(k['lineNumber'])
                if k not in seen: seen.add(k); total[k] += d
                n = parent.get(n)
        print('OWN TIME', *[f'{v / 1000:.0f} ms {k}' for k, v in own.most_common(25)], sep='\n  '); print('WITH ALL IT CALLS', *[f'{v / 1000:.0f} ms {k}' for k, v in total.most_common(60)], sep='\n  ')
        await b.close()

asyncio.run(main())
