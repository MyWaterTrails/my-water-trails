"""Where the Nautical Chart shows water with no NOAA depth, and what the chart looks like when its file cannot be read.
Real street map, and the published chart file read from disk. Checks each launch and two rivers.
Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/chart_depth_places.py   (needs network; writes tests/out/)"""
import asyncio, json, os, pathlib, time
from playwright.async_api import async_playwright
from live import open_app

OUT = pathlib.Path('tests/out/arrows'); OUT.mkdir(parents=True, exist_ok=True)
CHART = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
SPOTS = {'Harlem River': [-73.9330, 40.8080], 'Hudson, mid river': [-74.0200, 40.7300]}
# what the chart paints at a grid of points around the middle of the map (120 px square): a depth, no depth, or land
SAMPLE = """()=>{const m=window.__mwt.getMap(),c=m.getContainer(),X=c.clientWidth/2,Y=c.clientHeight/2,n={depth:0,dredged:0,unsurveyed:0,noDepth:0,other:0},v=[],dr=[];
  for(let i=-3;i<=3;i++)for(let j=-3;j<=3;j++){const f=m.queryRenderedFeatures([X+i*20,Y+j*20]).filter(x=>x.layer.type==='fill'&&x.layer.id.startsWith('hc-'));const t=f[0];
    const id=t?t.layer.id:'';if(id==='hc-pmt-depth'){n.depth++;v.push(t.properties.DRVAL1)}else if(id==='hc-pmt-dredged'){n.dredged++;dr.push(t.properties.DRVAL1??null)}else if(id==='hc-pmt-unsurv')n.unsurveyed++;
    else if(t&&t.sourceLayer==='water')n.noDepth++;else n.other++}
  return {...n,depths:[...new Set(v)],dredgedTo:[...new Set(dr)]}}"""

async def page(b, chart_ok, size=(393, 852), scale=2):
    ctx = await b.new_context(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=scale, timezone_id='America/New_York'); pg = await ctx.new_page()
    async def chart(route):
        if not chart_ok: return await route.abort()
        h = {'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Content-Type': 'application/octet-stream'}; r = route.request.headers.get('range')
        if not r: return await route.fulfill(status=200, headers=h, body=CHART)
        a, z = r.split('=', 1)[1].split('-'); a = int(a); z = min(int(z) if z else len(CHART) - 1, len(CHART) - 1); h['Content-Range'] = f'bytes {a}-{z}/{len(CHART)}'
        await route.fulfill(status=206, headers=h, body=CHART[a:z + 1])
    await pg.route('https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/**', chart)
    await open_app(pg, 9000)
    await pg.evaluate("window.__mwt.set({sheet:'map',base:'chart'})"); await pg.wait_for_timeout(6000)
    return ctx, pg

async def at(pg, c, z=15):
    await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
    try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=15000)
    except Exception: pass
    await pg.wait_for_timeout(700); return await pg.evaluate(SAMPLE)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx, pg = await page(b, False)
        r = await at(pg, SPOTS['Hudson, mid river'], 14); await pg.screenshot(path=OUT / 'chart-file-missing.png')
        print('CHART FILE BLOCKED · app says:', await pg.evaluate("window.__mwt.chartStatus()"), '· badge:', json.dumps(await pg.evaluate("(()=>{const e=document.querySelector('#map-badge');return e.hidden?null:e.innerText})()")), '· mid Hudson:', json.dumps(r))
        assert await pg.evaluate("window.__mwt.chartStatus()!=='ok'&&document.querySelector('#map-badge').hidden"), 'without its file the chart must not claim depths'; await ctx.close()
        ctx, pg = await page(b, True); print('CHART FILE READ · app says:', await pg.evaluate("window.__mwt.chartStatus()"))
        for n, c in SPOTS.items(): print(f'{n}:', json.dumps(await at(pg, c, 14 if 'Hudson' in n else 15.5))); await pg.screenshot(path=OUT / f"chart-{n.split(',')[0].lower().replace(' ', '-')}.png")
        places = json.load(open('src/data/places.json')); none, some, seen, t0 = [], [], 0, time.time()
        for q in places:
            if time.time() - t0 > 25 * 60: print(f'  stopped after 25 minutes: {len(places) - seen} launches not checked'); break
            seen += 1
            r = await at(pg, [q['lon'], q['lat']], 15.5); wet = r['depth'] + r['dredged'] + r['unsurveyed'] + r['noDepth']
            if r['dredged']: print(f"  dredged beside {q['name']}: {r['dredgedTo']}")
            if not wet: print(f"  no water found beside {q['name']}")
            elif r['noDepth'] == wet: none.append(q['name'])
            elif r['noDepth']: some.append(f"{q['name']} ({r['noDepth']} of {wet})")
        print(f'LAUNCHES {seen} of {len(places)} · no NOAA depth at all beside: {len(none)}: ' + '; '.join(none)); print(f'some water without a depth beside: {len(some)}: ' + '; '.join(some)); await b.close()

if __name__ == "__main__": asyncio.run(main())
