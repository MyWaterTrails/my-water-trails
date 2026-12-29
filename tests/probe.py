"""A tap on land is not a tap on the water. By the shore or on a pier the sheet and the ring go to the nearest water you can see; well inland nothing
happens. Live street map. On Dec 28 a tap on Downtown Brooklyn read "Upper New York Bay". Usage: python3 tests/land_taps.py standard|chart"""
import asyncio, base64, math, pathlib, sys
sys.path.insert(0, 'tests')
from live import open_app, serve_chart
from playwright.async_api import async_playwright
BASE, OUT = sys.argv[1] if len(sys.argv) > 1 else 'standard', pathlib.Path('tests/out/arrows')
# what is tapped, where, at which zoom, and what should happen: 'none' nothing at all, 'move' to the nearest water, 'here' that very spot
TAPS = [
    ('Downtown Brooklyn, a street well inland', -73.9871, 40.6907, 13.6, 'none'), ('Downtown Brooklyn, close in', -73.9871, 40.6907, 16, 'none'), ('Downtown Brooklyn, zoomed out', -73.9871, 40.6907, 11, 'none'),
    ('Times Square', -73.9855, 40.7580, 14.4, 'none'), ('the lake in Central Park', -73.9725, 40.7760, 15.6, 'none'), ('the middle of Governors Island', -74.0158, 40.6893, 16, 'none'), ('a runway in the middle of JFK', -73.7800, 40.6430, 14.4, 'none'),
    ('Pier 45, a pier on the Hudson', -74.0125, 40.7331, 16, 'move'), ('Pier 45, the same pier less close in', -74.0125, 40.7331, 14.4, 'move'), ('South Street, on the shore', -74.0027, 40.7059, 15.6, 'move'), ('South Street, zoomed out', -74.0027, 40.7059, 12.6, 'move'),
    ('Liberty Island', -74.0452, 40.6898, 15.6, 'move'), ('the bank of the Gowanus Canal', -73.9880, 40.6766, 16.4, 'move'), ('the bank of Newtown Creek', -73.9440, 40.7372, 15.6, 'move'),
    ('the Upper Bay', -74.0400, 40.6700, 13.6, 'here'), ('the East River under Brooklyn Bridge', -73.9966, 40.7060, 15.6, 'here'), ('the Hudson at Alpine, filed as a lake', -73.9123, 40.9452, 14.4, 'here'), ('Newtown Creek itself', -73.9455, 40.7383, 16.4, 'any'),
]
# what the street map draws topmost at a point, of its water and everything that stands on it (bridges aside)
TOP = """window.__top=(()=>{const m=window.__mwt.getMap(),ls=m.getStyle().layers.filter(l=>!l.id.startsWith('hc-')&&l.type==='fill'),w=ls.filter(l=>l['source-layer']==='water').map(l=>l.id),d=ls.filter(l=>['building','aeroway','landcover','transportation'].includes(l['source-layer'])).map(l=>l.id);
  return (x,y)=>{const f=m.queryRenderedFeatures([x,y],{layers:[...w,...d]}).filter(q=>q.properties.class!=='bridge');return !!f[0]&&w.includes(f[0].layer.id)}})();window.__what=(x,y)=>window.__mwt.getMap().queryRenderedFeatures([x,y]).filter(q=>q.layer.type==='fill').map(q=>q.layer.id+' '+(q.properties.class||'')+' '+(q.properties.brunnel||'')).slice(0,6);true"""
NOW = """()=>{const M=window.__mwt,S=M.S,m=M.getMap(),f=S.focus,t=(q)=>document.querySelector(q).textContent,r=document.querySelector('.mk.water'),b=r&&r.getBoundingClientRect(),q=f&&m.project([f.lon,f.lat]);
  return {f:f&&{kind:f.kind,lat:f.lat,lon:f.lon},name:t('#loc-name'),sub:t('#loc-sub'),px:q&&[q.x,q.y],wet:q&&window.__top(q.x,q.y),what:q&&window.__what(q.x,q.y),ring:b&&[b.left+b.width/2,b.top+b.height/2],top:document.querySelector('#sheet').getBoundingClientRect().top}}"""
bad = []
def ok(what, good, more=''): print('ok  ' if good else 'BAD ', what, '|', more, flush=True); bad.append(what) if not good else None
def metres(a, b, c, d): return math.hypot((a - c) * 111120, (b - d) * 111120 * math.cos(math.radians(a)))

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True, is_mobile=True); pg = await ctx.new_page()
        if BASE == 'chart': await serve_chart(pg)
        await open_app(pg, 9000); await pg.evaluate("(b)=>window.__mwt.set({sheet:'partial',base:b})", BASE); await pg.wait_for_timeout(5000); await pg.evaluate(TOP)
        ok(f'the map is drawn as {BASE}', await pg.evaluate("window.__mwt.S.base") == BASE and (BASE != 'chart' or await pg.evaluate("window.__mwt.chartStatus()") == 'ok'))
        async def tap(lon, lat, z):
            """Tap that very spot. Arrows, launches and the buttons take their own taps, so they are out of the way while this one lands."""
            await pg.evaluate("([lon,lat,z])=>{const m=window.__mwt.getMap();m.jumpTo({center:[lon,lat],zoom:z,bearing:0})}", [lon, lat, z]); await pg.wait_for_timeout(600)
            try: await pg.wait_for_function("(()=>{const m=window.__mwt.getMap();return m.loaded()&&m.areTilesLoaded()})()", timeout=40000)
            except Exception: print('  (map still loading after 40 s)')
            await pg.wait_for_timeout(1500); x, y = await pg.evaluate("([lo,la])=>{const q=window.__mwt.getMap().project([lo,la]);return [q.x,q.y]}", [lon, lat])
            css = await pg.add_style_tag(content='.mk{pointer-events:none!important}'); await pg.touchscreen.tap(x, y); await pg.wait_for_timeout(900); s = await pg.evaluate(NOW); await css.evaluate('e=>e.remove()'); return s, (x, y)
        s,(x,y)=await tap(-74.0027, 40.7059, 12.6); print(s,x,y)
        print(await pg.evaluate("""([x,y])=>{const m=window.__mwt.getMap(),o=[];for(let b=y-16;b<=y+30;b+=2){let r='';for(let a=x-24;a<=x+40;a+=2){const f=m.queryRenderedFeatures([a,b]).filter(q=>q.layer.type==='fill');r+=f[0]?(f[0].layer.id[0]+(f[0].layer['source-layer']||'?')[0]):'..'}o.push((b-y).toFixed(0).padStart(4)+' '+r)}return o.join('\\n')}""",[x,y]))
        print(await pg.evaluate("""()=>JSON.stringify(window.__mwt.getMap().queryRenderedFeatures([197,251]).map(q=>[q.layer.id,q.layer.type,q.properties.class]))"""))
        sh=await pg.screenshot(type='png',clip={'x':x-60,'y':y-50,'width':140,'height':110}); t=base64.b64encode(sh).decode()
        for i in range(0,len(t),4000): print(f'PICTURE z {i//4000:03d} {t[i:i+4000]}')
        await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
