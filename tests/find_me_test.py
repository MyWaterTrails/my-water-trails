"""The map's one button (owner, Dec 31): the arrow goes back to the place you picked, the target finds you. Fixture data only (see fixtures.py), and a
stand-in for the phone's GPS. The most important checks: only a tap asks for the position, the position is in no request, and when it can't be had the
map stays where it was and says why. Usage: python3 tests/find_me_test.py"""
import asyncio, json, sys
sys.path.insert(0, 'tests')
import fixtures as F
from playwright.async_api import async_playwright

bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + (f'  [{seen}]' if seen != '' else ''), flush=True)
    if not good: bad.append(name)

AT, BOSTON = [40.76903, -73.99054], [42.36, -71.06]  # Midtown, a street corner; far outside
# a phone that answers as told: a list of ['ok', lat, lon, accuracy], ['no', code] or ['wait'], the last one again and again
PHONE = """(list)=>{let i=0;const next=()=>list[Math.min(i++,list.length-1)],say=(a,y,n)=>a[0]==='ok'?y({coords:{latitude:a[1],longitude:a[2],accuracy:a[3]},timestamp:Date.now()}):a[0]==='no'&&n({code:a[1],message:''});window.__asked=0;window.__phone=(l)=>{list=l;i=0};
  Object.defineProperty(navigator,'geolocation',{value:{watchPosition(y,n){window.__asked++;let k=0;const t=setInterval(()=>{if(k++>40)return clearInterval(t);say(next(),y,n)},300);return t},clearWatch(t){clearInterval(t)},getCurrentPosition(y,n){window.__asked++;setTimeout(()=>say(next(),y,n),100)}}})}"""
LOOK = """()=>{const M=window.__mwt,S=M.S,m=M.getMap(),c=m.getCenter(),b=document.querySelector('#c-ret'),n=document.querySelector('#loc-note'),t=(s)=>(document.querySelector(s)||{textContent:null}).textContent;
  return {job:b.dataset.job,label:b.getAttribute('aria-label'),title:b.title,busy:b.getAttribute('aria-busy'),arrow:!!b.querySelector('path[d="M27 5L5 14L14 18L18 27Z"]'),name:t('#loc-name'),sub:t('#loc-sub'),line:M.line(),ref:S.ref.id,refAt:[S.ref.lat,S.ref.lon],focus:S.focus&&S.focus.id,home:S.home&&S.home.id,at:[c.lat,c.lng],zoom:m.getZoom(),sheet:S.sheet,you:S.you&&[S.you.lat,S.you.lon],dots:document.querySelectorAll('.mk.you').length,
    note:n.hidden?null:[...n.querySelectorAll('.in-note b,.in-note p,.in-acts button')].map(e=>e.innerText.trim()),on:document.activeElement.id||document.activeElement.dataset.a||document.activeElement.className,said:t('#said'),rings:document.querySelectorAll('.mk.sel').length}}"""
BOTH = "(()=>{const S=window.__mwt.S,m=window.__mwt.getMap(),t=document.querySelector('#sheet').getBoundingClientRect(),w=innerWidth>=900;return [S.you,S.ref].every(p=>{const q=m.project([p.lon,p.lat]);return q.x>(w?t.right:0)&&q.x<innerWidth&&q.y>0&&(w||q.y<t.top)})})()"
MOVE = "([c,z])=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>r());m.easeTo({center:c,zoom:z||m.getZoom(),duration:300,essential:true},{originalEvent:{}})})"
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1'

