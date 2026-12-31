"""The full map on a phone (owner, Dec 31): no bottom navigation, the place's name beside More, the time and the slider clear of the home bar.
Fixture data only (see fixtures.py).
Usage: python3 tests/full_map_test.py
       python3 tests/full_map_test.py pictures [page]   live map and data, in tests/out/arrows and in the log; page: another build's index.html, to compare"""
import asyncio, base64, json, pathlib, sys, urllib.request
sys.path.insert(0, 'tests')
import fixtures as F
from overlap import OVER
from playwright.async_api import async_playwright

PHONES = [(360, 780, 0), (375, 667, 0), (375, 812, 34), (393, 852, 34), (393, 670, 0), (402, 874, 34), (430, 932, 34)]  # width, height, home bar
bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + ('' if good else f'  [{seen}]'), flush=True)
    if not good: bad.append(name)

LOOK = """()=>{const q=s=>document.querySelector(s),b=s=>{const e=q(s);if(!e||!e.offsetParent)return null;const r=e.getBoundingClientRect();return {l:r.left,r:r.right,t:r.top,b:r.bottom,m:(r.top+r.bottom)/2}};
  const n=q('#nav'),nr=n.getBoundingClientRect(),hit=document.elementFromPoint((nr.left+nr.right)/2,Math.min(innerHeight-1,nr.top+30));
  const top=q('#sheet').getBoundingClientRect().top,tap=(id)=>{const e=q(id);if(!e||!e.offsetParent)return null;const r=e.getBoundingClientRect(),x=(r.left+r.right)/2;let a=null,z=null;for(let y=Math.floor(top)-20;y<innerHeight;y++){const h=document.elementFromPoint(x,y+.5);if(h&&h.closest(id)){a??=y;z=y+1}}return a==null?null:[a-top,z-top]};
  const say=q('#t-place'),cut=say.querySelector('[aria-hidden]');
  return {state:q('#sheet').dataset.state,H:innerHeight,top,high:innerHeight-top,more:b('#s-more span'),less:b('#s-less span'),name:b('#t-place'),shown:(cut||say).textContent,heard:cut?say.querySelector('.vh').textContent:say.textContent,
   wide:(()=>{const r=document.createRange();r.selectNodeContents(cut||say);return Math.min(r.getBoundingClientRect().right,say.getBoundingClientRect().right)})(),nameSize:getComputedStyle(say).fontSize+getComputedStyle(say).fontWeight,time:b('#t-label'),timeSize:getComputedStyle(q('#t-label')).fontSize+getComputedStyle(q('#t-label')).fontWeight,
   date:b('#t-date'),now:b('#t-now'),thumb:b('#scrub .thumb'),scrub:b('#scrub'),grab:b('#grab span'),tapMore:tap('#s-more'),tapNow:tap('#t-now'),tapDate:tap('#t-date'),
   nav:getComputedStyle(n).display!=='none'&&getComputedStyle(n).visibility==='visible'&&nr.top<innerHeight-1&&!!(hit&&hit.closest('#nav')),pad:window.__mwt.getMap().getPadding().bottom,min:parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--sheet-min'))}}"""
near = lambda a, b, by=.6: abs(a - b) <= by

async def still(pg):
    await pg.wait_for_function("![document.querySelector('#sheet'),document.querySelector('#nav')].some(e=>e.getAnimations().length)"); await pg.wait_for_timeout(420)

async def page(b, w, h, bar=0, place=True):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 900, is_mobile=w < 900, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.errs = []; pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.cdp = await ctx.new_cdp_session(pg); await insets(pg, bar)
    await F.install(pg, place=place); await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.getMap()&&window.__mwt.S.cst", timeout=40000); await pg.wait_for_timeout(2500); return pg

async def insets(pg, bottom, top=0): await pg.cdp.send('Emulation.setSafeAreaInsetsOverride', {'insets': {'top': top, 'bottom': bottom, 'left': 0, 'right': 0}})
async def size(pg, s): await pg.evaluate("s=>window.__mwt.set({sheet:s})", s); await still(pg)

