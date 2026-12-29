"""Where on the app's water the Current tile has nothing: no NOAA station within 1.5 nmi, and no harbor model cell within 0.4 nmi. For a look."""
import asyncio, json, sys
sys.path.insert(0, 'tests')
from live import open_app
from playwright.async_api import async_playwright
LOOK = """async([c,z])=>{const m=window.__mwt.getMap(),S=window.__mwt.S;m.jumpTo({center:c,zoom:z,padding:{top:0,bottom:0,left:0,right:0}});await new Promise(r=>{let n=0;const f=()=>(m.isSourceLoaded('openmaptiles')&&n>3)||n++>80?r():setTimeout(f,100);setTimeout(f,200)});await new Promise(r=>{m.once('render',r);m.triggerRepaint()});
 const ids=m.getStyle().layers.filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id),W=innerWidth,H=innerHeight,out=[],nm=(a,b)=>Math.hypot((a.lat-b.lat)*60,(a.lon-b.lon)*60*Math.cos(a.lat*Math.PI/180)),b=m.getBounds();
 const st=.005;for(let la=Math.ceil(b.getSouth()/st)*st;la<b.getNorth();la+=st)for(let lo=Math.ceil(b.getWest()/st)*st;lo<b.getEast();lo+=st){if(la<40.45||la>41.05||lo<-74.3||lo>-72.9)continue;const q=m.project([lo,la]);const f=m.queryRenderedFeatures([q.x,q.y],{layers:ids}).filter(f=>!/^(pond|swimming_pool)$/.test(f.properties.class||'')&&(f.properties.class!=='lake'||f.id===18451353))[0];if(!f)continue;
  const p={lat:la,lon:lo},d=Math.min(...S.cst.map(s=>nm(p,s))),M=S.model;let near=99;if(M)for(const x of M.cells){if(Math.abs(x.lat-la)<.01&&Math.abs(x.lon-lo)<.012)near=Math.min(near,nm(p,x))}
  const riv=m.querySourceFeatures?0:0;out.push([+la.toFixed(3),+lo.toFixed(3),+d.toFixed(2),near<=.4?1:0,f.properties.class])}
 return {out,names:[]}}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1000, 'height': 800}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, 14000); await pg.evaluate("window.__mwt.set({sheet:'map',base:'standard'})"); await pg.wait_for_timeout(1500)
        print('MODEL', await pg.evaluate("(()=>{const M=window.__mwt.S.model;return M?[M.cells.length,new Date(M.tt[0]).toISOString(),new Date(M.tt.at(-1)).toISOString(),Math.max(...M.cells.map(c=>c.lat)),Math.max(...M.cells.map(c=>c.lon))]:null})()"))
        seen = {}
        for la in (40.52, 40.66, 40.80, 40.94, 41.03):
            for lo in [-74.2 + .27 * i for i in range(6)]:
                r = await pg.evaluate(LOOK, [[lo, la], 11.3])
                for x in r['out']: seen[(x[0], x[1])] = x
        rows = list(seen.values()); print('POINTS', len(rows), 'no station', sum(r[2] > 1.5 for r in rows), 'nothing now', sum(r[2] > 1.5 and not r[3] for r in rows))
        g = [r for r in rows if r[2] > 1.5]; s = json.dumps([[r[0], r[1], r[2], r[3], (r[4] or '')[:1]] for r in g], separators=(',', ':'))
        import base64, gzip
        z = base64.b64encode(gzip.compress(s.encode())).decode()
        for i in range(0, len(z), 3000): print('PACK', i // 3000, z[i:i + 3000])
        await b.close()
asyncio.run(main())
