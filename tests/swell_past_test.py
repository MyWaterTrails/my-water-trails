"""Swell & Waves: a wave and its energy line are darker once their 3 hours have passed, and lighter for now and later (owner, Jan 1, 2027). By the real
time, never the time chosen, so a later day has no dark one. Made-up waves at a fixed time of day. Usage: python3 tests/swell_past_test.py"""
import os
os.environ['MWT_TEST_NOW'] = '2027-01-01T23:10:00Z'  # 6:10 PM in New York
import asyncio, datetime as dt, sys
import fixtures as F
from playwright.async_api import async_playwright
SET = """()=>{const M=window.__mwt,S=M.S,d=M.dayStart(),H=[1,1,2,2,2,3,3,3],T=[8,8,9,9,10,12,12,12];for(const k of Object.keys(S.waves)){
 const g={waveH:new Map(),waveP:new Map(),waveD:new Map(),swellH:new Map(),swellP:new Map(),swellD:new Map(),windH:new Map()};
 for(let i=0;i<48;i++){const j=Math.floor(i/3)%8;g.waveH.set(d+i*36e5,H[j]);g.waveP.set(d+i*36e5,T[j])}S.waves[k]={src:'nws',g,at:{here:true}};S.wavesAt[k]=Date.now()+1e9}M.set({sheet:'map'});M.set({sheet:'expanded'})}"""
READ = """()=>{const c=document.querySelector('#g-swell'),css=(e,k)=>getComputedStyle(e)[k],bg=(e)=>{for(;e;e=e.parentElement){const v=css(e,'backgroundColor');if(v!=='rgba(0, 0, 0, 0)')return v}};
 const hex=(h)=>{const d=document.createElement('i');d.style.color=h;document.body.append(d);const v=css(d,'color');d.remove();return v};
 const td=[...c.querySelectorAll('.swtd tr:last-child td')];
 return {lines:td.map(e=>css(e.querySelector('.eb'),'backgroundColor')),waves:[...c.querySelectorAll('.swchart>path')].map(e=>hex(e.getAttribute('stroke'))),faded:[...c.querySelectorAll('.swchart>path')].some(e=>+css(e,'opacity')<1),
  card:bg(c),green:td.filter(e=>e.classList.contains('sel')).map(bg)[0],band:hex(c.querySelector('.swchart>rect').getAttribute('fill')),sel:td.findIndex(e=>e.classList.contains('sel')),
  text:[...c.querySelectorAll('.swtd td')].map(e=>[css(e,'color'),bg(e)]).concat([...c.querySelectorAll('.swchart .ax,.swchart .sv')].map(e=>[css(e,'fill'),bg(c)])),said:[...c.querySelectorAll('[data-swi]')].map(e=>e.getAttribute('aria-label'))}}"""
def lum(c):
    v = [int(x) / 255 for x in c[c.index('(') + 1:-1].split(',')[:3]]; v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]; return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
def ratio(a, b): a, b = sorted((lum(a), lum(b)), reverse=True); return (a + .05) / (b + .05)
DARK, LIGHT = 'rgb(66, 155, 189)', 'rgb(121, 209, 255)'; bad = []; count = 0
def ok(name, good, got=''):
    global count; count += 1; print('PASS' if good else 'FAIL', name, '' if good else f'[{str(got)[:400]}]', flush=True); bad.extend([] if good else [name])
def first_dark(r, n): want = [DARK] * n + [LIGHT] * (8 - n); return r['lines'] == want and r['waves'] == want
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); await F.install(pg); ev = pg.evaluate
        await pg.goto(F.BASE + '#explore'); await pg.wait_for_function('window.__mwt&&Object.keys(window.__mwt.S.waves).length', timeout=40000); await ev("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(2500)
        async def read(act=None):
            if act: await ev(act)
            await pg.wait_for_timeout(700); return await ev(READ)
        r = await read(SET)
        ok('6:10 PM: 12 AM to 3 PM are darker; 6 PM, which holds the present, and 9 PM are lighter', r['sel'] == 6 and first_dark(r, 6), r)
        for i in (5, 7):
            r = await read(f"document.querySelector('#g-swell [data-swi=\"{i}\"]').click()")
            ok(f'the colors stay as they are when {"3 PM, a past time," if i == 5 else "9 PM, a later time,"} is chosen', r['sel'] == i and first_dark(r, 6), r)
            if i == 5: chosen = r
        on = [chosen['card'], chosen['green'], chosen['band']]
        ok('both blues stand out at least 3 to 1 on the card and on the green of a chosen column', all(ratio(c, g) >= 3 for c in (DARK, LIGHT) for g in on) and not chosen['faded'], [[round(ratio(c, g), 2) for g in on] for c in (DARK, LIGHT)])
        ok('no number or time fades: 4.5 to 1 or more, past ones too', all(ratio(a, g) >= 4.5 for a, g in chosen['text']), sorted({round(ratio(a, g), 2) for a, g in chosen['text']})[:5])
        ok('the time is always said, so the color is never the only sign', [s.split(':')[0].replace('\u202f', ' ') for s in chosen['said']] == ['12 AM', '3 AM', '6 AM', '9 AM', '12 PM', '3 PM', '6 PM', '9 PM'], chosen['said'])
        print('contrast: past', [round(ratio(DARK, g), 2) for g in on], 'now and later', [round(ratio(LIGHT, g), 2) for g in on], 'between them', round(ratio(DARK, LIGHT), 2), 'least text', round(min(ratio(a, g) for a, g in chosen['text']), 2))
        r = await read("window.__mwt.set({t:window.__mwt.dayStart()+4*36e5})"); ok('a time chosen on the slider changes no color', first_dark(r, 6), r)
        r = await read("window.__mwt.set({t:null,day:1})"); ok('a later day is all light', first_dark(r, 0), r)
        r = await read("window.__mwt.set({day:0})"); ok('back on today, the past is darker again', first_dark(r, 6), r)
        # the clock goes on while the sheet is open: 8:59 PM, then past 9 PM
        now = dt.datetime.fromtimestamp(await ev('Date.now()') / 1000, dt.timezone.utc); nine = dt.datetime(2027, 1, 2, 2, 0, tzinfo=dt.timezone.utc)
        await pg.clock.fast_forward(int((nine - now).total_seconds() - 45) * 1000); await pg.wait_for_timeout(1500); r = await ev(READ); ok('8:59 PM: the 6 PM wave is still now', first_dark(r, 6), r)
        await pg.clock.fast_forward(100 * 1000); await pg.wait_for_timeout(1500); r = await ev(READ); ok('after 9 PM it goes darker by itself', first_dark(r, 7), r)
        ok('no page errors', not errs, errs); await b.close()
    print(f'\n{count - len(bad)} of {count} passed'); sys.exit(1 if bad else 0)
asyncio.run(main())