async def visit(b, phone, w=393, h=852, place=False, ua=None, mode='up', unanswered=False):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 900, is_mobile=w < 900, device_scale_factor=2, timezone_id='America/New_York', **({'user_agent': ua} if ua else {}))
    pg = await ctx.new_page(); pg.sent = []; pg.on('pageerror', lambda e: ok(f'no page error: {e}', False)); pg.on('request', lambda r: pg.sent.append(r.url + ' ' + (r.post_data or '')))
    await pg.add_init_script(f'({PHONE})({json.dumps(phone)})'); await F.install(pg, mode, intro=unanswered, place=place)
    await pg.goto(F.BASE + ('#settings' if unanswered else '#explore')); await pg.wait_for_timeout(2500)
    if unanswered: await pg.evaluate("location.hash='#explore'"); await pg.wait_for_timeout(1500)
    pg.look = lambda: pg.evaluate(LOOK); return pg

async def tap(pg, wait=1800): await pg.click('#c-ret'); await pg.wait_for_timeout(wait); return await pg.look()
async def until(pg, what, ms=12000):
    for _ in range(ms // 250):
        s = await pg.look()
        if what(s): return s
        await pg.wait_for_timeout(250)
    return await pg.look()
GOOD = ['ok', *AT, 30]
same = lambda a, b: abs(a['at'][0] - b['at'][0]) < 1e-6 and abs(a['at'][1] - b['at'][1]) < 1e-6 and abs(a['zoom'] - b['zoom']) < 1e-6
station = "(id)=>{const s=window.__mwt.S.cst.find(x=>x.id===id);return [s.lon,s.lat]}"

BUTTER = "[...document.querySelectorAll('.mk.cur')].find(e=>/^Buttermilk/.test(e.getAttribute('aria-label')))"
async def near_butter(pg):  # its arrow comes once the map has been there
    await pg.evaluate(MOVE, [[-74.018, 40.690], 13.5]); await pg.wait_for_function(BUTTER, timeout=15000)

async def finds(b):
    pg = await visit(b, [['ok', *AT, 900], GOOD]); s = await pg.look()
    ok('at the start nothing is picked: the target, and nothing is asked of the phone', s['job'] == 'find' and s['label'] == 'Use my location' and not s['arrow'] and await pg.evaluate('window.__asked') == 0 and s['ref'] == 'NYH1920', s['label'])
    await pg.click('#c-ret'); await pg.wait_for_timeout(120); s = await pg.look(); ok('while the phone looks the button says so, and a tap would stop it', s['job'] == 'busy' and s['busy'] == 'true' and s['label'] == 'Stop finding my location' and s['said'] == 'Finding you…', s['label'])
    s = await until(pg, lambda s: s['job'] == 'found'); await pg.wait_for_timeout(1500); s = await pg.look()
    ok('found: the nearest station by water, with your distance', s['ref'] == 'SUB0003' and s['line'].startswith('Nearest NOAA current station · ') and s['line'].endswith(' mi from you'), [s['name'], s['line']])
    ok('one dot, marked You, and the target stays, in blue', s['dots'] == 1 and s['job'] == 'found' and s['label'] == 'Update my location' and await pg.evaluate("getComputedStyle(document.querySelector('#c-ret')).color") == 'rgb(35, 104, 216)', s['label'])
    ok('you and the station are both on the map, and the map is centred on the station', await pg.evaluate(BOTH) and abs(s['at'][0] - s['refAt'][0]) < 5e-4 and abs(s['at'][1] - s['refAt'][1]) < 5e-4, [s['at'], s['zoom']])
    VALS = "[...document.querySelectorAll('#readings .v')].map(e=>e.textContent)"
    try: await pg.wait_for_function(VALS + ".every(v=>/[0-9]/.test(v))", timeout=10000)
    except Exception: pass
    v = await pg.evaluate(VALS); s = await pg.look(); ok('with that station\'s readings, and nothing selected', all(any(c.isdigit() for c in x) for x in v) and s['rings'] == 0 and s['focus'] is None, [v, s['rings'], s['focus']])
    ok('a screen reader hears where the map went, and stays on the button', s['said'] == f"{s['name']}. Nearest NOAA current station" and s['on'] == 'c-ret', [s['said'], s['on']])
    marks = ('40.769', '73.990', '73.991'); hit = [u for u in pg.sent if any(m in u for m in marks)]; kept = await pg.evaluate("JSON.stringify([{...localStorage},{...sessionStorage},document.cookie,location.href])")
    ok(f'your position is in none of the {len(pg.sent)} requests, and in nothing the phone keeps', len(pg.sent) > 20 and not hit and not any(m in kept for m in marks), hit[:2])
    await pg.evaluate(MOVE, [[-73.955, 40.72], 13]); await pg.wait_for_timeout(1000); await pg.evaluate("window.__mwt.set({view:{kind:'view',id:'v',name:'East River',sub:'',lat:40.72,lon:-73.965}})"); await pg.wait_for_timeout(300); s = await pg.look(); ok('moved away with nothing picked: still the target', s['job'] == 'find' and s['label'] == 'Use my location', s['job'])
    s = await tap(pg, 2500); ok('and a tap finds you again', s['job'] == 'found' and s['ref'] == 'SUB0003' and await pg.evaluate(BOTH), s['name'])
    await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(700); await pg.evaluate(MOVE, [[-73.955, 40.72], 12]); s = await tap(pg, 2500); ok('from the full map the sheet comes up with the readings, and both are still in view', s['sheet'] == 'partial' and s['job'] == 'found' and await pg.evaluate(BOTH) and abs(s['at'][0] - s['refAt'][0]) < 5e-4, [s['sheet'], s['zoom']]); await pg.context.close()

async def goes_back(b):
    pg = await visit(b, [GOOD]); xy = await pg.evaluate(station, 'NYH1931'); await near_butter(pg)
    await pg.evaluate(BUTTER + '.click()'); await pg.wait_for_timeout(800); s = await pg.look()
    if not await pg.evaluate("window.__mwt.S.off"): ok('a station you tapped, still in view: the target', s['job'] == 'find' and s['focus'] == 'NYH1931', s['job'])
    await pg.evaluate(MOVE, [[-73.955, 40.72], 13]); await pg.wait_for_timeout(500); s = await pg.look()
    ok('moved away from it: the arrow, named for it', s['job'] == 'back' and s['arrow'] and s['label'] == s['title'] == 'Return to Buttermilk Channel', s['label'])
    s = await tap(pg); ok('a tap goes back to it, still selected, and the target is back', s['focus'] == 'NYH1931' and abs(s['at'][0] - xy[1]) < 1e-3 and abs(s['at'][1] - xy[0]) < 1e-3 and s['job'] == 'find' and s['rings'] == 1 and await pg.evaluate('window.__asked') == 0, [s['name'], s['job']])
    s = await tap(pg, 2800); ok('there, a tap finds you, and the arrow shows, to go back', s['ref'] == 'SUB0003' and s['focus'] is None and s['dots'] == 1 and s['job'] == 'back' and s['label'] == 'Return to Buttermilk Channel', [s['name'], s['label']])
    s = await tap(pg, 2000); ok('and goes back to that station, as it was', s['focus'] == 'NYH1931' and s['name'] == 'Buttermilk Channel' and s['ref'] == 'NYH1920' and s['job'] == 'find' and s['rings'] == 1, [s['name'], s['ref']])
    await pg.evaluate("window.__mwt.openPlace('pier-4-beach')"); await pg.wait_for_timeout(400); await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(800); await pg.evaluate(MOVE, [[-74.02, 40.75], 13]); await pg.wait_for_timeout(500); s = await pg.look(); ok('a launch you opened after it takes its place', s['label'] == 'Return to Pier 4 Beach', s['label'])
    s = await tap(pg); ok('and the tap goes there', s['name'] == 'Pier 4 Beach' and s['job'] == 'find', s['name']); await pg.context.close()
    # a launch picked in the search is your own place for the whole visit
    pg = await visit(b, [GOOD], place=True); s = await pg.look(); ok('at the launch you picked: the target', s['job'] == 'find' and s['home'] == 'pier-4-beach', s['job'])
    await pg.evaluate(MOVE, [[-74.02, 40.75], 13]); s = await until(pg, lambda s: s['job'] == 'back'); ok('moved away: the arrow back to it', s['label'] == 'Return to Pier 4 Beach', s['label']); s = await tap(pg); ok('which goes there', s['name'] == 'Pier 4 Beach' and s['job'] == 'find', s['name'])
    s = await tap(pg, 2800); ok('found from there: the arrow goes back to the launch', s['ref'] == 'SUB0003' and s['label'] == 'Return to Pier 4 Beach' and s['dots'] == 1, s['label'])
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1200); x = await pg.get_attribute('#x-ret', 'aria-label'); ok('the full sheet has the same way back', x == 'Return to Pier 4 Beach', x)
    await pg.click('#x-ret'); await pg.wait_for_timeout(1200); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(700); s = await pg.look(); ok('and it is the launch again, marked as picked', s['ref'] == 'pier-4-beach' and s['name'] == 'Pier 4 Beach' and s['job'] == 'find' and await pg.evaluate("document.querySelectorAll('.mk.place.ref').length") == 1, s['name']); await pg.context.close()
    pg = await visit(b, [GOOD]); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1200); ok('with nothing picked the full sheet has no way back to offer', await pg.evaluate("!document.querySelector('#x-ret')")); await pg.context.close()

