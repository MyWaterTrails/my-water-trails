"""The partial sheet as its approved picture shows it (owner, Dec 30): the name alone on top, the time below it, a slider whose knob stays on its
track, and four tiles of one width with an icon only on Weather. Every label, number and line stays inside its tile, on every phone width, with larger
text and with the longest readings. Made-up data. Usage: python3 tests/partial_sheet_test.py"""
import asyncio, sys
import fixtures as F
from missing_values_test import nws, noaa
from playwright.async_api import async_playwright
WIDTHS = (320, 360, 375, 393, 430, 1280)
LOOK = """()=>{const q=(s)=>document.querySelector(s),box=(e)=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]},ink=(e)=>{const a=[],walk=document.createTreeWalker(e,4);let n;while(n=walk.nextNode()){const r=document.createRange();r.selectNodeContents(n);a.push(...[...r.getClientRects()].filter(b=>b.width>.5))}return a.length?[Math.min(...a.map(b=>b.left)),Math.min(...a.map(b=>b.top)),Math.max(...a.map(b=>b.right)),Math.max(...a.map(b=>b.bottom))]:null},shown=(e)=>e&&e.getClientRects().length>0;
  const tiles=[...document.querySelectorAll('#readings .reading')].map(b=>{const t=(c)=>{const e=b.querySelector(c),s=getComputedStyle(e);return {text:e.innerText.replace(/\\s+/g,' ').trim(),at:ink(e),size:s.fontSize,weight:s.fontWeight,color:s.color,cut:e.scrollHeight>e.clientHeight+2}};return {go:b.dataset.go,at:box(b),lb:t('.lb'),v:t('.v'),c:t('.c'),icon:!!b.querySelector('.lb svg'),arrow:b.querySelector('.arr')&&[box(b.querySelector('.arr')),getComputedStyle(b.querySelector('.arr')).color],says:b.getAttribute('aria-label')}});
  const tap=(s)=>{const e=q(s),r=e.getBoundingClientRect(),h=Math.max(r.height,parseFloat(getComputedStyle(e,'::after').height)||0);return [r.width,h]};
  const n=q('#loc-name'),sub=q('#loc-sub'),d=q('#dock'),nav=q('#nav').getBoundingClientRect();
  return {tiles,frame:box(q('#readings')),sheet:box(q('#sheet')),name:{text:(n.querySelector('[aria-hidden]')||n).textContent,hears:(n.querySelector('.vh')||n).textContent,at:box(q('#loc-h')),size:getComputedStyle(n).fontSize,weight:getComputedStyle(n).fontWeight},beside:shown(sub)?{text:(sub.querySelector('[aria-hidden]')||sub).textContent,at:box(sub),size:getComputedStyle(sub).fontSize}:null,
    time:{text:q('#t-label').textContent,at:box(q('#t-label')),size:getComputedStyle(q('#t-label')).fontSize,says:q('#t-label').getAttribute('aria-label')},date:box(q('#t-date')),now:box(q('#t-now')),taps:[tap('#t-date'),tap('#t-now')],buttons:getComputedStyle(q('#t-date')).fontSize,
    track:box(q('#scrub .track')),fill:box(q('#scrub .fill')),knob:box(q('#scrub .thumb')),colors:[getComputedStyle(q('#scrub .fill')).backgroundColor,getComputedStyle(q('#scrub .track')).backgroundColor],marks:document.querySelectorAll('#scrub .tick').length,nav:nav.height?nav.top:innerHeight,wide:innerWidth}}"""
def fits(s, big=1):
    """What is wrong in the tiles, or nothing. Left and top keep the tile's own padding; the longest line keeps at least 3 px at the right."""
    bad = []; t = s['tiles']; f = s['frame']
    if max(x['at'][2] - x['at'][0] for x in t) - min(x['at'][2] - x['at'][0] for x in t) > .1: bad.append('tiles of different widths')
    for x in t:
        l, top, r, b = x['at']; parts = [('label', x['lb']), ('number', x['v']), ('line', x['c'])]
        for what, p in parts:
            if p['at'] is None: continue
            a = p['at']
            if a[0] < l + 4 or a[2] > r - 3 or a[1] < top + 5 or a[3] > b - 3: bad.append(f"{x['go']} {what} {p['text']!r} {[round(v, 1) for v in a]} in {[round(v, 1) for v in x['at']]}")
            if p['cut']: bad.append(f"{x['go']} {what} {p['text']!r} is cut")
        for (w1, p), (w2, n) in zip(parts, parts[1:]):
            if p['at'] and n['at'] and n['at'][1] < p['at'][3] - 3 * big: bad.append(f"{x['go']} {w2} over the {w1}")
        if x['arrow'] and (sum(x['arrow'][0][::2]) / 2 - 4.3 < l + 4 or sum(x['arrow'][0][1::2]) / 2 + 4.3 > b - 4): bad.append(f"{x['go']} arrow")  # its point is 4.3 px from its middle
    if f[3] > s['nav'] - 4: bad.append(f"the tiles end at {f[3]:.0f}, under the navigation at {s['nav']:.0f}")
    return bad
