"""Nautical Chart (MWT-039, brought into the app Dec 26, MWT-061): choosing Nautical Chart in Layers shows the MWT
hybrid chart (NOAA ENC vector over a muted street map), not NOAA's chart images. Standard and Satellite hide it.
Fixture data. Needs MWT_CHART_FILE (the chart .pmtiles) for the drawn-chart checks.
Run: python3 tests/hybrid_chart_test.py"""
import asyncio, sys, os
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)

STATE = """(()=>{const m=window.__mwt.getMap(); const ls=m?m.getStyle().layers:[]; const hc=ls.filter(l=>l.id.startsWith('hc-'));
  return {n: hc.length, vis: hc.filter(l=>(l.layout||{}).visibility==='visible').length, raster: ls.filter(l=>/^base-chart/.test(l.id)).length,
    chart: window.__mwt.chartStatus(), box: /not for navigation|low water/i.test([...document.querySelectorAll('body *')].filter(e=>e.children.length<3&&e.offsetParent!==null&&e.getBoundingClientRect().bottom<200).map(e=>e.innerText||'').join(' ')),
    sup: ls.findIndex(l=>l.id==='sup'), lastHc: ls.map(l=>l.id).lastIndexOf(hc.length?hc[hc.length-1].id:'-')}})()"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        noaa = []; pg.on('request', lambda r: noaa.append(r.url) if 'charttools.noaa.gov' in r.url else None)
        await F.install(pg); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(4500)
        s = await pg.evaluate(STATE)
        check('Standard: no chart layers built yet (built on first use)', s['n'] == 0, s)
        check('no NOAA chart image layer in the app any more', s['raster'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(3500)
        s = await pg.evaluate(STATE)
        drawn = bool(os.environ.get('MWT_CHART_FILE'))
        if drawn:
            check('Nautical Chart: hybrid chart layers built and visible', s['n'] > 30 and s['vis'] == s['n'] and s['chart'] == 'ok', s)
            check("chart sits below the app's own overlays (arrows, markers)", s['sup'] > s['lastHc'] >= 0, s)
        else:
            check('without the chart library: status says so, no crash', s['chart'] != 'ok', s)
        check('no text box over the top of the map (owner, Dec 28)', not s['box'], s)
        await pg.evaluate("window.__mwt.set({base:'satellite'})"); await pg.wait_for_timeout(1200)
        s = await pg.evaluate(STATE)
        check('Satellite hides the chart', s['vis'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(1200)
        s = await pg.evaluate(STATE)
        check('Standard hides the chart', s['vis'] == 0, s)
        await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(1500)
        s = await pg.evaluate(STATE)
        check('choosing Nautical Chart again reuses the layers (no duplicates)', (not drawn) or (s['vis'] == s['n'] and s['n'] < 400), s)
        check('NOAA chart image service never requested', not noaa, noaa[:2])
        await pg.click('#c-layers'); await pg.wait_for_timeout(400)
        thumb = await pg.evaluate("(()=>{const i=[...document.querySelectorAll('#ov-layers img')].find(x=>x.src.startsWith('data:image/jpeg')); return i?i.src.length:0})()")
        check('Layers: Nautical Chart thumbnail is the built-in hybrid chart picture', thumb > 1000, thumb)
        note = "(document.querySelector('#l-chart')||{innerText:null}).innerText"
        t = await pg.evaluate(note)
        check('Layers: with Nautical Chart on, what the depths mean and that it is not for navigation', t == ('NOAA chart · Not for navigation\nDepths in feet at low water (MLLW)' if drawn else None), t)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(500)
        t = await pg.evaluate(note); check('Layers: the chart note is not there with Standard', t is None, t)
        check('no page errors', not errs, errs)
        await b.close()
    print('\nall checks passed' if not FAILS else f'\n{len(FAILS)} failed')
    sys.exit(1 if FAILS else 0)

asyncio.run(main())