async def says_why(b):
    async def fails(name, phone, want, ms=12000):
        pg = await visit(b, phone, ua=IPHONE); await pg.evaluate(MOVE, [[-74.0, 40.72], 13]); await pg.wait_for_timeout(1500); was = await pg.look(); await pg.click('#c-ret'); await until(pg, lambda s: s['note'], ms); await pg.wait_for_timeout(200); s = await pg.look()
        ok(f'{name}: {want[0]}', s['note'] == want, s['note']); ok(f'{name}: the map and the sheet stay as they were, with no dot', same(was, s) and s['name'] == was['name'] and s['dots'] == 0 and s['job'] == 'find', [was['at'], s['at'], s['job']]); ok(f'{name}: it is read out', s['on'] == 'in-note', s['on']); return pg
    pg = await fails('declined, or location off', [['no', 1]], ['Location is off', 'Allow location for this site in settings.', 'How to turn it on', 'Enter a place'])
    await pg.click('#loc-note [data-a=how]'); await pg.wait_for_timeout(300); t = await pg.inner_text('#dlg'); ok('the steps for this phone open over it', all(x in t for x in ('On iPhone, in Safari', 'Privacy & Security, then Location Services', 'Safari Websites', 'Precise Location', 'Website Settings')) and 'Android' not in t, ' '.join(t.split())[:200])
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300); s = await pg.look(); ok('closed, the message is still there and the focus is back on its button', s['note'] and s['on'] == 'how', s['on'])
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200); s = await pg.look(); ok('Escape puts the message away and goes back to the map\'s button', s['note'] is None and s['on'] == 'c-ret', s['on'])
    await pg.evaluate("(p)=>window.__phone(p)", [GOOD]); s = await tap(pg, 2800); ok('turned on in settings, the same button works', s['job'] == 'found', s['name']); await pg.context.close()
    pg = await fails('Precise Location off', [['ok', *AT, 5000]], ['Location is approximate', 'Turn on Precise Location in settings.', 'How to turn it on', 'Enter a place'])
    await pg.click('#loc-note [data-a=enter]'); await pg.wait_for_timeout(300); ok('Enter a place opens the search', await pg.evaluate("document.querySelector('#intro').open&&document.querySelector('#intro').dataset.step==='search'")); await pg.keyboard.type('valentino'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(1500); s = await pg.look(); ok('and the place entered opens, as your own', s['name'] == 'Valentino Pier beach' and s['note'] is None and s['home'] and s['job'] == 'find', s['name']); await pg.context.close()
    pg = await fails('no position', [['no', 2]], ['Location not found', 'Refresh or enter a place.', 'Refresh', 'Enter a place'])
    await pg.evaluate("(p)=>window.__phone(p)", [GOOD]); await pg.click('#loc-note [data-a=locate]'); s = await until(pg, lambda s: s['job'] == 'found'); ok('Refresh in the message asks again', s['job'] == 'found' and s['note'] is None, s['job']); await pg.context.close()
    pg = await fails('far from New York', [['ok', *BOSTON, 30]], ['You’re outside our area', 'We cover New York waters for now.', 'Enter a place'])
    await pg.click('#loc-note .x'); await pg.wait_for_timeout(200); s = await pg.look(); ok('its X closes it', s['note'] is None and s['on'] == 'c-ret', s['on']); await pg.context.close()
    await (await fails('the phone never answers', [['wait']], ['Location not found', 'Refresh or enter a place.', 'Refresh', 'Enter a place'], 50000)).context.close()
    pg = await visit(b, [['no', 2], ['no', 2], GOOD]); s = await tap(pg, 3500); ok('a first "not known" and then a position: found, no message', s['job'] == 'found' and s['note'] is None, s['job']); await pg.context.close()
    pg = await visit(b, [['ok', *AT, 900]]); await pg.click('#c-ret'); s = await until(pg, lambda s: s['job'] == 'found'); ok('slow, and good to half a mile: found after a few seconds', s['job'] == 'found', s['job']); await pg.context.close()
    pg = await visit(b, [['wait']]); await pg.click('#c-ret'); await pg.wait_for_timeout(400); s = await tap(pg, 400); await pg.evaluate("(p)=>window.__phone(p)", [GOOD]); await pg.wait_for_timeout(2000); s = await pg.look(); ok('a second tap stops it, and nothing happens later', s['job'] == 'find' and s['dots'] == 0 and s['note'] is None, s['job']); await pg.context.close()
    pg = await visit(b, [['wait'], ['wait'], ['wait'], ['wait'], ['wait'], ['wait'], GOOD]); await near_butter(pg); await pg.click('#c-ret'); await pg.wait_for_timeout(300); await pg.evaluate(BUTTER + '.click()'); await pg.wait_for_timeout(3500); s = await pg.look(); ok('a station tapped while the phone looks stays: the map is not pulled away', s['focus'] == 'NYH1931' and s['dots'] == 0 and s['ref'] == 'NYH1920', s['name']); await pg.context.close()
    pg = await visit(b, [['no', 1]]); await near_butter(pg); await tap(pg, 600); await pg.evaluate(BUTTER + '.click()'); await pg.wait_for_timeout(500); s = await pg.look(); ok('a station tapped puts the message away', s['note'] is None and s['focus'] == 'NYH1931', s['note']); await pg.context.close()
    pg = await visit(b, [GOOD], mode='all-down'); s = await tap(pg, 11000); ok('with every data source down it still opens on the water near you', s['name'] == 'Hudson River' and s['sub'] == 'Near you' and s['dots'] == 1, [s['name'], s['sub']]); await pg.context.close()
    pg = await visit(b, [GOOD], unanswered=True); s = await pg.look(); ok('while the sheet asks where, the button offers your location too', s['ref'] == 'harbor' and s['job'] == 'find', s['ref']); s = await tap(pg, 2800); ok('and answers the question', s['ref'] == 'SUB0003' and s['job'] == 'found' and await pg.is_visible('#readings'), s['name']); await pg.context.close()

FIT = """()=>{const r=(e)=>{const x=e.getBoundingClientRect();return [x.left,x.top,x.right,x.bottom]},n=document.querySelector('#loc-note'),b=document.querySelector('#c-ret'),s=document.querySelector('#sheet');
  return {n:r(n),b:r(b),s:r(s),W:innerWidth,H:innerHeight,small:[...n.querySelectorAll('button')].filter(e=>{const x=e.getBoundingClientRect();return x.height<43.9||x.width<43.9}).map(e=>e.innerText||'X'),over:[...n.querySelectorAll('*')].filter(e=>e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline').length,hit:(()=>{const x=b.getBoundingClientRect(),e=document.elementFromPoint(x.left+x.width/2,x.top+x.height/2);return !!e&&!!e.closest('#c-ret')})(),sizes:[...new Set([...n.querySelectorAll('b,p,.in-acts button')].map(e=>getComputedStyle(e).fontSize))]}}"""
async def fits(b):
    for w, h in ((320, 568), (360, 640), (360, 780), (375, 667), (393, 670), (393, 852), (430, 932), (852, 393), (1280, 800)):
        pg = await visit(b, [['no', 1]], w, h); await pg.evaluate("window.__mwt.getMap()"); state = await pg.evaluate("window.__mwt.S.sheet")
        for k in ((state,) if w >= 900 else ('partial', 'map')):
            if not await pg.evaluate("document.querySelector('#loc-note').hidden"): await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)  # a sheet that made room for the message comes back up
            ok(f'{w} x {h}, {k}: the sheet is as it was before the message', await pg.evaluate("window.__mwt.S.sheet") == state, await pg.evaluate("window.__mwt.S.sheet"))
            await pg.evaluate("(k)=>window.__mwt.set({sheet:k})", k); await pg.wait_for_timeout(700)
            t = await pg.evaluate("(()=>{const r=document.querySelector('#c-ret').getBoundingClientRect(),s=document.querySelector('#sheet').getBoundingClientRect(),e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return [!!e&&!!e.closest('#c-ret'),r.top,r.bottom,s.top,innerHeight]})()"); ok(f'{w} x {h}, {k}: the button is in reach', t[0], t)
            if not t[0]: continue
            await pg.click('#c-ret'); await until(pg, lambda s: s['note'], 3000); await pg.wait_for_timeout(700); f = await pg.evaluate(FIT)
            ok(f'{w} x {h}, {k}: the message is all on screen, over the map', f['n'][0] >= 0 and f['n'][1] >= 0 and f['n'][2] <= f['W'] and f['n'][3] <= f['H'] and (f['n'][0] >= f['s'][2] if w >= 900 else f['n'][3] <= f['s'][1]) and not f['over'], [f['n'], f['s'][1], f['over']])
            ok(f'{w} x {h}, {k}: it does not cover the button, and every button is 44 px or more', f['hit'] and not f['small'], [f['hit'], f['small']])
            ok(f'{w} x {h}, {k}: text sizes from the agreed set', set(f['sizes']) <= {'10px', '12px', '14px', '16px', '18px', '20px', '24px'}, f['sizes'])
        if await pg.evaluate("document.querySelector('#loc-note').hidden"): await pg.context.close(); continue
        await pg.click('#loc-note [data-a=how]'); await pg.wait_for_timeout(300); d = await pg.evaluate("(()=>{const d=document.querySelector('#dlg'),r=d.getBoundingClientRect();return [r.left,r.top,innerWidth-r.right,innerHeight-r.bottom,d.scrollWidth-d.clientWidth]})()"); ok(f'{w} x {h}: the steps fit', min(d[:4]) >= 0 and d[4] <= 0, d); await pg.context.close()
    pg = await visit(b, [GOOD], 1280, 800); s = await tap(pg, 2800); ok('desktop: found, and both are clear of the panel', s['job'] == 'found' and await pg.evaluate(BOTH), [s['at'], s['zoom']]); await pg.context.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for part in [f for f in (finds, goes_back, says_why, fits) if not sys.argv[1:] or f.__name__ in sys.argv[1:]]:
            try: await part(b)
            except Exception as e: ok(f'{part.__name__} ran to its end: {type(e).__name__} {str(e)[:300]}', False)
        await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