ROUGH = lambda speed, gust, temp=40, pop=100: nws(lambda p: [p[k].__setitem__('values', [{**v, 'value': x} for v in p[k]['values']]) for k, x in (('windSpeed', speed * 1.852), ('windGust', gust * 1.852), ('windDirection', 300), ('temperature', temp), ('probabilityOfPrecipitation', pop))])
def low(q):
    if q.get('product') != 'predictions': return None
    start = F.dt.datetime.strptime(q['begin_date'], '%Y%m%d').replace(tzinfo=F.dt.timezone.utc)
    return {'predictions': [{**e, 'v': f"{float(e['v']) - 15:.3f}"} for e in (F.tide_hilo(start) if q.get('interval') == 'hilo' else F.tide_series(start))]}
LOW = noaa(low)
HELD = []
async def silent(pg):
    async def never(route): HELD.append(route)  # asked, and no answer yet
    for u in ('https://api.tidesandcurrents.noaa.gov/**', 'https://api.weather.gov/**'): await pg.route(u, never)
SLACK = "()=>{const M=window.__mwt,e=(M.S.cev['NYH1920']||Object.values(M.S.cev).find(Boolean)).find(e=>e.ty==='slack'&&e.t>Date.now());M.set({focus:{kind:'station',id:'NYH1920',name:'Brooklyn Bridge',sub:'NOAA current station NYH1920',lat:40.7062,lon:-73.9977},t:e.t,exact:'slack'})}"
NO_MODEL = "()=>window.__mwt.set({model:null,modelErr:'x'})"
MPH = "localStorage.setItem('mwt14-u-wind','\"mph\"')"
CASES = [  # name, what the sources say, mode, before the page, then, what the tiles must say
    ('an ordinary day', None, 'up', '', None, {'current': ('kt', ('Flood', 'Ebb', 'Slack')), 'wind': ('kt', ('°',)), 'tide': ('ft', ('Rising', 'Falling')), 'weather': ('F', ('% precip',))}),
    ('a storm, a very low tide and a hot day', [ROUGH(85, 105), LOW], 'up', '', None, {'wind': ('85 kt', ('300°',)), 'tide': ('-1', ('Rising', 'Falling')), 'weather': ('104° F', ('100% precip',))}),
    ('the same in mph', [ROUGH(85, 105, -25)], 'up', MPH, None, {'wind': ('98 mph', ('300°',)), 'weather': ('-13° F', ('100% precip',))}),
    ('a fresh wind in mph', [ROUGH(22, 34)], 'up', MPH, None, {'wind': ('25 mph', ('300°',))}),
    ('NOAA and NWS do not answer', None, 'all-down', '', NO_MODEL, {k: ('—', ('Unavailable',)) for k in ('current', 'wind', 'tide', 'weather')}),
    ('the answers are still to come', [silent], 'up', '', '()=>window.__mwt.set({model:null})', {k: ('—', ('Loading',)) for k in ('current', 'wind', 'tide', 'weather')}),
    ('a published Slack', None, 'up', '', SLACK, {'current': ('0 kt', ('Slack before Flood', 'Slack before Ebb'))}),
    ('ten days ahead', None, 'up', '', "()=>window.__mwt.set({day:10})", {'wind': ('—', ('Forecast to 7 days',)), 'weather': ('—', ('Forecast to 7 days',))}),
    ('no station on this water', None, 'up', '', "()=>window.__mwt.set({focus:{kind:'water',id:'far',name:'Off Shinnecock',sub:'',lat:40.8,lon:-72.45}})", {'current': ('—', ('No prediction',)), 'tide': ('—', ('No prediction',))}),
]
DRAWN = "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r))))"  # the sheet takes its height in the next frame
LARGER = """k=>{const s=document.querySelector('#larger')||document.head.appendChild(Object.assign(document.createElement('style'),{id:'larger'}));s.textContent=k===1?'':`#dock .reading :is(.lb,.c),#dock .reading .v :is(small,b),#dock #loc-sub,#dock .timerow .pill{font-size:${12*k}px}#dock .reading .v{font-size:${18*k}px}#dock #loc-name{font-size:${20*k}px}#dock .timerow output{font-size:${14*k}px}`}"""
async def case(b, c, bad):
    name, sources, mode, before, then, must = c; ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    def ok(what, good, d=''): print('PASS' if good else 'FAIL', f'{name}: {what}', '' if good else f'[{str(d)[:700]}]', flush=True); bad.extend([] if good else [what])
    if before: await pg.add_init_script(before)
    await F.install(pg, mode=mode)
    for add in sources or []: await add(pg)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_function('window.__mwt', timeout=40000); await pg.wait_for_timeout(13000 if mode != 'up' else 4000)
    if then: await pg.evaluate(then); await pg.wait_for_timeout(1500)
    for w in WIDTHS:
        await pg.set_viewport_size({'width': w, 'height': 852 if w < 900 else 900}); await pg.wait_for_timeout(500); await pg.evaluate(DRAWN); s = await pg.evaluate(LOOK); t = {x['go']: x for x in s['tiles']}
        ok(f'{w} px: the right numbers and words', all(v in t[k]['v']['text'] and (not any_ or any(a in t[k]['c']['text'] for a in any_)) for k, (v, any_) in must.items()), {k: (x['v']['text'], x['c']['text']) for k, x in t.items()})
        ok(f'{w} px: everything inside its tile', not fits(s), fits(s))
        ok(f'{w} px: {"four across" if w >= 360 else "two by two"}', len({round(x["at"][1]) for x in s['tiles']}) == (1 if w >= 360 else 2), [x['at'] for x in s['tiles']])
        for k in (1.3, 2):
            await pg.evaluate(LARGER, k); await pg.evaluate("dispatchEvent(new Event('resize'))"); await pg.wait_for_timeout(350); await pg.evaluate(DRAWN); s = await pg.evaluate(LOOK); ok(f'{w} px, text {k:g} times as large: everything inside its tile', not fits(s, k), fits(s, k))
        await pg.evaluate(LARGER, 1); await pg.evaluate("dispatchEvent(new Event('resize'))")
    ok('no page errors', not errs, errs)
    while HELD and name.startswith('the answers'): await HELD.pop().abort()
    await ctx.close()
