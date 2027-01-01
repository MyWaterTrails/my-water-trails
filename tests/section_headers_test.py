"""One header row for every section of the full sheet (owner, Dec 31): title, ⓘ beside it, Chart and List at the far end of the same row. Made-up data.
Usage: python3 tests/section_headers_test.py"""
import asyncio, sys
import fixtures as F
from playwright.async_api import async_playwright
MEASURE = """()=>{const at=(e,c)=>{if(!e)return null;const r=e.getBoundingClientRect(),o=c.getBoundingClientRect();return {l:r.left-o.left,t:r.top-o.top,r:r.right-o.left,b:r.bottom-o.top}};
  return Object.fromEntries(['tidal','weather','swell','marine'].map(k=>{const c=document.querySelector('#g-'+k),g=c.querySelector('.ghead'),h=g.querySelector('h2');
    return [k,{title:h.textContent,wide:c.clientWidth,line:parseFloat(getComputedStyle(h).lineHeight),h:at(h,c),i:at(g.querySelector('.iconbtn'),c),about:g.querySelector('.iconbtn').getAttribute('aria-label'),seg:at(g.querySelector('.seg'),c),
      shows:g.querySelector('.seg')?.getAttribute('aria-label'),taps:[...g.querySelectorAll('.seg button')].map(b=>Math.max(b.offsetHeight,parseFloat(getComputedStyle(b,'::after').height)||0)),next:at(c.children[1],c),sub:c.querySelector('.swsub')&&{text:c.querySelector('.swsub').innerText.replace(/\\u00a0/g,' '),lines:Math.round((c.querySelector('.swsub').clientHeight-12)/(parseFloat(getComputedStyle(c.querySelector('.swsub')).fontSize)*1.4))}}]}))}"""
LARGER = "k=>{const all=[...document.querySelectorAll('#exp .card *')].filter(e=>!e.closest('svg')).map(e=>[e,parseFloat(getComputedStyle(e).fontSize)]);for(const [e,f] of all)e.style.fontSize=f*k+'px'}"  # text made larger, nothing else
OUT = """()=>{const bad=[];for(const c of document.querySelectorAll('#exp .card, #exp .sec>div')){const edge=c.getBoundingClientRect().right,w=document.createTreeWalker(c,NodeFilter.SHOW_TEXT);
  while(w.nextNode()){const n=w.currentNode,e=n.parentElement;if(!n.data.trim()||e.closest('svg,.hstrip,.across,.swscroll,[hidden]')||(e.closest('details:not([open])')&&!e.closest('summary')))continue;
    const r=document.createRange();r.selectNodeContents(n);const b=r.getBoundingClientRect(),end=e.closest('.swfix')?c.querySelector('.swscroll').getBoundingClientRect().left:edge;if(b.width&&b.right>end+1)bad.push(n.data.trim().slice(0,60)+' '+Math.round(b.right-end))}}return bad}"""  # text that runs past its card, or from a row's name into its values
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for w in (320, 360, 393, 430, 1280):
            ctx = await b.new_context(viewport={'width': w, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await F.install(pg); asked = []; pg.on('request', lambda r: asked.append(r.url))
            async def none(route): await route.fulfill(json={'latitude': 40.7, 'longitude': -74.0, 'hourly': {'time': [], 'wave_height': []}}, headers={'access-control-allow-origin': '*'})
            await pg.route('**/marine-api.open-meteo.com/**', none)  # so the card names NWS's own forecast cell
            def ok(name, good, d=''): print('PASS' if good else 'FAIL', f'{w}px', name, '' if good else f'[{d}]', flush=True); bad.extend([] if good else [name])
            await pg.goto(F.BASE + '#explore'); await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_selector('#g-swell .swsub', timeout=20000); await pg.wait_for_timeout(1500)
            m = await pg.evaluate(MEASURE); mid = lambda r: (r['t'] + r['b']) / 2
            ok('the titles, and the same names for a screen reader', [(x['title'], x['about'], x['shows']) for x in m.values()] == [('Tidal', 'About Tidal', 'Tidal display'), ('Weather', 'About Weather', 'Weather display'), ('Swell & Waves', 'About Swell & Waves', None), ('Marine Activity', 'About Marine Activity', None)], [(x['title'], x['about'], x['shows']) for x in m.values()])
            for k in ('tidal', 'weather'):
                x = m[k]; ok(f'{k}: Chart and List stand on the title\'s row, at its far end, clear of the ⓘ', abs(mid(x['seg']) - mid(x['h'])) <= 1.5 and abs(x['wide'] + 1 - x['seg']['r'] - x['h']['l']) <= 1.5 and x['seg']['l'] >= x['i']['r'], x)
                ok(f'{k}: what follows starts within 12 px of the switch, and does not touch it', 0 <= x['next']['t'] - x['seg']['b'] <= 12, x)
            ok('every one-line title stands at the same height, with its ⓘ beside it', max(abs(x['h']['t'] - m['tidal']['h']['t']) for x in m.values() if x['h']['b'] - x['h']['t'] < x['line'] * 1.5) <= 1 and all(abs(x['i']['l'] - x['h']['r']) <= 4 for x in m.values()), m)
            ok('tap areas are at least 44 px', all(x['i']['b'] - x['i']['t'] >= 44 and x['i']['r'] - x['i']['l'] >= 44 and all(t >= 44 for t in x['taps']) for x in m.values()), m)
            sub = m['swell']['sub']; ok('swell names the water, how far and which way, on one line', sub['lines'] == 1 and sub['text'].startswith('Upper Bay · ') and sub['text'].endswith(' mi SSW'), sub)
            for day in (0, 1, 40):
                for tab in ('wind', 'weather', 'precip'):
                    await pg.evaluate('([day,atmoTab])=>window.__mwt.set({day,atmoTab})', [day, tab]); await pg.wait_for_timeout(600); o = await pg.evaluate(OUT); ok(f'day {day}, {tab}: no text runs out of its card', not o, o)
            await pg.evaluate("window.__mwt.set({day:0,atmoTab:'wind'})"); await pg.wait_for_timeout(600)
            ok('no forecast is asked for at the harbor entrance', not any('40.3690,-73.7030' in u for u in asked))
            for big in (1.3, 2):
                await pg.evaluate("window.__mwt.set({day:1})"); await pg.wait_for_timeout(500); await pg.evaluate("window.__mwt.set({day:0})"); await pg.wait_for_timeout(700); await pg.evaluate(LARGER, big); await pg.wait_for_timeout(200); m = await pg.evaluate(MEASURE)
                if big < 2: o = await pg.evaluate(OUT); ok(f'text {big:g} times as large: no text runs out of its card', not o, o)
                ok(f'text {big:g} times as large: nothing covers anything, and the switch stays in the card', all(x['seg']['r'] <= x['wide'] + 1 and x['next']['t'] >= x['seg']['b'] - 1 and (x['seg']['l'] >= x['i']['r'] or x['seg']['t'] >= x['h']['b']) for x in (m['tidal'], m['weather'])) and all(x['h']['l'] >= 0 and x['i']['r'] <= x['wide'] + 1 for x in m.values()), m)
            await ctx.close()
        await b.close()
    print('section headers:', 'all pass' if not bad else f'{len(bad)} failed'); sys.exit(bool(bad))
asyncio.run(main())
