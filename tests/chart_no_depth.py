"""Where does the Nautical Chart have water without a NOAA depth? Draws the chart at regional, harbor and local zoom and prints a
letter map of each view, so the look for that water can be judged by where it lands. Real street map, published chart file.
Letters: . a NOAA depth   d dredged, with a listed depth   u NOAA's own "unsurveyed" (striped)   # striped, no NOAA depth
         o plain water beyond our chart file   (space) land
Fails if water inside the chart's area has neither a depth nor stripes, or if anything is striped outside it.
Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/chart_no_depth.py [shapes]   (needs network; pictures in tests/out/arrows)
With "shapes" it only prints the outlines of a few views at phone size, for drawing a before and after picture."""
import asyncio, json, pathlib, re, sys
from playwright.async_api import async_playwright
from chart_depth_places import CHART_URL, OUT, page

VIEWS = {'regional 10': ([-73.95, 40.62], 10), 'regional 10 north': ([-73.80, 40.95], 10), 'regional 10 east': ([-73.45, 40.75], 10), 'regional 10 south west': ([-74.25, 40.40], 10),
         'harbor 11.5': ([-74.02, 40.67], 11.5), 'harbor 11.5 Jamaica Bay': ([-73.83, 40.60], 11.5), 'harbor 12 Raritan': ([-74.25, 40.49], 12), 'harbor 12 Long Island Sound': ([-73.75, 40.86], 12), 'harbor 12 Hackensack': ([-74.07, 40.78], 12), 'harbor 12 Hudson north': ([-73.90, 40.98], 12),
         'regional 10 Hudson': ([-73.95, 41.32], 10), 'river 12 Tappan Zee': ([-73.89, 41.09], 12), 'river 12 Haverstraw Bay': ([-73.93, 41.21], 12), 'river 12 Bear Mountain': ([-73.97, 41.31], 12), 'river 12.5 West Point': ([-73.955, 41.40], 12.5), 'river 12 Newburgh': ([-73.99, 41.51], 12),
         'sound 11 whole': ([-73.57, 40.95], 11), 'sound 12 Greenwich': ([-73.62, 41.0], 12), 'sound 12 Stamford': ([-73.5, 41.03], 12), 'sound 12 Oyster Bay': ([-73.5, 40.89], 12), 'sound 12 Hempstead Harbor': ([-73.67, 40.85], 12), 'sound 12 its east edge': ([-73.43, 41.0], 12),
         'local 14.5 Gowanus': ([-73.993, 40.674], 14.5), 'local 14.5 Newtown Creek': ([-73.935, 40.727], 14.5), 'local 14 Harlem River': ([-73.925, 40.85], 14), 'local 14 Flushing Creek': ([-73.845, 40.755], 14), 'local 14 Pier 4': ([-74.003, 40.697], 14), 'local 14 Bronx River': ([-73.875, 40.82], 14)}
GRID = """([dx,dy])=>{const m=window.__mwt.getMap(),W=m.getContainer().clientWidth,H=m.getContainer().clientHeight,ids=m.getStyle().layers.filter(l=>l.type==='fill'&&l.id.startsWith('hc-')&&(/^hc-pmt-(depth|dredged|unsurv|struct|pontoon|fdock|hulk)$/.test(l.id)||l['source-layer']==='water')).map(l=>l.id),rows=[],kinds={},wrong=[],BX=__BOXES__,on=(x,y)=>BX.some(b=>x>=b[0]&&x<=b[2]&&y>=b[1]&&y<=b[3]),four=(x,y,e)=>[[e,e],[e,-e],[-e,e],[-e,-e]].map(q=>on(x+q[0],y+q[1]));
  for(let y=dy/2;y<H;y+=dy){let r='';for(let x=dx/2;x<W;x+=dx){const f=m.queryRenderedFeatures([x,y],{layers:ids})[0],id=f?f.layer.id:'';const k=!f?' ':id==='hc-pmt-depth'?'.':id==='hc-pmt-dredged'?'d':id==='hc-pmt-unsurv'?'u':id.startsWith('hc-nodepth')?'#':f.sourceLayer==='water'?'o':' ';r+=k;
      if(k==='#'||k==='o'){const g=m.unproject([x,y]),c=f.properties.class,e=.0004,inside=four(g.lng,g.lat,e).every(Boolean),out=!on(g.lng,g.lat)&&!four(g.lng,g.lat,e).some(Boolean);kinds[k+c]=(kinds[k+c]||0)+1;if((k==='o'&&inside&&c!=='swimming_pool')||(k==='#'&&out))wrong.push([k,c,+g.lng.toFixed(4),+g.lat.toFixed(4)])}}rows.push(r)}
  const s=m.getStyle().layers.filter(l=>l.id.startsWith('hc-nodepth')).map(l=>m.getPaintProperty(l.id,'fill-opacity')),dr=m.queryRenderedFeatures({layers:['hc-pmt-dredged']}).map(f=>f.properties.DRVAL1);
  return {rows,kinds,wrong,stripes:s,dredged:[...new Set(dr)].sort((a,b)=>a-b),dredgedNoDepth:m.querySourceFeatures('hc-pmt',{sourceLayer:'dredged'}).filter(f=>f.properties.DRVAL1==null).length}}""".replace('__BOXES__', re.search(r'CHART_BOXES = (\[\[.*?\]\]);', pathlib.Path('src/ui/nodepth.js').read_text(), re.S).group(1))
