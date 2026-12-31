"""Nautical Chart (MWT-039, brought into the app Dec 26, MWT-061): choosing Nautical Chart in Layers shows the MWT
hybrid chart (NOAA ENC vector over a muted street map), not NOAA's chart images. Standard and Satellite hide it.
Fixture data. Needs MWT_CHART_FILE (the chart .pmtiles) for the drawn-chart checks.
Run: python3 tests/hybrid_chart_test.py"""
import asyncio, base64, functools, http.server, sys, os, threading
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)

STATE = """(()=>{const m=window.__mwt.getMap(); const ls=m?m.getStyle().layers:[]; const hc=ls.filter(l=>l.id.startsWith('hc-'));
  return {n: hc.length, vis: hc.filter(l=>(l.layout||{}).visibility==='visible').length, raster: ls.filter(l=>/^base-chart/.test(l.id)).length,
    chart: window.__mwt.chartStatus(), nav: /not for navigation/i.test([...document.querySelectorAll('body *')].filter(e=>e.children.length<3&&e.offsetParent!==null&&e.getBoundingClientRect().bottom<200).map(e=>e.innerText||'').join(' ')),
    line: document.querySelector('#depth').hidden?null:document.querySelector('#depth').innerText.trim(), net: document.querySelector('#net').hidden?null:document.querySelector('#net').innerText.trim(),
    sup: ls.findIndex(l=>l.id==='sup'), lastHc: ls.map(l=>l.id).lastIndexOf(hc.length?hc[hc.length-1].id:'-')}})()"""

