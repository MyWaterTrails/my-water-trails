"""Does the map start by itself, and does "Map unavailable" show only when it really can't? (owner, Dec 27: "The map has to work or the
app fails"). The site the map library used to come from is blocked throughout. Sample street map and sample data, no network.
Run: python3 tests/map_start_test.py"""
import asyncio, json, sys, time
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

FAILS = []
def check(name, ok, got=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  (got {got!r})'))
    if not ok: FAILS.append(name)

T = 'https://tiles.openfreemap.org/'
STYLE = {'version': 8, 'sources': {'openmaptiles': {'type': 'vector', 'url': T + 'planet'}}, 'layers': [{'id': 'background', 'type': 'background', 'paint': {'background-color': '#dfe7ea'}}, {'id': 'water', 'type': 'fill', 'source': 'openmaptiles', 'source-layer': 'water', 'paint': {'fill-color': '#9cf'}}]}
INFO = {'tilejson': '3.0.0', 'tiles': [T + 'planet/t/{z}/{x}/{y}.pbf'], 'minzoom': 0, 'maxzoom': 14}
STATE = "(()=>{const m=window.__mwt&&window.__mwt.getMap(),s=document.querySelector('#map-status');return {drawn:!!(m&&m.getLayer&&(()=>{try{return m.getLayer('sup')}catch(e){return false}})()),says:s.hidden?null:s.innerText,arrows:document.querySelectorAll('.mk.cur').length}})()"

async def start(b, how, seconds, until=None):
    """Opens the app while how(part) says what becomes of 'style', 'info' and 'tile'. Returns what the page said each half second."""
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs, asked, t0 = [], [], time.time()
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('request', lambda r: 'jsdelivr' in r.url and asked.append(r.url)); await F.install(pg)
    async def street(route):
        u = route.request.url; part = 'style' if 'styles' in u else 'tile' if '.pbf' in u else 'info'; do = how(part, time.time() - t0, u)
        if isinstance(do, (int, float)) and do: await asyncio.sleep(do); do = True
        try:
            if do is not True: await route.abort()
            elif part == 'tile': await route.fulfill(status=200, content_type='application/x-protobuf', body=b'', headers={'Access-Control-Allow-Origin': '*'})
            else: await route.fulfill(status=200, content_type='application/json', body=json.dumps(STYLE if part == 'style' else INFO), headers={'Access-Control-Allow-Origin': '*'})
        except Exception: pass
    await pg.unroute('https://tiles.openfreemap.org/**'); await pg.route('https://tiles.openfreemap.org/**', street); await pg.goto(F.BASE + '#explore'); log = []
    while time.time() - t0 < seconds:
        s = await pg.evaluate(STATE); log.append((round(time.time() - t0, 1), s))
        if until and until(s): break
        await pg.wait_for_timeout(500)
    return ctx, pg, log, errs, asked

says = lambda log: [(t, s['says']) for t, s in log if s['says']]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        drawn = lambda s: s['drawn'] and s['arrows'] > 0
        async def case(name, how, seconds, until, *tests):
            ctx, pg, log, errs, asked = await start(b, how, seconds, until); last = log[-1][1]; print(f'  {name}: {log[-1][0]} s, first said {(says(log) or [None])[0]}')
            for what, fn in tests: check(f'{name}: {what}', fn(log, last), log[-3:] if len(log) > 3 else log)
            check(f'{name}: no page errors', not errs, errs); check(f'{name}: nothing asked of the old library site', not asked, asked); await ctx.close()
        fine = ('the map draws with its arrows', lambda log, s: drawn(s)); quiet = ('never says Map unavailable', lambda log, s: not says(log))
        await asyncio.gather(
            case('Everything arrives', lambda part, t, u: True, 30, drawn, fine, quiet),
            case('Slow connection, 20 seconds for the first file', lambda part, t, u: 20 if part == 'style' else True, 60, drawn, fine, quiet),
            case('One street map tile lost', (lambda gone: lambda part, t, u: not (part == 'tile' and (gone.add(u) or True) and u == sorted(gone)[0] and len(gone) == 1))(set()), 40, drawn, fine, quiet),
            case('Refused once, then fine', (lambda n: lambda part, t, u: part != 'style' or bool(n.append(1) or len(n) > 1))([]), 40, drawn, fine, quiet),
            case('Street map refused for 14 seconds', lambda part, t, u: t > 14, 60, drawn, ('says Map unavailable meanwhile', lambda log, s: any('Map unavailable' in x for _, x in says(log))), fine, ('the message is gone once the map draws', lambda log, s: s['says'] is None)),
            case('Street map index refused', lambda part, t, u: part != 'info', 14, None, ('says Map unavailable', lambda log, s: 'Map unavailable' in (s['says'] or '')), ('no blank map with arrows', lambda log, s: s['arrows'] == 0)),
            case('Every street map tile lost', lambda part, t, u: part != 'tile', 75, lambda s: s['says'], ('says Map unavailable', lambda log, s: 'Map unavailable' in (s['says'] or '')), ('no blank map with arrows', lambda log, s: s['arrows'] == 0)))
        # a browser that cannot draw maps at all: the message shows and the conditions below still load
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script("const g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(k,...a){return /webgl/.test(k)?null:g.call(this,k,...a)}")
        await F.install(pg); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(8000); s = await pg.evaluate(STATE); dock = await pg.evaluate("document.querySelector('#dock').innerText")
        check('No map drawing in this browser: says Map unavailable', 'Map unavailable' in (s['says'] or ''), s); check('No map drawing in this browser: the readings still load', 'kt' in dock and '°' in dock, dock); check('No map drawing in this browser: no page errors', not errs, errs)
        await b.close()
    print(f'{len(FAILS)} failed' if FAILS else 'all passed'); sys.exit(1 if FAILS else 0)

if __name__ == '__main__': asyncio.run(main())
