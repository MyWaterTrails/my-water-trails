"""What the map looks like from its very first frame (owner, Dec 29: "an underlying map loaded first"). Every frame the map draws is read, and
the street map's own colors must never be in one, for each of the three saved map types, on a slow connection.
Usage: python3 tests/first_colors.py                             sample street map and sample data, no network
       python3 tests/first_colors.py standard|satellite|chart [page.html]     the real maps, slowed down (needs network)"""
import asyncio, base64, json, os, pathlib, sys, time
sys.path.insert(0, 'tests')
from playwright.async_api import async_playwright

ARGS = ['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader']
# reads the drawing right after each frame, while it is still there: the share of the map in each color
WATCH = r"""(()=>{const own=HTMLCanvasElement.prototype.getContext,frame=window.requestAnimationFrame.bind(window);let gl=null,cv=null,px=null,last=0;const F=window.__frames=[],t0=performance.now();
 HTMLCanvasElement.prototype.getContext=function(k,...a){const c=own.call(this,k,...a);if(c&&/webgl/.test(k)&&this.className.includes('maplibregl')){gl=c;cv=this}return c};
 const C={theirs:[158,189,255],road:[255,204,136],road2:[255,238,170],water:[48,102,134],pale:[211,232,246],land:[229,234,229],chartland:[218,217,202]};
 function look(){const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight;if(!w||gl.getParameter(gl.FRAMEBUFFER_BINDING))return;if(!px||px.length!==w*h*4)px=new Uint8Array(w*h*4);gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,px);
  const n={any:0};for(const k in C)n[k]=0;let all=0;for(let y=4;y<h;y+=8)for(let x=4;x<w;x+=8){const i=(y*w+x)*4;all++;if(!px[i+3])continue;n.any++;for(const k in C){const c=C[k];if(Math.abs(px[i]-c[0])<5&&Math.abs(px[i+1]-c[1])<5&&Math.abs(px[i+2]-c[2])<5)n[k]++}}
  const r={t:Math.round(performance.now()-t0)};for(const k in n)r[k]=Math.round(1000*n[k]/all)/10;if(r.any&&F.length<4000)F.push(r)}
 window.requestAnimationFrame=(f)=>frame((t)=>{f(t);if(gl&&performance.now()-last>25){last=performance.now();try{look()}catch(e){window.__watchError=String(e)}}})})()"""
SAVED = "try{localStorage.setItem('mwt14-intro','1');localStorage.setItem('mwt14-ref','\"pier-4-beach\"');localStorage.setItem('mwt14-base','\"%s\"')}catch(e){}"
FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)

def story(F):
    """The frames in short: a line each time the picture changes."""
    out, was = [], None
    for f in F:
        now = {k: round(v / 10) for k, v in f.items() if k != 't'}
        if now != was: out.append(f"{f['t'] / 1000:.1f} s: " + ', '.join(f'{k} {v}%' for k, v in f.items() if k != 't' and v)); was = now
    return out
def judge(name, F, err):
    check(f'{name}: the frames could be read', len(F) > 3 and not err, (len(F), err))
    bad = [f for f in F if f['theirs'] > 0.1 or f['road'] + f['road2'] > 0.1]; check(f"{name}: the street map's own colors are in none of {len(F)} frames", not bad, bad[:3])

T = 'https://tiles.openfreemap.org/'
TILE = base64.b64decode('GjUKBXdhdGVyEhcSAgAAGAMiDwkAgEAaAP8fgEAAAIAgDxoFY2xhc3MiBwoFcml2ZXIogCB4Aho6Cg50cmFuc3BvcnRhdGlvbhIQEgIAABgCIggJAJARCoBAABoFY2xhc3MiCgoIbW90b3J3YXkogCB4Ag==')  # water over the upper half, one road
STYLE = {'version': 8, 'sources': {'openmaptiles': {'type': 'vector', 'url': T + 'planet'}}, 'layers': [{'id': 'background', 'type': 'background', 'paint': {'background-color': '#f8f4f0'}},
    {'id': 'water', 'type': 'fill', 'source': 'openmaptiles', 'source-layer': 'water', 'paint': {'fill-color': 'rgb(158,189,255)'}}, {'id': 'road_motorway', 'type': 'line', 'source': 'openmaptiles', 'source-layer': 'transportation', 'paint': {'line-color': '#fc8', 'line-width': 18}}]}
INFO = {'tilejson': '3.0.0', 'tiles': [T + 'planet/t/{z}/{x}/{y}.pbf'], 'minzoom': 0, 'maxzoom': 14}