def serve():
    """The app from a small web server, as on a phone. A page opened as a file lost what it had saved in about 1 of 4 reloads, in the test browser
    itself and with no app code involved (Dec 28), so 'closed once, it stays closed' could fail for no reason."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory='.')); threading.Thread(target=s.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{s.server_port}/index.html'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        noaa = []; pg.on('request', lambda r: noaa.append(r.url) if 'charttools.noaa.gov' in r.url else None)
        await F.install(pg); await pg.goto(serve() + '#explore'); await pg.wait_for_timeout(4500)
        s = await pg.evaluate(STATE)
        check('Standard: no chart layers built yet (built on first use)', s['n'] == 0, s)
        check('no NOAA chart image layer in the app any more', s['raster'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(7500)  # its land color comes last, once its shapes are in: the sample street map sends none, and it waits 6 s at most
        s = await pg.evaluate(STATE)
        drawn = bool(os.environ.get('MWT_CHART_FILE'))
        if drawn:
            check('Nautical Chart: hybrid chart layers built and visible', s['n'] > 30 and s['vis'] == s['n'] and s['chart'] == 'ok', s)
            check("chart sits below the app's own overlays (arrows, markers)", s['sup'] > s['lastHc'] >= 0, s)
        else:
            check('without the chart library: status says so, no crash', s['chart'] != 'ok', s)
        LINE = 'Depths in feet at low water (MLLW)'
        check('Nautical Chart: the depth line shows at the top, only with the chart drawn (owner, Dec 28)', s['line'] == (LINE if drawn else None), s)
        check('no "Not for navigation" over the map', not s['nav'], s)
        if drawn:
            # the notice goes first, and the two never show together
            await pg.evaluate("(()=>{const M=window.__mwt,S=M.S,c=M.getMap().getCenter(),s=[...S.cst].sort((a,b)=>Math.hypot(a.lon-c.lng,a.lat-c.lat)-Math.hypot(b.lon-c.lng,b.lat-c.lat))[0];window.__s=s.id;S.cgone[s.id]=M.dayStart();M.set({})})()"); await pg.wait_for_timeout(300)
            s = await pg.evaluate(STATE); check('a missing reading: its notice shows alone, without the depth line', s['net'] and s['line'] is None, s)
            print('PICTURE notice', base64.b64encode(await pg.screenshot(type='jpeg', quality=45, clip={'x': 0, 'y': 0, 'width': 393, 'height': 130})).decode())
            await pg.click('#net .tx'); await pg.wait_for_timeout(300); s = await pg.evaluate(STATE)
            check('with the notice closed, the depth line takes its place', s['net'] is None and s['line'] == LINE, s)
            await pg.evaluate("(()=>{const M=window.__mwt;delete M.S.cgone[window.__s];M.set({})})()")
            hit = await pg.evaluate("(()=>{const b=document.querySelector('#depth .tx'),r=b.getBoundingClientRect(),g=-parseFloat(getComputedStyle(b,'::after').top);return [r.width+2*g,r.height+2*g,b.getAttribute('aria-label')]})()")
            check('its X has a finger-sized target and a name', hit[0] >= 44 and hit[1] >= 44 and hit[2], hit)
            print('PICTURE depth line', base64.b64encode(await pg.screenshot(type='jpeg', quality=45, clip={'x': 0, 'y': 0, 'width': 393, 'height': 130})).decode())  # small, so the top of the map can be looked at from the log
            # beyond the area our chart covers there are no depths, and the line says so (owner, Dec 30: "Build both")
            NONE, away, home = 'No chart depths here yet', '([x,y])=>window.__mwt.getMap().jumpTo({center:[x,y]})', await pg.evaluate("window.__mwt.getMap().getCenter().toArray()")
            for name, spot, says in (('Montauk', [-71.94, 41.05], NONE), ('just east of the chart', [-73.40, 41.00], NONE), ('just inside it', [-73.75, 40.80], LINE), ('Montauk again', [-71.94, 41.05], NONE)):
                await pg.evaluate(away, spot); await pg.wait_for_timeout(800); s = await pg.evaluate(STATE); check(f'the line at the top, {name}: {says}', s['line'] == says, s)
            await pg.click('#c-layers'); await pg.wait_for_timeout(400); t = await pg.evaluate("document.querySelector('#l-chart').innerText"); check('and Layers says the same there', t == NONE, t); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
            await pg.click('#depth .tx'); await pg.wait_for_timeout(300); s = await pg.evaluate(STATE); check('its X closes it', s['line'] is None, s)
            await pg.evaluate(away, home); await pg.wait_for_timeout(800); s = await pg.evaluate(STATE); check('back in New York, the line on what the depths mean is still there', s['line'] == LINE, s)
            await pg.click('#depth .tx'); await pg.wait_for_timeout(300); s = await pg.evaluate(STATE); check('the X closes it', s['line'] is None, s)
            await pg.reload(); await pg.wait_for_timeout(4500); await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(7500)
            s = await pg.evaluate(STATE); check('closed once, it stays closed the next time the app opens', s['chart'] == 'ok' and s['line'] is None, s)
        await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.wait_for_timeout(1200)
        s = await pg.evaluate(STATE)
        check('Satellite hides the chart', s['vis'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(1200)
        s = await pg.evaluate(STATE)
        check('Standard hides the chart', s['vis'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(7500)
        s = await pg.evaluate(STATE)
        check('choosing Nautical Chart again reuses the layers (no duplicates)', (not drawn) or (s['vis'] == s['n'] and s['n'] < 400), s)
        check('NOAA chart image service never requested', not noaa, noaa[:2])
        await pg.click('#c-layers'); await pg.wait_for_timeout(400)
        thumb = await pg.evaluate("(()=>{const i=[...document.querySelectorAll('#ov-layers img')].find(x=>x.src.startsWith('data:image/jpeg')); return i?i.src.length:0})()")
        check('Layers: Nautical Chart thumbnail is the built-in hybrid chart picture', thumb > 1000, thumb)
        note = "(document.querySelector('#l-chart')||{innerText:null}).innerText"
        t = await pg.evaluate(note)
        check('Layers: with Nautical Chart on, what the depths mean', t == ('Depths in feet at low water (MLLW)' if drawn else None), t)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(500)
        t = await pg.evaluate(note); check('Layers: the chart note is not there with Standard', t is None, t)
        check('no page errors', not errs, errs)
        await b.close()
    print('\nall checks passed' if not FAILS else f'\n{len(FAILS)} failed')
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
