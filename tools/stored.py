"""The stored Satellite photo: is it the same file, may the app read it, and does the app draw it? Usage: stored.py page-commit app-commit"""
import asyncio, hashlib, io, pathlib, sys, urllib.request
from PIL import Image
from playwright.async_api import async_playwright
URL = 'https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-even-photo-nyc-hudson-sound-v1.pmtiles'; HACK = 'https://raw.githack.com/MyWaterTrails/my-water-trails/'
KEEP = pathlib.Path('tests/out/keep'); KEEP.mkdir(parents=True, exist_ok=True); bad = []
def ok(n, c, got=''): print(('PASS ' if c else 'FAIL ') + n, got, flush=True); c or bad.append(n)
def get(h): return urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0', **h}), timeout=120)
d = get({}).read(); mine = open(sys.argv[3], 'rb').read()
ok('the stored photo is the same file, byte for byte', d == mine, f'{len(d)} bytes, {hashlib.sha256(d).hexdigest()}')
r = get({'Origin': 'https://raw.githack.com', 'Range': 'bytes=0-16383'}); ok('it hands out parts, to the test page', r.status == 206 and r.headers.get('Access-Control-Allow-Origin') in ('*', 'https://raw.githack.com') and r.read() == mine[:16384], [r.status, r.headers.get('Access-Control-Allow-Origin')])
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for name, page in (('pull request', sys.argv[2] + '/index.html'), ('with 14 and the new start', sys.argv[1] + '/preview/next.html')):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', has_touch=True); pg = await ctx.new_page(); errs = []; got = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('response', lambda r: got.append(r.status) if 'mwt-even-photo' in r.url else None); pg.on('requestfailed', lambda r: got.append(r.failure) if 'mwt-even-photo' in r.url and 'ABORTED' not in str(r.failure) else None)
            await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}"); await pg.goto(HACK + page, timeout=90000); await pg.wait_for_timeout(5000)
            if not await pg.evaluate("!!window.__mwt"):   # the test page's host did not hand out the page: the same page, at the same address, from GitHub
                print('the page host answered with:', (await pg.title())[:80], (await pg.inner_text('body'))[:160].replace('\n', ' '), flush=True)
                body = urllib.request.urlopen('https://raw.githubusercontent.com/MyWaterTrails/my-water-trails/' + page, timeout=60).read(); await pg.route(HACK + '**', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=body)); await pg.goto(HACK + page, timeout=90000)
            await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('base-satellite-usgs')", timeout=90000); await pg.wait_for_timeout(4000); await pg.evaluate("window.__mwt.set({base:'satellite'})")
            for n, q in (('stamford', [-73.49, 40.985, 10.6]), ('bay', [-74.03, 40.545, 11]), ('hudson', [-73.965, 41.37, 11.6]), ('close', [-74.03, 40.52, 13.2])):
                await pg.evaluate("([a,b,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:[a,b],zoom:z,duration:200,essential:true},{originalEvent:{}})})", q)
                try: await pg.wait_for_function("window.__mwt.getMap().areTilesLoaded()", timeout=60000)
                except Exception: print('not everything loaded in 60 s at', n)
                await pg.wait_for_timeout(3000); await pg.screenshot(path=str(KEEP / f'stored-{name[0]}-{n}.jpg'), type='jpeg', quality=85)
            ok(name + ': the photo comes from storage, every request answered', len(got) > 5 and all(s == 206 for s in got), [len(got), sorted(set(map(str, got)))]); ok(name + ': no errors on the page', not errs, errs[:3]); await ctx.close()
        await b.close()
asyncio.run(main()); sys.exit(1 if bad else 0)
