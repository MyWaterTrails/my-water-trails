"""Opens the built app for the live tests. The map library comes with the page, so the public site it used to come from is blocked
here. The street map still comes from its own site; the app asks for it again by itself, so the page is opened once, never again."""
import os, pathlib, sys

APP = pathlib.Path('index.html').resolve().as_uri() + '#explore'

async def open_app(pg, wait=12000, url=APP, place=True, seen=True):
    await pg.route('https://cdn.jsdelivr.net/**', lambda r: r.abort())
    if seen: await pg.add_init_script("try{localStorage.setItem('mwt14-intro','1')}catch(e){}")  # the intro screen was answered before
    if place: await pg.add_init_script('''try{if(!localStorage.getItem('mwt14-ref'))localStorage.setItem('mwt14-ref','"pier-4-beach"')}catch(e){}''')  # with Pier 4 Beach
    await pg.goto(url); await pg.wait_for_timeout(wait)
    try: await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.getMap().getLayer('sup')", timeout=120000)
    except Exception: sys.exit('the map did not start within two minutes: ' + str(await pg.evaluate("document.querySelector('#map-status')?.innerText||'no message'")))
    return pg

async def serve_chart(pg):
    """The published chart file, read from disk in byte ranges: a page opened from a file cannot read it from its own site."""
    data = pathlib.Path(os.environ['MWT_CHART_FILE']).read_bytes()
    async def chart(route):
        h = {'Access-Control-Allow-Origin': '*', 'Accept-Ranges': 'bytes', 'Content-Type': 'application/octet-stream'}; r = route.request.headers.get('range')
        if not r: return await route.fulfill(status=200, headers=h, body=data)
        a, z = r.split('=', 1)[1].split('-'); a = int(a); z = min(int(z) if z else len(data) - 1, len(data) - 1); h['Content-Range'] = f'bytes {a}-{z}/{len(data)}'
        await route.fulfill(status=206, headers=h, body=data[a:z + 1])
    await pg.route('https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/**', chart)
