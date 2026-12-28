"""Which current stations and harbor model points have their own position on land? Looks at every one of them on the real map, in both
map styles, at zoom 14, and for each station on land finds the nearest open water. Prints lists; changes nothing.
Usage: MWT_CHART_FILE=chart.pmtiles python3 tests/arrow_survey.py <part> <parts>   (needs network)"""
import asyncio, json, math, sys, time
from playwright.async_api import async_playwright
from chart_depth_places import page
from water import WATER, chart_on, jump

Z, SIZE, EDGE = 14, 1500, 280
LOOK = """(pts)=>{const m=window.__mwt.getMap(),W=window.__wet,out=[],mpp=40075016.686*Math.cos(40.7*Math.PI/180)/(512*2**m.getZoom());
  const both=(x,y)=>W.std(x,y)&&W.chart(x,y),clear=(x,y,r)=>{if(!both(x,y))return false;for(let k=0;k<8&&r;k++)if(!both(x+r*Math.cos(k*Math.PI/4),y+r*Math.sin(k*Math.PI/4)))return false;return true};
  for(const [id,lon,lat,search] of pts){const p=m.project([lon,lat]),s=W.std(p.x,p.y),c=W.chart(p.x,p.y),row={id,s,c,open:search?clear(p.x,p.y,8):s&&c};
    if(search&&!row.open){for(const room of [12,8,4,0]){let best=null;for(let r=0;r<=270&&!best;r+=3){const n=Math.max(8,Math.round(r*1.5));for(let k=0;k<n;k++){const a=k/n*2*Math.PI,x=p.x+r*Math.cos(a),y=p.y+r*Math.sin(a);if(clear(x,y,room)){const g=m.unproject([x,y]);best=[+g.lng.toFixed(5),+g.lat.toFixed(5),Math.round(r*mpp)];break}}}
      if(best)(row.spots||=[]).push([Math.round(room*mpp),...best])}}
    out.push(row)}return out}"""

async def main(part, parts):
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx, pg = await page(b, True, (SIZE, SIZE), 1); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await chart_on(pg); await jump(pg, [-74.0, 40.7], Z, 3000); await pg.evaluate(WATER + ';0'); print('layers', await pg.evaluate('window.__wet.layers'))
        await pg.wait_for_function("window.__mwt.S.model&&window.__mwt.S.cst", timeout=60000)
        pts = await pg.evaluate("()=>{const S=window.__mwt.S;return [...S.cst.map(s=>[s.id,s.lon,s.lat,true]),...S.model.cells.map((c,i)=>['m'+c.r+':'+c.c,c.lon,c.lat,false])]}")
        names = dict(await pg.evaluate("window.__mwt.S.cst.map(s=>[s.id,s.name])")); print('grid', await pg.evaluate("JSON.stringify(window.__mwt.S.model.g)"))
        step = (SIZE - 2 * EDGE) * 360 / (512 * 2 ** Z); lat0 = min(q[2] for q in pts); lon0 = min(q[1] for q in pts); k = math.cos(math.radians(40.7)); views = {}
        for q in pts: views.setdefault((int((q[1] - lon0) / step), int((q[2] - lat0) / (step * k))), []).append(q)
        mine = sorted(views)[part::parts]; print(len(pts), 'points in', len(views), 'views, this part', len(mine)); land, seen = [], 0
        for v in mine:
            c = [lon0 + (v[0] + .5) * step, lat0 + (v[1] + .5) * step * k]
            t = time.time(); ok = await jump(pg, c, Z)
            new = []
            for r in await pg.evaluate(LOOK, views[v]):
                seen += 1
                if not r['id'].startswith('m') or ':' not in r['id']:
                    if not (r['s'] and r['c'] and r['open']): print('STATION', r['id'], names.get(r['id']), 'standard' if r['s'] else 'STANDARD LAND', 'chart' if r['c'] else 'CHART LAND', json.dumps(r.get('spots')))
                elif not (r['s'] and r['c']): new.append(f"{r['id'][1:]}{'s' if not r['s'] else ''}{'c' if not r['c'] else ''}")
            land += new; print('LAND', ' '.join(new), f'| view {v} {len(views[v])} points {time.time() - t:.0f} s', '' if ok else 'NOT ALL TILES', flush=True)
        print(f'LOOKED AT {seen} points, {len(land)} model points on land in at least one style; page errors:', errs or 'none')

asyncio.run(main(int(sys.argv[1]), int(sys.argv[2])))