def right(tag, s, bar):
    """Every measure of the picture he said yes to, from the sheet's top."""
    y, room = lambda e: e['m'] - s['top'], max(12, bar)
    if s['state'] != 'map' or not s['name']: ok(f'{tag}: the full map', False, (s['state'], s['name'])); return
    ok(f'{tag}: the navigation is hidden', s['state'] == 'map' and not s['nav'], (s['state'], s['nav']))
    ok(f'{tag}: the name and More are centered at 22 px, the time, date and Now at 68, the slider at 112', near(y(s['more']), 22) and near(y(s['name']), 22) and all(near(y(s[k]), 68) for k in ('time', 'date', 'now')) and near(y(s['thumb']), 112), {k: round(y(s[k]), 1) for k in ('more', 'name', 'time', 'date', 'now', 'thumb')})
    ok(f'{tag}: the sheet is {131 + room} px high, and the map keeps the rest', near(s['high'], 131 + room) and near(s['pad'], 131 + room) and near(s['min'], 131 + room), (s['high'], s['pad'], s['min']))
    ok(f'{tag}: the slider ends above the home bar and is wholly on the screen', s['scrub']['b'] <= s['H'] - bar + 2 and s['thumb']['b'] <= s['H'] - room - 8, (s['scrub'], s['H']))
    ok(f'{tag}: 44 px to tap for More, date and Now, with none over another', all(t and t[1] - t[0] >= 43 for t in (s['tapMore'], s['tapDate'], s['tapNow'])) and s['tapMore'][1] <= s['tapNow'][0] + 1, (s['tapMore'], s['tapDate'], s['tapNow']))
    ok(f'{tag}: the name is as large as the time, on one line, starts where the time starts, and stays 24 px from More', s['nameSize'] == s['timeSize'] == '14px600' and s['name']['b'] - s['name']['t'] < 22 and near(s['name']['l'], s['time']['l']) and s['wide'] <= s['more']['l'] - 23.5, (s['nameSize'], s['timeSize'], s['name'], s['wide'], s['more']))
    ok(f'{tag}: the handle is above the name', s['grab']['b'] < s['more']['t'] + 4 and y(s['grab']) > 6, s['grab'])

async def phone(b, w, h, bar):
    tag = f'{w} x {h}' + (', home bar' if bar else ''); pg = await page(b, w, h, bar); look = lambda: pg.evaluate(LOOK)
    p = await look(); ok(f'{tag}: Partial keeps the navigation', p['state'] == 'partial' and p['nav'], p['state']); before = p['high']
    await pg.click('#s-less'); await still(pg); s = await look(); right(f'{tag}, by Less', s, bar); ok(f'{tag}: Less is gone, More is there', s['less'] is None and s['more'] is not None)
    ok(f'{tag}: no speed or arrow is covered', not (c := await pg.evaluate(OVER)), c)
    await pg.click('#s-more'); await still(pg); s = await look(); ok(f'{tag}: More brings Partial and the navigation back, as they were', s['state'] == 'partial' and s['nav'] and near(s['high'], before), (s['state'], s['nav'], s['high'], before))
    await pg.click('#s-more'); await still(pg); s = await look(); ok(f'{tag}: the full sheet hides the navigation, as before', s['state'] == 'expanded' and not s['nav'], s['state']); await pg.click('#s-less'); await still(pg); s = await look(); ok(f'{tag}: and Less brings it back', s['state'] == 'partial' and s['nav'])
    async def drag(dy, slow=True):
        g = (await look())['grab']; x = w / 2; await pg.mouse.move(x, g['m']); await pg.mouse.down()
        n = 12 if slow else 3
        for i in range(1, n + 1): await pg.mouse.move(x, g['m'] + dy * i / n); await pg.wait_for_timeout(35 if slow else 1)
        if slow: await pg.wait_for_timeout(120); await pg.mouse.move(x, g['m'] + dy + (1 if dy > 0 else -1))
        await pg.mouse.up(); await still(pg); return await look()
    far = before - 131 - max(12, bar)
    s = await drag(far); right(f'{tag}, pulled down', s, bar); s = await drag(-far); ok(f'{tag}: pulled up, Partial and the navigation are back', s['state'] == 'partial' and s['nav'] and near(s['high'], before), (s['state'], s['nav'], s['high']))
    s = await drag(100, False); right(f'{tag}, by a quick flick', s, bar); s = await drag(-100, False); ok(f'{tag}: a quick flick up brings them back too', s['state'] == 'partial' and s['nav'], s['state'])
    s = await drag(-(h - before) + 20); ok(f'{tag}: pulled up from Partial, the full sheet', s['state'] == 'expanded' and not s['nav'], s['state']); await size(pg, 'partial')
    # from the full map all the way up, and all the way down again
    await size(pg, 'map'); s = await drag(-(h - 131 - max(12, bar)) + 20); ok(f'{tag}: pulled from the full map to the top, the full sheet', s['state'] == 'expanded', s['state'])
    # the slider and the buttons work there
    await size(pg, 'map'); s = await look(); y = s['scrub']['m']; await pg.mouse.click(w * .6, y); await pg.wait_for_timeout(300); t = await pg.evaluate("window.__mwt.S.t"); await pg.mouse.click((s['now']['l'] + s['now']['r']) / 2, s['now']['b'] + 4); await pg.wait_for_timeout(300)
    ok(f'{tag}: the slider moves the time, and a tap just under Now brings it back', t and await pg.evaluate("window.__mwt.S.t") is None and (await look())['state'] == 'map', t)
    await pg.mouse.click((s['now']['l'] + s['now']['r']) / 2, s['top'] + 42); await still(pg); ok(f'{tag}: a tap just above Now is More, never Now', (await look())['state'] == 'partial')
    ok(f'{tag}: no page errors', not pg.errs, pg.errs[:3]); await pg.context.close()

