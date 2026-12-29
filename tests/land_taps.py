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
  const at=(x,y)=>m.queryRenderedFeatures([x,y],{layers:[...w,...d]}).filter(q=>q.properties.class!=='bridge');
  return (x,y)=>{let f=at(x,y);if(!f.length)f=at(x+.4,y+.3); /* now and then the map library answers nothing at all for one exact pixel in plain water */ return !!f[0]&&w.includes(f[0].layer.id)}})();window.__what=(x,y)=>window.__mwt.getMap().queryRenderedFeatures([x,y]).filter(q=>q.layer.type==='fill').map(q=>q.layer.id+' '+(q.properties.class||'')+' '+(q.properties.brunnel||'')).slice(0,6);true"""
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
        for what, lon, lat, z, want in TAPS:
            await pg.evaluate("window.__mwt.set({focus:null})"); await pg.wait_for_timeout(200); s, (x, y) = await tap(lon, lat, z); f = s['f']; more = f"{s['name']} · {s['sub']}"
            if want == 'none': ok(f'{what}, zoom {z}: nothing is selected, and there is no ring', f is None and s['ring'] is None, more); continue
            if not f: ok(f'{what}, zoom {z}: goes to the water', False, 'nothing selected'); continue
            d = metres(lat, lon, f['lat'], f['lon']); far = min(500, max(150, 24 * 78271.5 * math.cos(math.radians(lat)) / 2 ** z)); more += f" · {d:.0f} m from the tap"
            if want == 'here': ok(f'{what}, zoom {z}: stays on that very spot', d < 3, more)
            else:
                if want == 'move': ok(f'{what}, zoom {z}: goes to the water, no farther than {far:.0f} m', 1 < d <= far * 1.03, more)
                if 'pier' in what: ok(f'{what}, zoom {z}: to the water beside the pier, not off its end', d < 45, more)
                ok(f'{what}, zoom {z}: that is on the water, as the map draws it', s['wet'], more if s['wet'] else [more, s['what']])
                ok(f'{what}, zoom {z}: in sight above the sheet', 0 < s['px'][0] < 393 and 0 < s['px'][1] < s['top'], s['px'])
            ok(f'{what}, zoom {z}: the ring is on the spot the sheet is about', s['ring'] and math.hypot(s['ring'][0] - s['px'][0], s['ring'][1] - s['px'][1]) < 2 and f"{f['lat']:.4f}" in s['sub'], [s['ring'], s['px']])
        # something selected stays selected when the next tap is well inland
        await tap(-74.0400, 40.6700, 13.6); was = await pg.evaluate("[window.__mwt.S.focus&&window.__mwt.S.focus.id,document.querySelector('#loc-name').textContent,document.querySelector('#loc-sub').textContent]"); await tap(-73.9871, 40.6907, 13.6)
        now = await pg.evaluate("[window.__mwt.S.focus&&window.__mwt.S.focus.id,document.querySelector('#loc-name').textContent,document.querySelector('#loc-sub').textContent]"); ok('a tap well inland leaves the sheet as it was', now == was and was[0], [was, now])
        # a tap still closes an open card, wherever it lands
        await pg.evaluate("window.__mwt.set({focus:null})"); await pg.evaluate("document.querySelector('.mk.place').click()"); await pg.wait_for_timeout(500); shown = await pg.is_visible('#ov-place'); await pg.evaluate("window.__mwt.getMap().fire('click',{lngLat:{lng:-73.9871,lat:40.6907},point:{x:200,y:200},originalEvent:{}})"); await pg.wait_for_timeout(500)
        ok('a tap on land still closes an open card', shown and not await pg.is_visible('#ov-place'))
        # a tap made while the street map is still on its way waits for it
        async def late(r): await asyncio.sleep(3); await r.continue_()
        await pg.route('**/*.pbf', late); await pg.evaluate("window.__mwt.set({focus:null});window.__mwt.getMap().jumpTo({center:[-73.7700,40.8000],zoom:15.2})"); await pg.wait_for_timeout(700)
        x, y = await pg.evaluate("(()=>{const q=window.__mwt.getMap().project([-73.7700,40.8000]);return [q.x,q.y]})()"); await pg.add_style_tag(content='.mk{pointer-events:none!important}'); await pg.touchscreen.tap(x, y); await pg.wait_for_timeout(9000); s = await pg.evaluate(NOW); ok('a tap made before the street map is there is answered once it is', bool(s['f']) and s['wet'], f"{s['name']} · {s['sub']}")
        await pg.unroute('**/*.pbf')
        # pictures for a reviewer who can open only the log
        if BASE == 'standard':
            for n, (lon, lat, z) in {'land-inland': (-73.9871, 40.6907, 13.6), 'land-pier': (-74.0125, 40.7331, 15.6)}.items():
                await pg.evaluate("window.__mwt.set({focus:null})"); await tap(lon, lat, z); await pg.wait_for_timeout(9000)
                t = base64.b64encode(await pg.screenshot(type='jpeg', quality=60, scale='css' if n != 'land-inland' else 'device')).decode()
                for i in range(0, len(t), 4000): print(f'PICTURE {n} {i // 4000:03d} {t[i:i + 4000]}')
        await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
