"""Dragging the Nautical Chart (owner, Dec 29: "A bit slow"): the map is drawn lighter while a finger moves it and in full when it rests, the drag is
not cut short, and nothing on the map is different afterwards. The Standard street map is not drawn twice. Fixture data.
Needs MWT_CHART_FILE. Run: python3 tests/drag_light_test.py"""
import asyncio, os, sys
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright
FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)
STATE = "(()=>{const m=window.__mwt.getMap(),c=m.getCanvas(),r=m.getCenter();return {w:c.width/c.clientWidth,x:r.lng,y:r.lat,z:m.getZoom(),ratio:m.getPixelRatio()}})()"
SEEN = "(()=>{const m=window.__mwt.getMap(),l=m.getStyle().layers,h=l.findIndex(x=>x.id.startsWith('hc-')),s=(h<0?l:l.slice(0,h)).filter(x=>!x.id.startsWith('base-')&&x.id!=='sup'&&x.id!=='measure'),on=x=>(x.layout||{}).visibility!=='none';return {all:s.filter(on).length,water:s.filter(x=>on(x)&&x['source-layer']==='water'&&x.type!=='symbol').length,road:s.filter(x=>on(x)&&x['source-layer']==='transportation'&&x.type==='line').length}})()"
async def drag(pg, look):
    await pg.mouse.move(200, 300); await pg.mouse.down(); out = None
    for i in range(1, 13):
        await pg.mouse.move(200 - i * 8, 300 - i * 10); await pg.wait_for_timeout(35)
        if i == 9: out = await pg.evaluate(look)
    await pg.wait_for_timeout(250); await pg.mouse.up(); return out
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=3, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await F.install(pg); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(4500)
        st = await pg.evaluate(SEEN); s0 = await pg.evaluate(STATE); mid = await drag(pg, STATE); check('Standard is drawn in full while it is dragged, as before', abs(mid['w'] - 3) < .02, mid)
        await pg.evaluate("window.__mwt.set({base:'chart'})"); await pg.wait_for_timeout(4000)
        ch = await pg.evaluate(SEEN); check('Nautical Chart: the roads of the Standard map underneath are put away', ch['road'] == 0 and ch['all'] < st['all'], (st, ch)); check('its water stays, for placing arrows', ch['water'] == st['water'], (st, ch))
        a = await pg.evaluate(STATE); check('at rest the chart is drawn in full', abs(a['w'] - 3) < .02, a)
        mid = await drag(pg, STATE); check('lighter while a finger moves it', 1.9 < mid['w'] < 2.1, mid); check('the drag goes on', abs(mid['y'] - a['y']) > .0005, (a, mid))
        await pg.wait_for_timeout(1500); z = await pg.evaluate(STATE); check('in full again once it rests', abs(z['w'] - 3) < .02 and z['ratio'] == 3, z)
        k = 512 * 2 ** a['z'] / 360; moved = (z['x'] - a['x']) * k; check('the map went as far as the finger', 80 < moved < 130, moved)
        await pg.evaluate("window.__mwt.set({base:'standard'})"); await pg.wait_for_timeout(1200); back = await pg.evaluate(SEEN); check('Standard has all its layers back', back == st, (st, back))
        check('no page errors', not errs, errs); await b.close()
    print(f"{len(FAILS)} failed: {FAILS}" if FAILS else 'all checks passed'); return bool(FAILS)
sys.exit(asyncio.run(main()))