async def names(b):
    """Every place in the app and long station names, at the narrowest and the usual width."""
    all_ = [p['name'] for p in json.loads(pathlib.Path('src/data/places.json').read_text())] + ['Little Gull Island, 0.8 mile NNW of Lighthouse', 'Ambrose Channel, Sandy Hook to Coney Island', 'Off Winthrop Avenue, Astoria', 'Jamaica Bay & Rockaway Inlet', 'Supercalifragilisticexpialidocious-and-then-some']
    for w in (360, 393):
        pg = await page(b, w, 780); await size(pg, 'map'); cut, wrong = [], []
        for n in all_:
            await pg.evaluate("n=>{const S=window.__mwt.S;window.__mwt.set({focus:{...S.ref,name:n}})}", n); await pg.wait_for_timeout(60); s = await pg.evaluate(LOOK)
            if s['shown'] != n: cut.append(s['shown'])
            whole = s['shown'] == n or (s['shown'].endswith('…') and (n + ' ').startswith(s['shown'][:-1]) and n[len(s['shown']) - 1] in ' ,/&-')
            if not whole or s['heard'] != n or s['wide'] > s['more']['l'] - 23.5 or not near(s['high'], 143) or s['name']['b'] - s['name']['t'] > 22: wrong.append((n, s['shown'], s['heard'], round(s['wide']), round(s['more']['l'])))
        ok(f'{w} px: {len(all_)} names, each on one line, whole or cut after a whole word, 24 px from More, and heard whole', not wrong, wrong[:5]); print(f'     cut at {w} px:', cut, 'More starts at', round(s['more']['l'], 1)); await pg.context.close()

async def turns(b):
    """The phone turned, and Safari's address bar coming and going."""
    pg = await page(b, 393, 852, 34); look = lambda: pg.evaluate(LOOK)
    for state in ('map', 'partial', 'expanded'):
        await size(pg, state); up = await look()
        for w, h, bar in ((852, 393, 21), (393, 852, 34), (393, 745, 0), (393, 670, 0), (393, 852, 34)):
            await insets(pg, bar); await pg.set_viewport_size({'width': w, 'height': h}); await still(pg); s = await look(); t = f'{state}, then {w} x {h}, bar {bar}'
            if state == 'map': right(t, s, bar)
            else: ok(f'{t}: the same size of sheet, navigation {"there" if state == "partial" else "hidden"}', s['state'] == state and s['nav'] == (state == 'partial') and s['top'] >= -.5 and s['top'] < h - 100, (s['state'], s['nav'], s['top']))
        ok(f'{state}: turned back, it is where it was', near(s['top'], up['top']), (s['top'], up['top']))
    ok('turning: no page errors', not pg.errs, pg.errs[:3]); await pg.context.close()