def near(a, b, by=1): return abs(a - b) <= by
async def look(b, bad):
    for w in WIDTHS[:5]:
        ctx = await b.new_context(viewport={'width': w, 'height': 852}, timezone_id='America/New_York', has_touch=True); pg = await ctx.new_page(); await F.install(pg)
        def ok(what, good, d=''): print('PASS' if good else 'FAIL', f'{w} px: {what}', '' if good else f'[{str(d)[:700]}]', flush=True); bad.extend([] if good else [what])
        await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.wait_for_timeout(3500); s = await pg.evaluate(LOOK); top = s['sheet'][1]; t = s['tiles']
        ok('a launch has its name alone, 20 px semibold', s['name']['text'] == 'Pier 4 Beach' and s['beside'] is None and (s['name']['size'], s['name']['weight']) == ('20px', '600'), (s['name'], s['beside']))
        ok('the time alone, at the left under the name, level with the date and Now', s['time']['text'].split()[0][0].isdigit() and near(s['time']['at'][0], s['name']['at'][0]) and s['time']['at'][1] >= s['name']['at'][3] and near(s['time']['at'][1] + s['time']['at'][3], s['now'][1] + s['now'][3], 2), s['time'])
        ok('the date and Now are 28 px high with 12 px text, 8 px apart, with 44 px to tap', all(near(x[3] - x[1], 28, .2) for x in (s['date'], s['now'])) and s['buttons'] == '12px' and near(s['now'][0] - s['date'][2], 8, .2) and all(a >= 44 and h >= 44 for a, h in s['taps']), (s['date'], s['now'], s['taps']))
        ok('the rows stand where the picture has them', near((s['now'][1] + s['now'][3]) / 2 - top, 95) and near((s['knob'][1] + s['knob'][3]) / 2 - top, 137) and near(s['frame'][1] - top, 158), [round(x - top, 1) for x in (s['now'][1], s['knob'][1], s['frame'][1], s['frame'][3])])
        ok('only Weather has an icon', [x['icon'] for x in t] == [False, False, False, True])
        ok('the words of a tile: 12 px, one color and weight, and only the arrows blue', all((x['lb']['size'], x['c']['size'], x['v']['size'], x['c']['weight'], x['c']['color']) == ('12px', '12px', '18px', '500', 'rgb(183, 203, 210)') for x in t) and all(x['arrow'][1] == 'rgb(121, 209, 255)' for x in t[:2]), t)
        ok('a screen reader still hears where the current and the wind go, and the weather', 'toward' in t[0]['says'] and 'degrees' in t[1]['says'] and 'chance of precipitation' in t[3]['says'], [x['says'] for x in t])
        ok('the wind\'s letters: there at 375 px and wider and two by two, not between', any(c.isalpha() for c in t[1]['c']['text']) == (w != 360), t[1]['c'])
        ok('the track is as wide as the tiles, and at Now the knob stands at its start', near(s['track'][0], s['frame'][0], .2) and near(s['track'][2], s['frame'][2], .2) and near(s['knob'][0], s['track'][0], .2), (s['track'], s['frame'], s['knob']))
        ok('lime before the knob, pale after it, no hours and no midnight mark', s['colors'] == ['rgb(184, 243, 93)', 'rgb(160, 188, 203)'] and s['marks'] == 0, s['colors'])
        box = await pg.locator('#scrub').bounding_box(); y = box['y'] + box['height'] / 2
        await pg.mouse.click(box['x'] + box['width'] - 1, y); await pg.wait_for_timeout(400); e = await pg.evaluate(LOOK); end = await pg.evaluate("[+document.querySelector('#t-range').value,+document.querySelector('#t-range').max]")
        ok('at the end of the day the knob stands at the track\'s end, and the lime reaches it', end[0] == end[1] and near(e['knob'][2], e['track'][2], .2) and near(e['fill'][2], (e['knob'][0] + e['knob'][2]) / 2, .2), (end, e['knob'], e['track'], e['fill']))
        await pg.mouse.click(box['x'] + box['width'] / 2, y); await pg.wait_for_timeout(400); m = await pg.evaluate(LOOK); ok('a tap on the track brings the knob there', near((m['knob'][0] + m['knob'][2]) / 2, box['x'] + box['width'] / 2, 3), m['knob'])
        await pg.click('#t-now'); await pg.wait_for_timeout(300)
        async def at(o): await pg.evaluate("o=>window.__mwt.set(o)", o); await pg.wait_for_timeout(300); return await pg.evaluate(LOOK)
        spot = {'lat': 40.7062, 'lon': -73.9977}; st = lambda n: {'focus': {'kind': 'station', 'id': 'NYH1920', 'name': n, 'sub': 'NOAA current station NYH1920', **spot}, 'view': None, 'unseen': False}
        n = await at(st('Brooklyn Bridge')); ok('a current station says so beside its name, 12 px, 8 px after it, with no number', n['beside'] and n['beside']['text'] == 'Current station' and n['beside']['size'] == '12px' and near(n['beside']['at'][0] - n['name']['at'][2], 8, 1) and n['beside']['at'][2] <= n['frame'][2], (n['name'], n['beside']))
        long = 'Alice Austen House/Buono Beach kayak launch'; n = await at(st(long)); ok('where that does not fit it goes, before the name is cut', n['beside'] is None, n['beside'])
        ok('a long name ends after a whole word, on one line, and a screen reader hears all of it', n['name']['text'].endswith('…') and long.startswith(n['name']['text'][:-1]) and long[len(n['name']['text']) - 1] in ' /' and n['name']['hears'] == long and n['name']['at'][2] <= n['frame'][2] + .5 and near(n['name']['at'][3] - n['name']['at'][1], s['name']['at'][3] - s['name']['at'][1]), n['name'])
        for name in ('East River', long):
            n = await at({'focus': None, 'view': {'kind': 'place', 'id': 'x', 'name': name, 'sub': 'x', **spot}, 'unseen': True}); ok(f'water that is off the map says so at the right, beside {name[:10]}', n['beside'] and n['beside']['text'] == 'Not in view' and near(n['beside']['at'][2], n['frame'][2]) and n['name']['at'][2] + 7 <= n['beside']['at'][0], (n['name'], n['beside']))
        n = await at({'view': {'kind': 'waterway', 'id': 'x', 'name': 'Hudson River', 'sub': 'Near Pier 66 kayak dock at Hudson River Park', **spot}, 'unseen': False}); ok('a whole waterway names the launch its readings are for', n['beside'] and n['beside']['text'].startswith('Near Pier 66') and n['beside']['at'][2] <= n['frame'][2] + .5 and n['beside']['at'][0] >= n['name']['at'][2], (n['name'], n['beside']))
        await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); gate = asyncio.Semaphore(3); await look(b, bad)
        async def one(c):
            async with gate: await case(b, c, bad)
        await asyncio.gather(*[one(c) for c in CASES]); await b.close()
    print('partial sheet:', 'all pass' if not bad else f'{len(bad)} failed'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