SHAPES = """()=>{const m=window.__mwt.getMap(),W=393,H=852,out=[],want={'hc-osm-water':'water','hc-pmt-depth':'depth','hc-pmt-dredged':'dredged','hc-pmt-unsurv':'unsurveyed','hc-pmt-struct':'pier','hc-pmt-coast':'coast','hc-pmt-sound':'sounding'};
  for(const f of m.queryRenderedFeatures({layers:Object.keys(want).filter(i=>m.getLayer(i))})){const g=f.geometry,P=c=>{const p=m.project(c);return [Math.round(p.x),Math.round(p.y)]},thin=r=>{const o=[];for(const c of r){const p=P(c),l=o[o.length-1];if(!l||Math.hypot(p[0]-l[0],p[1]-l[1])>=1.5)o.push(p)}return o},near=r=>r.some(p=>p[0]>-60&&p[1]>-60&&p[0]<W+60&&p[1]<H+60);
    let rs=g.type==='Polygon'?g.coordinates:g.type==='MultiPolygon'?g.coordinates.flat():g.type==='LineString'?[g.coordinates]:g.type==='MultiLineString'?g.coordinates:g.type==='Point'?[[g.coordinates]]:[];rs=rs.map(thin).filter(r=>r.length>(g.type==='Point'?0:1));
    if(rs.length)out.push([want[f.layer.id],f.properties.DRVAL1??f.properties.DEPTH??f.properties.class??null,rs])}return out}"""
FILE = """async()=>{const p=new pmtiles.PMTiles(window.__chart),h=await p.getHeader(),j=await p.getMetadata();return {zoom:[h.minZoom,h.maxZoom],box:[h.minLon,h.minLat,h.maxLon,h.maxLat],layers:(j.vector_layers||[]).map(l=>`${l.id} ${l.minzoom}-${l.maxzoom}: ${Object.keys(l.fields||{}).join(' ')}`)}}"""

async def shot(pg, name):
    """A picture is a bonus here: the test machine draws in software and now and then takes too long over one."""
    try: await pg.screenshot(path=str(OUT / (name + '.png')))
    except Exception as e: print(f'  (no picture of {name}: {str(e).splitlines()[0]})')

async def shapes(pg):
    await pg.set_viewport_size({'width': 393, 'height': 852}); n = 0
    for name, c, z in (('gowanus', [-73.9945, 40.6725], 14.2), ('flushing', [-73.8560, 40.7600], 13.6), ('meadowlands', [-74.1050, 40.7560], 12.1)):
        await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
        try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=20000)
        except Exception: pass
        await pg.wait_for_timeout(1500)
        for x in await pg.evaluate(SHAPES): print('SHAPE', name, json.dumps(x, separators=(',', ':'))); n += 1
        await shot(pg, 'no-depth-phone-' + name)
    if n < 100: sys.exit(f'only {n} shapes')

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx, pg = await page(b, True)
        await pg.set_viewport_size({'width': 900, 'height': 860}); await pg.evaluate("u=>{window.__chart=u}", CHART_URL)
        f = await pg.evaluate(FILE); print('CHART FILE zoom', f['zoom'], 'box', f['box']); print('\n'.join('  LAYER ' + x for x in f['layers']))
        if 'shapes' in sys.argv: await shapes(pg); await b.close(); return
        total, bad = 0, []
        for n, (c, z) in VIEWS.items():
            await pg.evaluate("([c,z])=>window.__mwt.getMap().jumpTo({center:c,zoom:z,bearing:0,padding:{top:0,bottom:0,left:0,right:0}})", [c, z])
            try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=20000)
            except Exception: pass
            await pg.wait_for_timeout(1500); q = await pg.evaluate(GRID, [10, 20]); g = q.pop('rows'); bad += [(n, x) for x in q['wrong']] + ([(n, 'stripes not shown')] if set(q['stripes']) != {1} else []); t = ''.join(g); w = {k: t.count(k) for k in '.du#o'}; wet = sum(w.values()) or 1; total += wet
            await shot(pg, 'no-depth-' + n.replace(' ', '-'))
            print(f"VIEW {n}: {(w['#'] + w['u']) * 100 // wet}% of the water is striped ({w}) kinds {q['kinds']} dredged to {q['dredged']} m, {q['dredgedNoDepth']} dredged without a depth, {len(q['wrong'])} wrong {q['wrong'][:4]}"); print('\n'.join('  |' + r + '|' for r in g))
        await b.close()
    print(f'{len(bad)} points striped or plain where they should not be', bad[:20]); sys.exit(0 if total > 5000 and not bad else 1)

if __name__ == '__main__': asyncio.run(main())
