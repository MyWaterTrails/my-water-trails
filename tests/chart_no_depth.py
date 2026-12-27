"""Where does the Nautical Chart have water without a NOAA depth? Draws the chart at regional, harbor and local zoom and prints a
letter map of each view, so the look for that water can be judged by where it lands. Real street map, published chart file.
Letters: . a NOAA depth   d dredged   u NOAA's own "unsurveyed"   # water with no NOAA depth   (space) land
Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/chart_no_depth.py   (needs network; pictures in tests/out/arrows)"""
import asyncio, json, sys
from playwright.async_api import async_playwright
from chart_depth_places import OUT, page

VIEWS = {'regional 10': ([-73.95, 40.62], 10), 'regional 10 north': ([-73.80, 40.95], 10), 'regional 10 east': ([-73.45, 40.75], 10), 'regional 10 south west': ([-74.25, 40.40], 10),
         'harbor 11.5': ([-74.02, 40.67], 11.5), 'harbor 11.5 Jamaica Bay': ([-73.83, 40.60], 11.5), 'harbor 12 Raritan': ([-74.25, 40.49], 12), 'harbor 12 Long Island Sound': ([-73.75, 40.86], 12), 'harbor 12 Hackensack': ([-74.07, 40.78], 12), 'harbor 12 Hudson north': ([-73.90, 40.98], 12),
         'local 14.5 Gowanus': ([-73.993, 40.674], 14.5), 'local 14.5 Newtown Creek': ([-73.935, 40.727], 14.5), 'local 14 Harlem River': ([-73.925, 40.85], 14), 'local 14 Flushing Creek': ([-73.845, 40.755], 14), 'local 14 Pier 4': ([-74.003, 40.697], 14), 'local 14 Bronx River': ([-73.875, 40.82], 14)}
GRID = """([dx,dy])=>{const m=window.__mwt.getMap(),W=m.getContainer().clientWidth,H=m.getContainer().clientHeight,ids=m.getStyle().layers.filter(l=>l.type==='fill'&&l.id.startsWith('hc-')&&(/^hc-pmt-(depth|dredged|unsurv|struct|pontoon|fdock|hulk)$/.test(l.id)||l['source-layer']==='water')).map(l=>l.id),rows=[];
  for(let y=dy/2;y<H;y+=dy){let r='';for(let x=dx/2;x<W;x+=dx){const f=m.queryRenderedFeatures([x,y],{layers:ids})[0],id=f?f.layer.id:'';r+=!f?' ':id==='hc-pmt-depth'?'.':id==='hc-pmt-dredged'?'d':id==='hc-pmt-unsurv'?'u':f.sourceLayer==='water'?'#':' '}rows.push(r)}return rows}"""
FILE = """async()=>{const p=new pmtiles.PMTiles(window.__chart),h=await p.getHeader(),j=await p.getMetadata();return {zoom:[h.minZoom,h.maxZoom],box:[h.minLon,h.minLat,h.maxLon,h.maxLat],layers:(j.vector_layers||[]).map(l=>`${l.id} ${l.minzoom}-${l.maxzoom}: ${Object.keys(l.fields||{}).join(' ')}`)}}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for k in range(3):  # the map library comes from a public host and now and then does not arrive
            ctx, pg = await page(b, True)
            if await pg.evaluate("!!(window.__mwt&&window.__mwt.getMap())"): break
            await ctx.close()
        await pg.set_viewport_size({'width': 900, 'height': 860}); await pg.evaluate("window.__chart='https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-enc-nyc-v8.pmtiles'")
        f = await pg.evaluate(FILE); print('CHART FILE zoom', f['zoom'], 'box', f['box']); print('\n'.join('  LAYER ' + x for x in f['layers']))
        total = 0
        for n, (c, z) in VIEWS.items():
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
            try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=20000)
            except Exception: pass
            await pg.wait_for_timeout(1500); g = await pg.evaluate(GRID, [10, 20]); t = ''.join(g); w = {k: t.count(k) for k in '.du#'}; wet = sum(w.values()) or 1; total += wet
            await pg.screenshot(path=str(OUT / ('no-depth-' + n.replace(' ', '-') + '.png')))
            print(f"VIEW {n}: {w['#'] * 100 // wet}% of the water has no NOAA depth ({w})"); print('\n'.join('  |' + r + '|' for r in g))
        await b.close()
    sys.exit(0 if total > 5000 else 1)

if __name__ == '__main__': asyncio.run(main())