async def around(b):
    """The other screens, a place's card, no place chosen, less motion, and the desktop panel."""
    pg = await page(b, 393, 852, 34); look = lambda: pg.evaluate(LOOK)
    for tab in ('route', 'trip', 'settings'):
        await size(pg, 'map'); await pg.evaluate("t=>{location.hash=t}", tab); await pg.wait_for_timeout(500); there = (await look())['nav']; await pg.click('#nav [data-tab=explore]'); await still(pg); s = await look()
        ok(f'{tab} keeps its navigation, also when opened from the full map, and Explore is still the full map after it', there and s['state'] == 'map' and not s['nav'], (there, s['state'], s['nav']))
    await pg.click('#c-bell'); await pg.wait_for_timeout(500); ok('Notifications opens from the full map', await pg.evaluate("location.hash") == '#notifications'); await pg.click('#n-back'); await still(pg); s = await look(); right('back from Notifications', s, 34)
    await pg.keyboard.press('Tab'); seen = set()
    for _ in range(140):
        seen.add(await pg.evaluate("document.activeElement.closest('#nav')?'nav':document.activeElement.id||document.activeElement.className")); await pg.keyboard.press('Tab')
    ok('by keyboard, More is reached and the hidden navigation is not', 's-more' in seen and 'nav' not in seen, sorted(seen)[:20])
    await size(pg, 'partial'); await pg.evaluate("window.__mwt.openPlace('pier-4-beach')"); await still(pg); s = await look(); c = await pg.evaluate("document.querySelector('#ov-place').getBoundingClientRect().bottom"); right("with a place's card open", s, 34); ok("the card ends above the sheet", c <= s['top'], (c, s['top']))
    await pg.click('#ov-place .x'); await still(pg); s = await look(); ok('closing the card brings Partial and the navigation back', s['state'] == 'partial' and s['nav']); ok('no page errors', not pg.errs, pg.errs[:3]); await pg.context.close()
    pg = await page(b, 393, 852, 34, place=False); await pg.evaluate("location.hash='settings'"); await pg.reload(); await pg.evaluate("location.hash='explore'"); await pg.wait_for_timeout(3000); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await still(pg); s = await pg.evaluate(LOOK)
    if await pg.evaluate("document.body.dataset.ask===''"): ok('no place chosen: no name, More, the time and the slider in the same places', s['shown'] == '' and near(s['more']['m'] - s['top'], 22) and near(s['thumb']['m'] - s['top'], 112) and near(s['high'], 165) and not s['nav'], s)
    await pg.context.close()
    pg = await page(b, 393, 852, 34); await pg.emulate_media(reduced_motion='reduce'); await pg.click('#s-less'); await pg.wait_for_timeout(120); s = await pg.evaluate(LOOK); ok('less motion: the navigation goes at once', not s['nav'] and s['state'] == 'map'); await pg.click('#s-more'); await pg.wait_for_timeout(120); ok('and comes back at once', (await pg.evaluate(LOOK))['nav']); await pg.context.close()
    pg = await page(b, 1280, 800)
    for state in ('expanded', 'partial', 'map'):
        await size(pg, state); s = await pg.evaluate(LOOK); ok(f'desktop, {state}: the navigation stays', s['nav'], s['state'])
    ok('desktop: the slim bar still has the name beside the time, 13 px', s['nameSize'] == '13px400' and near(s['name']['m'], s['time']['m'], 3), (s['nameSize'], s['name'], s['time'])); await pg.context.close()

async def pictures(b, url):
    from live import open_app
    out = pathlib.Path('tests/out/arrows').resolve(); out.mkdir(parents=True, exist_ok=True); tag = 'other' if url else 'this'
    if url: urllib.request.urlretrieve(url, out / 'other.html')
    at = (out / 'other.html' if url else pathlib.Path('index.html').resolve()).as_uri() + '#explore'
    async def take(pg, name):
        t = base64.b64encode(await pg.screenshot(path=out / f'{tag}_{name}.jpg', type='jpeg', quality=82)).decode()
        for i in range(0, len(t), 4000): print(f'PICTURE {tag}_{name} {i // 4000:03d} {t[i:i + 4000]}', flush=True); await asyncio.sleep(.06)  # for a reviewer who can open only the log, which drops lines that come too fast
    for w, h, bar in ((393, 852, 34), (393, 670, 0), (360, 780, 0)):
        ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True, is_mobile=True, device_scale_factor=3, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.cdp = await ctx.new_cdp_session(pg); await insets(pg, bar, 59 if bar else 0)
        await open_app(pg, 12000, at, place=False); await pg.wait_for_timeout(8000)
        # the test browser leaves out a strip of the map as high as an opaque bar over it, at the wrong end; no phone does that
        await pg.add_style_tag(content='#nav,#sheet{opacity:.999}'); await pg.evaluate("window.__mwt.set({t:Math.ceil(Date.now()/36e5)*36e5+6*36e5})")
        await size(pg, 'map'); await pg.wait_for_timeout(4000); await take(pg, f'{w}x{h}_map'); print(json.dumps({k: v for k, v in (await pg.evaluate(LOOK)).items() if k in ('high', 'H', 'shown')}))
        if w == 393 and bar:
            await size(pg, 'partial'); await pg.wait_for_timeout(1500); await take(pg, 'partial')
            if not url:
                await pg.evaluate("window.__mwt.set({sheet:'map'})")
                for i in range(3): await pg.wait_for_timeout(30); await take(pg, f'moving{i}')
                await pg.evaluate("window.__mwt.pick(window.__mwt.placeIds().find(x=>/alice|buono/.test(x)))"); await pg.wait_for_timeout(6000); await size(pg, 'map'); await take(pg, 'long_name')
        await ctx.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        if sys.argv[1:2] == ['pictures']:
            await pictures(b, None)
            for u in sys.argv[2:]: await pictures(b, u)
            return
        for x in PHONES: await phone(b, *x)
        await names(b); await turns(b); await around(b); await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
