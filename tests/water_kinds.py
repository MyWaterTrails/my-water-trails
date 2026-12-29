"""For a look: what the street map calls the water at every current station, launch and Hudson reach. Not a check."""
import asyncio, json, sys
sys.path.insert(0, 'tests')
from live import open_app
from playwright.async_api import async_playwright
LOOK = """async([c,z])=>{const m=window.__mwt.getMap();m.jumpTo({center:c,zoom:z});await new Promise(r=>{let n=0;const f=()=>(m.isSourceLoaded('openmaptiles')&&n>3)||n++>60?r():setTimeout(f,100);setTimeout(f,150)});
 const ids=m.getStyle().layers.filter(l=>l['source-layer']==='water'&&l.type==='fill').map(l=>l.id),q=m.project(m.getCenter());
 const riv=m.querySourceFeatures('openmaptiles',{sourceLayer:'waterway'}).filter(f=>f.properties.class==='river');
 const rings=(f)=>f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates,inn=(P,x,y)=>{let k=false;for(const r of P)for(let i=0,j=r.length-1;i<r.length;j=i++){const [a,b]=r[i],[c2,d]=r[j];if((b>y)!==(d>y)&&x<(c2-a)*(y-b)/(d-b)+a)k=!k}return k};
 const lines=riv.flatMap(f=>(f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates).map(l=>({n:f.properties.name,t:f.properties.brunnel,l})));
 return m.queryRenderedFeatures([[q.x-6,q.y-6],[q.x+6,q.y+6]],{layers:ids}).map(f=>({c:f.properties.class,id:f.id??null,i:f.properties.intermittent,p:Object.keys(f.properties).join(),riv:[...new Set(lines.filter(({l})=>l.some((v,i)=>rings(f).some(P=>inn(P,...v)||(i&&inn(P,(v[0]+l[i-1][0])/2,(v[1]+l[i-1][1])/2))))).map(x=>x.n+(x.t?'/'+x.t:'')))]}))}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 402, 'height': 720}, timezone_id='America/New_York'); pg = await ctx.new_page(); await open_app(pg, 9000, place=False)
        pts = await pg.evaluate("()=>[...window.__mwt.S.cst.map(s=>[s.name.slice(0,34),s.lon,s.lat]),...window.__mwt.S.tst.map(s=>['tide '+s.name.slice(0,30),s.lon,s.lat])]")
        seen = {}
        for n, lon, lat in pts:
            r = await pg.evaluate(LOOK, [[lon, lat], 14]); print('KIND', n, round(lat, 4), round(lon, 4), json.dumps(r)) if any(x['c'] in ('lake', 'pond') for x in r) or not r else seen.__setitem__(n, r)
        print('KIND others', len(seen), 'of', len(pts), json.dumps(list(seen.items())[:3]))
        for z in (11, 13, 14, 16):
            for lat, lon in ((40.8900, -73.9290), (40.92, -73.917), (40.9452, -73.9123), (40.9452, -73.9080), (40.9452, -73.9170), (40.975, -73.898), (40.985, -73.896)): print('HUDSON', z, lat, lon, json.dumps(await pg.evaluate(LOOK, [[lon, lat], z])))
        for n, lon, lat in (('Central Park reservoir', -73.9625, 40.7855), ('Prospect Park lake', -73.9685, 40.6550), ('Van Cortlandt lake', -73.8925, 40.8930), ('Oradell reservoir', -74.0070, 40.9700), ('Hackensack at Oradell', -74.0290, 40.9450), ('Bronx River', -73.8690, 40.8560), ('Meadow Lake', -73.8415, 40.7330), ('Kensico', -73.7600, 41.0900)): print('PARK', n, json.dumps(await pg.evaluate(LOOK, [[lon, lat], 14])))
        await b.close()
asyncio.run(main())