async def sample():
    import fixtures as F
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS)
        async def one(base):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); await F.install(pg)
            await pg.add_init_script(WATCH); await pg.add_init_script(SAVED % base); n = []
            async def street(route):
                u = route.request.url; tile = '.pbf' in u and 'fonts' not in u; await asyncio.sleep(1 if 'styles' in u else 0.4 + 0.5 * len(n) if tile else 0.4); tile and n.append(1)
                try: await route.fulfill(status=200, content_type='application/x-protobuf' if tile else 'application/json', body=TILE if tile else json.dumps(STYLE if 'styles' in u else INFO), headers={'Access-Control-Allow-Origin': '*'})
                except Exception: pass
            await pg.unroute(T + '**'); await pg.route(T + '**', street); await pg.goto(F.BASE + '#explore'); t0 = time.time()
            while time.time() - t0 < 25 and not await pg.evaluate("!!(window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer&&(()=>{try{return window.__mwt.getMap().getLayer('sup')}catch(e){}})())"): await pg.wait_for_timeout(300)
            await pg.wait_for_timeout(8000); fr = await pg.evaluate('window.__frames'); print(f'  {base}:', ' | '.join(story(fr)[:14])); judge(f'Sample map, {base} saved', fr, await pg.evaluate('window.__watchError'))
            wet = [f for f in fr if f['pale' if base == 'chart' else 'water'] > 10]; check(f'Sample map, {base} saved: its water shows in our color', bool(wet), fr[-1:])
            if base == 'chart': check('Sample map, chart saved: the dark Standard water is not there before the chart', not [f for f in fr if f['water'] > 1 and f['t'] < wet[0]['t']] if wet else False, fr[:3])
            await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(1500)
            c = await pg.evaluate("(()=>{const m=window.__mwt.getMap();return [m.getPaintProperty('background','background-color'),m.getPaintProperty('water','fill-color'),m.getPaintProperty('road_motorway','line-color')]})()")
            check(f'Sample map, {base} saved, then Standard chosen: the Standard colors', c == ['#E5EAE5', '#306686', '#FFFFFF'], c); check(f'Sample map, {base} saved: no page errors', not errs, errs); await ctx.close()
        await asyncio.gather(*[one(x) for x in ('standard', 'satellite', 'chart')]); await b.close()

async def live(base, page):
    data = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes() if os.environ.get('MWT_CHART_FILE') else None; pics = pathlib.Path('tests/out/arrows'); pics.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        async def chart(route):
            r = route.request.headers.get('range'); a, z = map(int, r.split('=')[1].split('-')) if r else (0, len(data) - 1); z = min(z, len(data) - 1); await asyncio.sleep(0.6)
            try: await route.fulfill(status=206, body=data[a:z + 1], headers={'Access-Control-Allow-Origin': '*', 'Content-Range': f'bytes {a}-{z}/{len(data)}', 'Access-Control-Expose-Headers': 'Content-Range,ETag', 'ETag': '"t"'})
            except Exception: pass
        if data: await pg.route('**/*.pmtiles', chart)
        await pg.add_init_script(WATCH); await pg.add_init_script(SAVED % base)
        cdp = await ctx.new_cdp_session(pg); await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 200, 'downloadThroughput': 1.6e6 / 8, 'uploadThroughput': 750e3 / 8})
        shots, t0 = [], time.time(); await pg.goto(pathlib.Path(page).resolve().as_uri() + '#explore', wait_until='commit')
        while time.time() - t0 < 45:
            f = str(pics / f'first-{base}-{len(shots):02d}.jpg'); t = round(time.time() - t0, 1)
            try: await pg.screenshot(path=f, type='jpeg', quality=60); shots.append((t, f))
            except Exception: pass
            await pg.wait_for_timeout(500 if t < 15 else 2500)
        fr = await pg.evaluate('window.__frames'); print('\n'.join('  ' + x for x in story(fr)[:60])); print('  shots at', [t for t, _ in shots]); judge(f'Real map, {base} saved', fr, await pg.evaluate('window.__watchError'))
        print('  chart says', await pg.evaluate('window.__mwt.chartStatus()'), '| map says', await pg.evaluate("document.querySelector('#map-status').hidden?null:document.querySelector('#map-status').innerText"))
        c = await pg.evaluate("window.__mwt.getMap().getPaintProperty('water','fill-color')"); check(f'Real map, {base} saved: the map underneath has our water color in the end', c == '#306686', c); check(f'Real map, {base} saved: no page errors', not errs, errs); await b.close()

if __name__ == '__main__':
    asyncio.run(live(sys.argv[1], (sys.argv + ['index.html'])[2]) if len(sys.argv) > 1 else sample()); print(f'{len(FAILS)} failed' if FAILS else 'all passed'); sys.exit(1 if FAILS else 0)
