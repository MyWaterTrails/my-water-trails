import json
import re
"""Functional browser tests for the fresh Explore build. Fixture data only (see fixtures.py); not live NOAA/NWS.
Usage: python3 tests/explore_test.py [360 375 393 430 820 1280 data]"""
import asyncio, base64, datetime as dt, json, pathlib, re, sys
sys.path.insert(0, 'tests')
import fixtures as F
from overlap import OVER
from playwright.async_api import async_playwright

OUT = {}
SLACK_MS = int(F.SLACK.timestamp() * 1000)
WIDTHS = [(360, 780, 3), (375, 812, 3), (393, 852, 3), (430, 932, 3), (820, 1180, 2), (1280, 800, 1)]


def ok(name, cond, detail=''):
    OUT[name] = bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail else ''))


# the Map Type pictures as drawn: where each comes from, its size, and how many different tones it holds (a blank one holds 1)
TYPE_PICTURES = """(async()=>{const o=[];for(const b of document.querySelectorAll('#ov-layers [data-base]')){const i=b.querySelector('img');if(!i){o.push({type:b.dataset.base,own:false,w:0,h:1,tones:0});continue}
  try{await i.decode()}catch(e){}const c=document.createElement('canvas');c.width=c.height=24;const x=c.getContext('2d');let n=0;try{x.drawImage(i,0,0,24,24);const d=x.getImageData(0,0,24,24).data,k=new Set();for(let j=0;j<d.length;j+=4)k.add((d[j]>>3)+','+(d[j+1]>>3)+','+(d[j+2]>>3));n=k.size}catch(e){}
  o.push({type:b.dataset.base,own:i.src.startsWith('data:image/'),w:i.naturalWidth,h:i.naturalHeight||1,tones:n})}return o})()"""

async def picture(pg, name):
    """The top of the map as a small picture in the log, for a reviewer who can open only the log."""
    print('PICTURE', name, base64.b64encode(await pg.screenshot(type='jpeg', quality=45, scale='css', clip={'x': 0, 'y': 0, 'width': 393, 'height': 130})).decode())


async def open_page(p, w, h, dpr, mode='up', scheme='light'):
    b = await p.chromium.launch(args=['--no-sandbox'])
    ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 900, device_scale_factor=dpr, timezone_id='America/New_York', color_scheme=scheme)
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await F.install(pg, mode)
    await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(4000)
    return b, ctx, pg, errs


async def covers(pg, ok, tag, phone):
    """No speed covers anything: at each sheet size and zoom, while scrubbing, while the zoom changes, and when the sheet moves (review, Dec 27)."""
    bad, views, moving = [], 0, []
    was = await pg.evaluate("window.__mwt.S.sheet")
    async def look(name, into):
        for x in await pg.evaluate(OVER): into.append(f'{name}: {x}')
    for state in (('map', 'partial') if phone else ('partial',)):
        await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", state)
        for z in (10, 11, 12, 13.6, 14.6):
            await pg.evaluate("(z)=>window.__mwt.getMap().jumpTo({zoom:z})", z); await pg.wait_for_timeout(1700); views += 1; await look(f'{state} zoom {z}', bad)
            for step in range(1, 25, 3):  # the slider, 45 minutes a step, faster than the map settles
                await pg.evaluate("(k)=>{const M=window.__mwt;M.set({t:Math.ceil(Date.now()/9e5)*9e5+k*9e5,exact:false})}", step); await pg.wait_for_timeout(60); await look(f'{state} zoom {z} step {step}', moving)
            await pg.evaluate("window.__mwt.set({t:null})")
    ok(f'{tag} no speed covers an arrow, speed, pin or button at any zoom or sheet size ({views} views)', not bad, str(bad[:6]))
    ok(f'{tag} nor while scrubbing', not moving, str(moving[:6]))
    away = []
    await pg.evaluate("(()=>{const m=window.__mwt.getMap();m.jumpTo({zoom:14});m.easeTo({zoom:10.5,duration:900})})()")
    for _ in range(5): await pg.wait_for_timeout(170); n = len(await pg.evaluate(OVER)); away.append(n)
    await pg.wait_for_timeout(1700); end = await pg.evaluate(OVER)
    ok(f'{tag} zooming out settles with nothing covered', not end, f'{end[:4]}, while moving {away}')
    if phone:
        for state in ('map', 'partial', 'expanded', 'partial', 'map'):
            await pg.evaluate("(s)=>window.__mwt.set({sheet:s})", state); await pg.wait_for_timeout(1300)
            if state != 'expanded': await look(f'to {state}', bad)
        ok(f'{tag} moving between the three sheet sizes leaves nothing covered', not bad, str(bad[:6]))
    keep = await pg.evaluate("(()=>{const M=window.__mwt,f=JSON.stringify([M.S.focus,M.S.ref&&M.S.ref.id]);return f})()")
    await pg.evaluate("(s)=>{window.__mwt.set({sheet:s,t:null});window.__mwt.getMap().jumpTo({zoom:13.6})}", was); await pg.wait_for_timeout(1700)
    ok(f'{tag} the open place is the same after all that', keep == await pg.evaluate("(()=>{const M=window.__mwt,f=JSON.stringify([M.S.focus,M.S.ref&&M.S.ref.id]);return f})()"), keep[:120])


async def checks(p, w, h, dpr):
    tag = f'{w}px'; mobile = w < 900
    b, ctx, pg, errs = await open_page(p, w, h, dpr)
    ev = lambda c: pg.evaluate(c)
    S = lambda k: pg.evaluate(f'window.__mwt.S.{k}')
    setS = lambda o: pg.evaluate(f'window.__mwt.set({o})')

    # Allow concurrent fixture requests to complete before checking all four readings.
    await pg.wait_for_function("""() => document.querySelectorAll('#readings .v').length === 4 && [...document.querySelectorAll('#readings .v')].every(e => e.textContent.trim() !== '—')""", timeout=12000)
    labels = await ev("[...document.querySelectorAll('#readings .lb')].map(e=>e.textContent)")
    ok(f'{tag} readings Current, Wind, Tide Height, Weather', labels == ['Current', 'Wind', 'Tide Height', 'Weather'], str(labels))
    vals = await ev("[...document.querySelectorAll('#readings .v')].map(e=>e.textContent)")
    ok(f'{tag} all four readings have live values', all(v != '—' for v in vals), str(vals))
    ctxs = await ev("[...document.querySelectorAll('#readings .c')].map(e=>e.textContent).join(' | ')")
    ok(f'{tag} current phase in words', 'Flood' in ctxs or 'Ebb' in ctxs or 'Slack' in ctxs, ctxs)
    clip = await ev("[...document.querySelectorAll('#readings .lb, #readings .v')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.textContent+':'+e.scrollWidth+'/'+e.clientWidth)")
    ok(f'{tag} reading labels and values fit', not clip, str(clip))
    row = await ev("(()=>{const r=document.querySelector('.timerow');return [...r.children].filter(e=>!e.hidden&&e.offsetParent).filter(e=>e.getBoundingClientRect().right>r.getBoundingClientRect().right+1).map(e=>e.id+':'+Math.round(e.getBoundingClientRect().right)+'/'+Math.round(r.getBoundingClientRect().right))})()")
    ok(f'{tag} time row fits', not row, str(row))

    # map labels say Flood/Ebb/Slack
    ml = await ev("[...document.querySelectorAll('.mk.cur:not(.off) .lbl')].map(e=>e.textContent)")
    ok(f'{tag} map current badges show speed in kt or Slack', ml and all(re.fullmatch(r'(<0\.1|\d+\.\d) kt|Slack|Events', x) for x in ml), str(ml))
    await pg.wait_for_timeout(1500)
    sub = await ev("[...document.querySelectorAll('.mk.cur')].filter(e=>/^Test /.test(e.getAttribute('aria-label'))).map(e=>e.getAttribute('aria-label'))")
    ids = await ev("(window.__mwt.S.cst||[]).map(x=>x.id)")
    pos = await ev("(()=>{const m=window.__mwt.getMap(),c=m.getContainer().getBoundingClientRect(),S=window.__mwt.S;return [...document.querySelectorAll('.mk.cur')].map(e=>{const id=[...S.cst].find(s=>e.getAttribute('aria-label').startsWith(s.name.split(',')[0].replace(/\\s*\\(.*\\)/,'')))||null;const r=e.getBoundingClientRect();return {mlClass:e.classList.contains('maplibregl-marker'),cx:Math.round(r.left+r.width/2-c.left),cy:Math.round(r.top+r.height/2-c.top)}})})()")
    exp = await ev("(()=>{const m=window.__mwt.getMap();return [...document.querySelectorAll('.mk.cur')].map(e=>{const t=getComputedStyle(e).transform;return t})})()")
    ok(f'{tag} current markers keep MapLibre positioning (no arrow pushed off its station)', pos and all(p_['mlClass'] for p_ in pos), str(pos)[:200])
    drift = await ev("(()=>{const m=window.__mwt.getMap(),c=m.getContainer().getBoundingClientRect(),out=[];for(const e of document.querySelectorAll('.mk.maplibregl-marker')){if(getComputedStyle(e).position!=='absolute')out.push('not absolute');}return out.length?out.slice(0,3):'ok'})()")
    ok(f'{tag} every map marker is absolutely positioned', drift == 'ok', str(drift))
    await ev("window.__mwt.getMap().jumpTo({zoom:11})"); await pg.wait_for_timeout(1800)
    far = await ev("[...document.querySelectorAll('.mk.cur:not(.compact):not(.off) .lbl')].filter(l=>l.getBoundingClientRect().width>0).length")
    ok(f'{tag} speeds still show when zoomed far out', far > 0, str(far))
    await ev("window.__mwt.getMap().jumpTo({zoom:13.6})"); await pg.wait_for_timeout(1500)
    if w >= 1280:
        sc = await ev("(()=>{const off=[...document.querySelectorAll('.mk.cur:not(.model).off')].length;const n=+(/spatial arrows (\\d+)/.exec(window.__mwt.waterCheck())||[0,-1])[1];return {off,n,green:!!window.__mwt.getMap().getLayer('sup2')}})()")
        ok(f'{tag} station arrows are never hidden', sc['off'] == 0, str(sc))
        ok(f'{tag} spatial arrows: at most 140, and the small green supporting arrows are gone', 0 <= sc["n"] <= 140 and not sc['green'], str(sc))
        await ev("window.__mwt.getMap().jumpTo({zoom:11})"); await pg.wait_for_timeout(1500)
        z11 = await ev("+(/spatial arrows (\\d+)/.exec(window.__mwt.waterCheck())||[0,-1])[1]")
        ok(f'{tag} spatial arrows: none when zoomed far out', z11 == 0, str(z11))
        await ev("window.__mwt.getMap().jumpTo({zoom:13.6})"); await pg.wait_for_timeout(1200)
    ok(f'{tag} stations with other NOAA type codes or none are kept', 'SUB0005' in ids and 'SUB0006' in ids, str(ids))
    ok(f'{tag} a duplicate within half a mile of a harmonic station is dropped', 'SUB0007' not in ids and 'NYH1920' in ids, str(ids))
    shapes = await ev("[...document.querySelectorAll('.mk.cur .arw')].map(a=>a.dataset.shape)")
    ok(f'{tag} every loaded current station draws an arrow or Slack bar (not only harmonic stations)', len(shapes) >= (5 if w >= 820 else 2) and sub and all(x in ('arrow', 'bar') for x in shapes), str(shapes))
    ok(f'{tag} subordinate stations without a NOAA series show a modeled speed between published times', sub and all(('modeled between NOAA published times' in x) or ('Slack' in x) for x in sub), str(sub))
    gaps = await ev("""[...document.querySelectorAll('.mk.cur:not(.off):not(.compact)')].map(e=>{const g=e.querySelector('.arw path, .arw rect'),svg=g.ownerSVGElement,m=g.getScreenCTM(),n=g.getTotalLength(),b=e.querySelector('.lbl').getBoundingClientRect(),r=b.height/2,x0=b.left+r,x1=b.right-r,y=b.top+r;let d=1e9;
      for(let i=0;i<=400;i++){const q=g.getPointAtLength(n*i/400),p=svg.createSVGPoint();p.x=q.x;p.y=q.y;const s=p.matrixTransform(m);d=Math.min(d,Math.hypot(s.x-Math.max(x0,Math.min(x1,s.x)),s.y-y)-r)}return +(d-0.8*Math.hypot(m.a,m.b)).toFixed(2)})""")
    ok(f'{tag} every speed touches its arrow or sits at most 1 px away', gaps and all(-0.6 <= g <= 1.1 for g in gaps), str(gaps))
    looks = await ev("[...new Set([...document.querySelectorAll('.mk.cur .arw path')].map(p=>[p.getAttribute('d'),p.getAttribute('fill'),p.getAttribute('stroke-width')].join('|')))]")
    ok(f'{tag} one arrow style for stations and the harbor model', len(looks) == 1, str(looks))
    bat = await ev("(()=>{const e=[...document.querySelectorAll('.mk.cur')].find(x=>/^The Battery/.test(x.getAttribute('aria-label')));return e?[+e.querySelector('.arw').dataset.dir,e.getAttribute('aria-label')]:null})()")
    ok(f"{tag} a main station's arrow points NOAA's own way, not along the average line", bat is None or 'Slack' in bat[1] or (round(bat[0]) in (65, 245) and 'about' not in bat[1]), str(bat))
    if not getattr(checks, 'covered', None): checks.covered = True; await covers(pg, ok, tag, w < 900)
    sizes = await ev("[...document.querySelectorAll('.mk.cur:not(.compact)')].map(e=>e.getBoundingClientRect().width)")
    small = await ev("[...document.querySelectorAll('.mk.cur.compact')].map(e=>e.getBoundingClientRect().width)")
    ok(f'{tag} an arrow with no room for its speed is small, never hidden', all(17 <= w <= 19 for w in small), str(small))
    focus = await ev("(()=>{const e=document.querySelector('.mk.cur[data-focus=\"1\"]');return e?!e.classList.contains('compact'):null})()")
    ok(f'{tag} the open place\'s station shows its speed', focus is not False, str(focus))
    ok(f'{tag} arrows sized 32 to 46 px by speed', sizes and all(31 <= w <= 47 for w in sizes), str(sizes))
    bst = await ev("(()=>{const l=document.querySelector('.mk.cur .lbl');if(!l)return '';const c=getComputedStyle(l);return c.fontSize+'|'+c.color+'|'+c.backgroundColor})()")
    ok(f'{tag} badge is 13px white on the sheet colour', bst == '13px|rgb(255, 255, 255)|rgb(11, 34, 48)', bst)
    fam = await ev("(()=>{const l=document.querySelector('.mk.cur .lbl');return l?getComputedStyle(l).fontFamily:''})()")
    ok(f'{tag} badge uses Inter, not the map library font', fam.startswith('Inter'), fam)
    sl = await ev("(()=>{const r=document.getElementById('t-range'),th=document.querySelector('#scrub .thumb'),tr=document.querySelector('#scrub .track');return {max:+r.max,val:+r.value,left:Math.round(th.getBoundingClientRect().left-tr.getBoundingClientRect().left),tick:!!document.querySelector('#scrub .tick')}})()")
    ok(f'{tag} today slider starts at now (far left) and spans 24 hours, with no midnight mark (owner, Dec 30)', sl['max'] == 96 and sl['val'] == 0 and sl['left'] == 0 and not sl['tick'], str(sl))
    evm = await ev("[...document.querySelectorAll('.mk.cur .lbl')].map(e=>e.textContent).filter(t=>t==='Events').length")
    ok(f'{tag} no Events placeholder on the map', evm == 0, str(evm))
    ok(f'{tag} tide height marker is a rounded square', await ev("[...document.querySelectorAll('.mk.tide svg rect')].every(r=>+r.getAttribute('rx')>0) && document.querySelectorAll('.mk.tide svg rect').length>0") or not await ev("document.querySelectorAll('.mk.tide').length"))

    # Time slider: whole day, 15-minute steps, no tick labels, no Slack button
    ok(f'{tag} no Slack button in the time row', await ev("!document.getElementById('t-slack')"))
    ok(f'{tag} slider has no Now / hour labels', await ev("!document.getElementById('ticks')"))
    dt_txt = (await pg.text_content('#t-date')).strip()
    import re as _re
    ok(f'{tag} date button shows the date (e.g. Dec 15th)', bool(_re.match(r'^[A-Z][a-z]{2} \d{1,2}(st|nd|rd|th)$', dt_txt)), dt_txt)
    order = await ev("[...document.querySelectorAll('.timerow > *')].filter(e=>e.offsetParent).map(e=>e.id||e.className)")
    ok(f'{tag} Now sits right of the date button', order.index('t-date') < order.index('t-now'), str(order))
    ok(f'{tag} Now is shown as current at now', await ev("document.getElementById('t-now').getAttribute('aria-pressed')") == 'true')
    await pg.focus('#t-range')
    seen = []; key = 'ArrowLeft' if int(await ev("document.getElementById('t-range').value")) > 90 else 'ArrowRight'
    for _ in range(3):
        await pg.keyboard.press(key); await pg.wait_for_timeout(120); seen.append(await S('t'))
    ok(f'{tag} slider steps 15 minutes', all(t and t % 900000 == 0 for t in seen) and len(set(seen)) == 3, str(seen))
    await pg.click('#t-now'); await pg.wait_for_timeout(200)
    ok(f'{tag} Now restores present', await S('t') is None)
    ok(f'{tag} slider has no event marks or labels (decision)', await ev("document.querySelectorAll('#scrub .ev, #evlabels').length") == 0)
    sday = 0
    # exact slack is still inspectable from the Expanded event list and 'Next slack' link (tested below)
    # wind in knots by default
    wv = (await pg.text_content('#readings [data-go=wind] .v')).strip()
    ok(f'{tag} wind shows in knots by default', ' kt' in wv and 'mph' not in wv, wv)

    # return to reference: inactive at reference, active away
    ok(f'{tag} return inactive at reference', await ev("document.getElementById('c-ret').dataset.state") == 'at')
    await setS("{focus:{kind:'station',id:'NYH1927',name:'The Battery, 0.2 mi W of',sub:'NOAA current station',lat:40.701,lon:-74.019}}"); await pg.wait_for_timeout(400)
    st = await ev("document.getElementById('c-ret').dataset.state+'|'+document.getElementById('c-ret').getAttribute('aria-label')")
    ok(f'{tag} return active away', st.startswith('away|Return to Pier 4 Beach'), st)
    ret_d = await ev("document.querySelector('#c-ret path').getAttribute('d')"); route_d = await ev("document.querySelector('#nav [data-tab=route] path').getAttribute('d')")
    ok(f'{tag} return uses the v13 navigation arrow', ret_d == 'M27 5L5 14L14 18L18 27Z', ret_d)
    ok(f'{tag} no Return button in the partial sheet', await ev("document.querySelectorAll('#dock .retbtn').length") == 0)
    if w < 900:
        await setS("{sheet:'expanded'}"); await pg.wait_for_timeout(700)
        xs = await ev("(()=>{const b=document.getElementById('x-ret');return b?b.dataset.state+'|'+b.querySelector('path').getAttribute('d'):'missing'})()")
        ok(f'{tag} expanded sheet has an active Return with the v13 arrow', xs == 'away|M27 5L5 14L14 18L18 27Z', xs)
        await setS("{sheet:'partial'}"); await pg.wait_for_timeout(700)
    await pg.click('#c-ret'); await pg.wait_for_timeout(400)
    ok(f'{tag} return restores reference', await S('focus') is None)
    # the water in the middle of the map, once it has been moved (Pier 4 Beach is only where it starts)
    await setS("{view:{kind:'view',id:'v',name:'Hudson River',sub:'Near Pier 96',lat:40.7715,lon:-74.0}}"); await pg.wait_for_timeout(400)
    vw = await ev("[document.getElementById('loc-name').textContent,window.__mwt.line(),document.getElementById('c-ret').dataset.state,document.querySelectorAll('.mk.water').length].join('|')")
    ok(f'{tag} with nothing tapped the sheet names the water in the middle of the map, with no mark on it', vw == 'Hudson River|Near Pier 96|away|0', vw)
    await pg.click('#c-ret'); await pg.wait_for_timeout(400)
    ok(f'{tag} return goes back to the starting place', await S('view') is None and await ev("document.getElementById('loc-name').textContent") == 'Pier 4 Beach')

    # water tap -> area reading
    # a spot on the map with no marker or control on top (launches and landings show by default)
    await pg.wait_for_timeout(900)  # let model and spatial arrows settle before choosing the spot
    mp = await ev("(()=>{const m=document.getElementById('map').getBoundingClientRect();for(const fy of [0.25,0.3,0.2,0.35,0.15]){for(const fx of [innerWidth>=900?0.62:0.3,0.5,0.4,0.7,0.2,0.8]){const x=m.left+m.width*fx,y=m.top+m.height*fy,e=document.elementFromPoint(x,y);if(e&&e.tagName==='CANVAS')return [x,y]}}return [m.left+m.width*0.5,m.top+m.height*0.25]})()")
    await pg.mouse.click(mp[0], mp[1]); await pg.wait_for_timeout(700)
    f = await S('focus')
    ok(f'{tag} tapping water inspects an area', f and f['kind'] == 'water', str(f and f['name']))
    ok(f'{tag} tapped water is named by a place or the water, not by a station', f and f['name'] and not f['name'].startswith('Near ') and ' mi ' not in f['name'] and (f['name'].startswith('Off ') or f['name'] != 'Selected point'), str(f and f['name']))
    ok(f'{tag} coordinates read N and W', f and '° N, ' in f['sub'] and f['sub'].endswith('° W'), str(f and f['sub']))
    await setS("{focus:null}"); await pg.wait_for_timeout(300)

    # before NOAA's list of stations is here, the Current tile must not say there is no prediction
    was = await ev("(()=>{const S=window.__mwt.S;window.__was=[S.cst,S.model];window.__mwt.set({cst:null,model:null});return 1})()"); await pg.wait_for_timeout(200)
    tile = await pg.inner_text('#readings'); await ev("(()=>{window.__mwt.set({cst:window.__was[0],model:window.__was[1]});return 1})()"); await pg.wait_for_timeout(300)
    ok(f'{tag} Current says Loading until the station list is here', 'Loading' in tile and 'No prediction' not in tile, tile.replace('\n', ' '))
    # layers
    got = []; seen = lambda r: got.append(r.url[:80]) if r.resource_type == 'image' and not r.url.startswith('data:') else None; pg.on('request', seen)
    await pg.click('#c-layers'); await pg.wait_for_timeout(300)
    pics = await ev(TYPE_PICTURES); await pg.wait_for_timeout(700); pg.remove_listener('request', seen)
    ok(f'{tag} layers: the three Map Type pictures come with the page, none is blank, and opening Layers asks for no image', [p['type'] for p in pics] == ['standard', 'satellite', 'chart'] and all(p['own'] and p['w'] >= 330 and p['tones'] >= 8 for p in pics) and len({p['w'] / p['h'] for p in pics}) == 1 and not got, str([pics, got]))
    names = await ev("[...document.querySelectorAll('#ov-layers .lrow b')].map(e=>e.textContent)")
    ok(f'{tag} layers: Current arrows, Data stations, Tide height, Spatial currents, Launch & Landing, Shore Stops', names == ['Current arrows', 'Data stations', 'Tide height', 'Spatial currents', 'Launch & Landing', 'Shore Stops'], str(names))
    mt = await ev("[...document.querySelectorAll('#ov-layers .bases button')].map(b=>b.textContent.trim()+':'+b.getAttribute('aria-pressed'))")
    segs = await ev("[...document.querySelectorAll('.ghead > .seg')].map(e=>getComputedStyle(e).display)")
    ok(f'{tag} Charts/List switches keep their own style (not the map type control)', segs and all(d == 'flex' for d in segs), str(segs))
    ok(f'{tag} map type: Standard, Satellite, Nautical Chart as thumbnails; Standard selected', mt == ['Standard:true', 'Satellite:false', 'Nautical Chart:false'], str(mt))
    li = await ev("(()=>{const o=document.getElementById('ov-layers');return {icons:[...o.querySelectorAll('.lrow .lic2')].filter(e=>e.innerHTML.trim()).length,rows:o.querySelectorAll('.lrow').length,key:!!o.querySelector('.key'),link:!!o.querySelector('#l-key')}})()")
    ok(f'{tag} layers: every row has its map icon; the key moved to the glossary with a link to it', li['icons'] == li['rows'] and not li['key'] and li['link'], str(li))
    on = await ev("[...document.querySelectorAll('#ov-layers .lrow')].filter(b=>b.getAttribute('aria-checked')==='true').map(b=>b.dataset.layer)")
    ok(f'{tag} default layers: current arrows and data stations; Tide height off; Spatial currents, launches and landings on', sorted(on) == sorted(['currents', 'data', 'spatial', 'launch', 'landing']), str(on))
    nplace = await ev("document.querySelectorAll('.mk.place').length")
    ok(f'{tag} launches and landings show by default', nplace > 5, str(nplace))
    ok(f'{tag} removed places are gone (Pier 101, Buttermilk Beach)', not await ev("[...document.querySelectorAll('.mk.place')].some(e=>/Pier 101|Buttermilk Beach/.test(e.getAttribute('aria-label')))"))
    await pg.click('#ov-layers [data-layer=launch]'); await pg.wait_for_timeout(500)
    ok(f'{tag} Launch & Landing switch turns launches off (the place you picked stays)', await ev("document.querySelectorAll('.mk.place.launch:not(.ref)').length") == 0 and await ev("document.querySelectorAll('.mk.place.ref').length") == 1)
    ok(f'{tag} Layers has no note about a reference launch', 'reference launch' not in (await ev("document.getElementById('ov-layers').innerText")).lower())
    sup = "+(/spatial arrows (\\d+)/.exec(window.__mwt.waterCheck())||[0,-1])[1]"
    n_on = await ev(sup)
    await pg.click('#ov-layers [data-layer=spatial]'); await pg.wait_for_timeout(800)
    n_off = await ev(sup); feats_off = await ev("window.__mwt.getMap().querySourceFeatures('sup').length")
    ok(f'{tag} Spatial currents switch hides the spatial arrows', n_off == 0 and feats_off == 0, f'on {n_on}, off {n_off}, features {feats_off}')
    await pg.click('#ov-layers [data-layer=spatial]'); await pg.wait_for_timeout(1200)
    await ev("window.__mwt.getMap().fire('idle')"); await pg.wait_for_timeout(600)
    n_back = await ev(sup)
    ok(f'{tag} Spatial currents switch brings them back', n_on <= 0 or n_back > 0, f'on {n_on}, back {n_back}')
    await pg.click('#ov-layers [data-layer=spatial]'); await pg.wait_for_timeout(300)
    await pg.click('#ov-layers #l-reset'); await pg.wait_for_timeout(300)
    await pg.click('#ov-layers .x'); await pg.wait_for_timeout(200)

    # place overlay (pull-in condition)
    await setS("{layers:{currents:true,tides:true,spatial:false,launch:false,landing:true}}"); await pg.wait_for_timeout(500)
    await ev("(()=>{const els=[...document.querySelectorAll('.mk.place.landing')];for(const e of els){e.click();const o=document.getElementById('ov-place');if(!o.hidden&&/Condition:/.test(o.textContent))return;o.querySelector('.x')?.click()}})()"); await pg.wait_for_timeout(400)
    ov = await ev("document.getElementById('ov-place').hidden?'':document.getElementById('ov-place').textContent")
    ok(f'{tag} Shore Stop details keep the condition, with no outside credit', 'Shore Stop' in ov and 'Condition:' in ov and 'NYC Parks paddling map' not in ov and 'Source:' not in ov, ov[:80])
    await ev("document.querySelector('#ov-place .x')?.click()")
    await setS("{layers:{currents:true,tides:true,spatial:false,launch:false,landing:false}}")

    # expanded
    await setS("{sheet:'expanded'}"); await pg.wait_for_timeout(800)
    heads = await ev("[...document.querySelectorAll('#exp .ghead h2, #exp .srcacc summary h2')].map(e=>e.textContent)")
    want = ['Tidal', 'Weather', 'Swell & Waves', 'Marine Activity', 'Nearby launches & landings', 'Data, Sources & Glossary']
    ok(f'{tag} expanded sections in order', heads == want, str(heads))
    # Nearby places (owner, Dec 29): nearest first as before, each with its kind of place and nothing else; the title is 20 px
    nb = await ev("""(()=>{const c=[...document.querySelectorAll('#exp article.card')].find(a=>a.querySelector('h2')&&a.querySelector('h2').textContent==='Nearby launches & landings'),M=window.__mwt,by={};
      for(const id of M.placeIds()){M.openPlace(id);by[id]=document.querySelector('#ov-place .meta').innerText.split(' · ')}
      document.querySelector('#ov-place .x').click();
      const rows=[...c.querySelectorAll('.linkrow')].map(b=>({id:b.dataset.place,sub:b.querySelector('.sub').textContent,want:by[b.dataset.place][0]}));
      return {rows,title:getComputedStyle(c.querySelector('h2')).fontSize,other:getComputedStyle(document.querySelector('#exp .ghead:not(.near) h2')).fontSize}})()""")
    ok(f'{tag} Nearby: four places, each with its kind of place only, and no distance', len(nb['rows']) == 4 and all(r['sub'] == r['want'] and not re.search(r'\d|straight|\bmi\b|\bkm\b', r['sub']) for r in nb['rows']), str(nb['rows'])[:300])
    ok(f'{tag} Nearby: its title is 20 px, the condition section titles stay 24 px', nb['title'] == '20px' and nb['other'] == '24px', str([nb['title'], nb['other']]))
    await ev(f"document.querySelector('#exp [data-place=\"{nb['rows'][0]['id']}\"]').click()"); await pg.wait_for_timeout(500)
    ok(f'{tag} Nearby: a tap on a row still opens that place card', await ev("window.__mwt.S.place && window.__mwt.S.place.id") == nb['rows'][0]['id'])
    await ev("document.querySelector('#ov-place .x').click()")
    # Only places within 10 miles are nearby. Montauk has none, and New York's, 98 miles away, are not offered there (owner, Dec 30: "Build both")
    NEAR = "(()=>{const c=[...document.querySelectorAll('#exp article.card')].find(a=>a.querySelector('.near'));return {rows:c.querySelectorAll('.linkrow').length,text:c.innerText.replace(/\\s+/g,' ').trim()}})()"
    was = await ev("window.__mwt.S.view"); await setS("{sheet:'expanded',view:{kind:'view',id:'vm',name:'Lake Montauk',lat:41.065,lon:-71.922}}"); await pg.wait_for_timeout(700); far = await ev(NEAR)
    ok(f'{tag} Nearby at Montauk: none within 10 miles, and it says so', far['rows'] == 0 and far['text'] == 'Nearby launches & landings None listed within 10 miles yet.', str(far)[:300])
    await pg.evaluate("v=>window.__mwt.set({view:v})", was); await pg.wait_for_timeout(700); back = await ev(NEAR); ok(f'{tag} Nearby back in New York: four places again', back['rows'] == 4 and 'None listed' not in back['text'], str(back)[:300])
    # Every chart label reads on the dark card: none falls back to the browser's default black (report, Dec 19)
    dark = await ev("[...document.querySelectorAll('#exp svg text')].filter(t=>t.textContent.trim()&&getComputedStyle(t).fill==='rgb(0, 0, 0)').map(t=>t.textContent.trim()).slice(0,6)")
    ok(f'{tag} no chart text in default black', not dark, str(dark))
    ok(f'{tag} current and tide charts drawn', await ev("document.querySelectorAll('#p-current svg.chart, #p-tide svg.chart').length") == 2)
    ce = await ev("[...document.querySelectorAll('#p-current svg.chart, #p-tide svg.chart')].map(s=>({evt:s.querySelectorAll('text.evt').length,dots:s.querySelectorAll('circle').length,hours:[...s.querySelectorAll('text')].filter(t=>/^\\d{1,2} ?(AM|PM)$/i.test(t.textContent.trim())).length}))")
    ok(f'{tag} current and tide charts: a time at every event dot, no hour axis', all(c['evt'] > 0 and c['hours'] == 0 for c in ce), str(ce))
    lov = await ev("""(()=>{const out=[];for(const svg of document.querySelectorAll('#p-current svg.chart,#p-tide svg.chart')){const bs=[...svg.querySelectorAll('text.evt,text.evv')].map(t=>t.getBBox());
      for(let i=0;i<bs.length;i++)for(let j=i+1;j<bs.length;j++){const a=bs[i],c=bs[j];if(a.x<c.x+c.width&&a.x+a.width>c.x&&a.y<c.y+c.height&&a.y+a.height>c.y)out.push(i+'-'+j)}}return out})()""")
    ok(f'{tag} chart event labels never overlap (feedback, Dec 19)', lov == [], str(lov))
    # A finger on a chart never draws the keyboard focus outline (owner's phone, Dec 29); a keyboard still gets it.
    fo = "getComputedStyle(document.querySelector('#p-tide svg.chart')).outlineStyle"
    await pg.keyboard.press('Shift'); await ev("document.querySelector('#p-tide svg.chart').focus()"); kb = await ev(fo)
    await ev("document.querySelector('#p-tide svg.chart').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerId:1,clientX:200,clientY:0}))"); tp = await ev(fo)
    await ev("document.querySelector('#p-tide svg.chart').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,pointerId:1}))")
    await pg.keyboard.press('ArrowRight'); kb2 = await ev(fo)
    ok(f'{tag} charts: no focus outline from a touch, and the outline is back with the keyboard', kb == 'solid' and tp == 'none' and kb2 == 'solid', str([kb, tp, kb2]))
    await pg.keyboard.press('Escape'); await ev("document.activeElement.blur()")
    sec = await ev("[...document.querySelectorAll('.sec strong')].map(e=>e.textContent)")
    ok(f'{tag} visibility, sunset, moon, water temp have values', len(sec) == 4 and all(s != '—' for s in sec), str(sec))
    mn = await ev("(()=>{const m=document.querySelector('.sec .moon');return m?{pct:m.querySelector('strong').textContent,s:m.querySelector('.s').textContent,icon:!!m.querySelector('svg')}:null})()")
    ok(f'{tag} moon tile: lit %, phase name and next full or new moon, with an icon', bool(mn) and mn['icon'] and re.match(r'^\d{1,3}%$', mn['pct']) and re.search(r'(crescent|quarter|gibbous|moon)', mn['s']) and re.search(r'(Full|New) .*[AP]M', mn['s']), str(mn))
    su = await ev("(()=>{const d=[...document.querySelectorAll('.sec>div')].find(d=>/Sunset/.test(d.textContent)),s=d.querySelector('.s'),at=e=>{const m=e.match(/(\\d+):(\\d+)\\s*([AP])M/);return (m[1]%12+(m[3]==='P'?12:0))*60+ +m[2]};return {text:s.innerText,lines:Math.round(s.getBoundingClientRect().height/parseFloat(getComputedStyle(s).lineHeight)),after:at(s.innerText)-at(d.querySelector('strong').textContent)}})()")
    ok(f'{tag} sunset tile: civil dusk about half an hour after sunset, then sunrise', re.match(r'^Civil dusk \d{1,2}:\d\d\s[AP]M\nSunrise \d{1,2}:\d\d\s[AP]M$', su['text']) and 26 <= su['after'] <= 35, str(su))
    if w < 700: ok(f'{tag} sunset tile: dusk and sunrise each on one line', su['lines'] == 2, str(su))
    sw = await ev("document.getElementById('g-swell').textContent")
    # one forecast, the place's own: no Here and Outside the harbor tabs, and nothing left of the forecast at the harbor entrance (owner, Dec 31)
    ok(f'{tag} swell shows the place in view, with no tabs to another water', await ev("document.querySelectorAll('#g-swell [role=tab], #g-swell .seg').length") == 0 and 'Outside the harbor' not in await ev("document.querySelector('#exp').textContent"), sw[:120])
    ok(f'{tag} swell leaves the measurement at the harbor entrance to the ocean side, and Sources keeps it (owner, Jan 1, 2027)', 'harbor entrance' not in sw and 'NDBC buoy 44065' in await ev("document.querySelector('#exp .srcacc').textContent"), sw[-200:])
    ok(f'{tag} swell is the place\'s 3-hour chart with energy, and the NWS harbor forecast under it', await ev("!!document.querySelector('#g-swell .swchart')") and ' kJ' in sw and 'NWS marine forecast' in sw and 'New York Harbor' in sw and 'kW/m' not in sw and 'Demo data' not in sw, sw[:200])
    ok(f'{tag} swell uses the Open-Meteo wave model, with swell and wind waves split', 'Open-Meteo wave model' in sw and '≈' not in sw and await ev("!!document.querySelector('#g-swell .msplit')") and 'Swell 1.0 ft at 11 s from SSE' in sw, sw[:240])
    ok(f'{tag} swell never shows 0 ft (NWS whole feet: under half a foot reads <1 ft)', not re.search(r'(^|[^\d.])0 ft', sw), sw[:200])
    mt = await ev("document.getElementById('g-marine').innerText")
    smp = await ev("[...document.querySelectorAll('#g-marine .counts .badge.smp')].length")
    await ev("document.getElementById('m-toggle').click()"); await pg.wait_for_timeout(150)
    mtab = await ev("(()=>{const r=[...document.querySelectorAll('#m-types tbody tr')].map(t=>[...t.cells].map(c=>c.textContent));const sum=r.slice(0,-1).reduce((a,x)=>a+ +x[1],0);return {rows:r.length,total:r[r.length-1],sum,btn:document.querySelector('#m-toggle span').textContent}})()")
    ok(f'{tag} marine details: vessel types add up to the Total row, Hide details shown', mtab['total'] == ['Total', str(mtab['sum'])] and mtab['sum'] == 18 and mtab['btn'] == 'Hide details', str(mtab))
    await ev("document.getElementById('m-toggle').click()"); await pg.wait_for_timeout(150)
    ok(f'{tag} marine card: vessel counts labelled Sample, notices live', smp == 2 and 'not live traffic' in mt and 'Vessels reported' in mt, mt[:160])
    mc = await ev("document.querySelector('#m-notices strong').textContent")
    await ev("document.getElementById('m-notices').click()"); await pg.wait_for_timeout(500)
    mv = await ev("(()=>({hash:location.hash,h1:document.querySelector('#screen h1').textContent,n:document.querySelectorAll('#screen article.notice').length-document.querySelectorAll('#screen .region article').length,all:(document.getElementById('n-all')||{}).textContent||'',txt:document.getElementById('screen').textContent}))()")
    ok(f'{tag} marine notices: the count matches the notices it opens; land alerts (heat, winter storm) stay out', mv['hash'] == '#notifications-marine' and mv['h1'] == 'Marine notices' and str(mv['n']) == mc and 'Heat Advisory' not in mv['txt'] and 'Show all NWS alerts (6)' in mv['all'] and 'Winter Storm' not in mv['txt'], str({k: v for k, v in mv.items() if k != 'txt'}) + ' count ' + mc)
    await ev("document.getElementById('n-all').click()"); await pg.wait_for_timeout(500)
    ok(f'{tag} marine notices: Show all opens every NWS alert', await ev("location.hash") == '#notifications' and 'Heat Advisory' in await ev("document.getElementById('screen').textContent"))
    await ev("document.getElementById('n-back').click()"); await pg.wait_for_timeout(500)
    ok(f'{tag} notifications: Explore opens Explore after Show all, not the screen before', await ev("location.hash") == '#explore' and await ev("document.getElementById('screen').hidden"))
    await ev("location.hash='explore'"); await pg.wait_for_timeout(400); await setS("{sheet:'expanded'}"); await pg.wait_for_timeout(600)
    await ev("document.getElementById('m-toggle').click()"); await pg.wait_for_timeout(150)
    ok(f'{tag} marine details disclosure opens', not await pg.is_hidden('#m-types'))
    ok(f'{tag} no emergency wording', 'emergency' not in (await ev('document.body.innerText')).lower())
    ok(f'{tag} Wave Energy in kJ, never kW/m (decision, Dec 19)', 'kW/m' not in await ev('document.body.innerText'))
    # chart local cursor does not change global time
    t_before = await S('t')
    await ev("document.querySelector('#p-tide svg.chart').scrollIntoView({block:'center'})"); await pg.wait_for_timeout(200)
    box = await ev("(()=>{const r=document.querySelector('#p-tide svg.chart').getBoundingClientRect();return [r.left+r.width*0.6,r.top+r.height*0.5]})()")
    await pg.mouse.click(box[0], box[1]); await pg.wait_for_timeout(200)
    ro = (await ev("(()=>{const t=document.querySelector('#p-tide .ctip');return t&&!t.hidden?t.textContent:''})()")).strip()
    ok(f'{tag} tide chart cursor shows time and value in the bubble', 'ft' in ro and ('AM' in ro or 'PM' in ro), ro)
    tp = await ev("(()=>{const t=document.querySelector('#p-tide .ctip'),c=document.querySelector('#p-tide svg.chart').getBoundingClientRect(),r=t.getBoundingClientRect(),line=document.querySelector('#p-tide svg.chart g[visibility=visible] line');const l=line.getBoundingClientRect();return {tipMid:Math.round(r.left+r.width/2),line:Math.round(l.left),tipTop:Math.round(r.top-c.top),inside:r.left>=c.left-1&&r.right<=c.right+1}})()")
    ok(f'{tag} bubble sits at the top of the cursor line and inside the chart', tp['inside'] and abs(tp['tipMid'] - tp['line']) < 60 and tp['tipTop'] < 10, str(tp))
    ab = await ev("(()=>{const t=document.querySelector('#p-tide .ctip').getBoundingClientRect(),dot=document.querySelector('#p-tide svg.chart g[visibility=visible] circle').getBoundingClientRect(),grid=[...document.querySelectorAll('#p-tide svg.chart line')].map(l=>l.getBoundingClientRect().top);return {tipBottom:Math.round(t.bottom),dotTop:Math.round(dot.top),plotTop:Math.round(Math.min(...grid.filter(y=>y>t.bottom-60)))}})()")
    ok(f'{tag} bubble sits above the plot and never covers the dot', ab['tipBottom'] <= ab['dotTop'], str(ab))
    pz = await ev("(()=>{const c=document.querySelector('#p-tide svg.chart');return {hatch:!!c.querySelector('rect.past'),now:!!c.querySelector('line.nowline')}})()")
    ok(f'{tag} today chart: past dimmed and a thin Now line', pz['hatch'] and pz['now'], str(pz))
    acc = await ev("(()=>{const d=document.querySelector('#exp details.srcacc');return {exists:!!d,open:d&&d.open,disclaimer:!!d&&/Not for navigation/.test(d.nextElementSibling.textContent)}})()")
    ok(f'{tag} Data, Sources & Glossary collapsed by default, safety line visible', acc['exists'] and not acc['open'] and acc['disclaimer'], str(acc))
    gl = await ev("(()=>{const d=document.getElementById('srcacc');return {h:[...d.querySelectorAll('h3.acch')].map(e=>e.textContent),key:[...d.querySelectorAll('.key > span')].map(e=>e.textContent.trim()),terms:d.querySelectorAll('.gloss dt').length}})()")
    ok(f'{tag} Data, Sources & Glossary: map key, sources and glossary', gl['h'] == ['Map key', 'Sources', 'Glossary'] and gl['key'] == ['Flood', 'Ebb', 'Slack', 'Zoom in for its speed', 'Spatial currents', 'Data station', 'Tide station', 'Launch & Landing', 'Shore Stop'] and gl['terms'] >= 10, str(gl))
    ib = await ev("[...document.querySelectorAll('#exp [data-info]')].map(b=>b.dataset.info)")
    ok(f'{tag} ⓘ on Tidal, Weather and Swell (Marine has its own)', sorted(set(ib)) == ['swell', 'tidal', 'weather'] and await ev("!!document.getElementById('m-info')"), str(ib))
    await ev("document.querySelector('#exp [data-info=tidal]').click()"); await pg.wait_for_timeout(300)
    dl = await ev("(()=>{const d=document.getElementById('dlg');return {open:d.open,t:(d.querySelector('h2')||{}).textContent,gl:!!d.querySelector('#i-gl'),text:d.innerText}})()")
    ok(f'{tag} ⓘ opens a short explanation with a link to the glossary', dl['open'] and dl['t'] == 'About Tidal' and dl['gl'], str(dl)[:200])
    # NOAA gives every flood and every ebb its own maximum, usually four a day, so they are not "the strongest of the day" (owner, Dec 29)
    ok(f'{tag} About Tidal: Max Flood and Max Ebb are of each flood and each ebb', 'Max Flood and Max Ebb are the strongest predicted flow of each flood and each ebb.' in dl['text'] and 'of the day' not in dl['text'], dl['text'][-200:])
    await ev("document.getElementById('dlg').close()"); await pg.wait_for_timeout(200)
    ok(f'{tag} local cursor leaves global time alone', await S('t') == t_before)
    # the location card stacks its text, and closes when the sheet expands (decision, Dec 28)
    await setS("{sheet:'partial'}"); await pg.wait_for_timeout(500)
    for pid in ('dyckman-street-beach', 'pier-2-kayak-dock'):
        await ev("window.__mwt.openPlace && window.__mwt.openPlace('%s')" % pid); await pg.wait_for_timeout(500)
        cd = await ev("""(()=>{const o=document.querySelector('#ov-place'); if(o.hidden) return {open:false}; const k=[...o.children].map(e=>e.getBoundingClientRect()).filter(r=>r.height);
          return {open:true, n:k.length, stacked:k.every((r,i)=>!i||r.top>=k[i-1].top+4), fits:o.scrollWidth<=o.clientWidth+1}})()""")
        if cd.get('open'): break
    ok(f'{tag} location card: text stacked top to bottom, nothing cut off at the side', cd.get('open') and cd['n'] >= 4 and cd['stacked'] and cd['fits'], str(cd))
    # no verification line and no source name or link on any place card (owner, Dec 29)
    vl = await ev("""(()=>{const o=document.querySelector('#ov-place'),ids=window.__mwt.placeIds(),bad=[];for(const id of ids){window.__mwt.openPlace(id);if(o.querySelector('.vstat')||/verified/i.test(o.innerText)||o.querySelector('a[href^=http]'))bad.push(id)}return {n:ids.length,bad}})()""")
    ok(f'{tag} place cards: no verification line and no outside link on any of them', vl['n'] >= 80 and not vl['bad'], str(vl)[:300])
    # one card for everyone (owner, Dec 29): the kind of place, its water and borough, and one button, "Show conditions", across the
    # card. No card sets a launch or measures from one, the picked place's included; outlined buttons take the stronger outline.
    pc = await ev("""(()=>{const o=document.querySelector('#ov-place'),M=window.__mwt,ids=M.placeIds(),bad=[],words=/set as launch|reference launch|straight line|distance from/i;
      for(const id of ids){M.openPlace(id);const b=[...o.querySelectorAll('.acts button')].map(e=>e.innerText.trim());
        if(b.join()!=='Show conditions'||words.test(o.innerText)||o.querySelector('.meta').innerText.split(' · ').length!==3)bad.push(id)}
      M.openPlace(M.S.ref.id);const a=o.querySelector('.acts').getBoundingClientRect(),btn=o.querySelector('.acts button'),r=btn.getBoundingClientRect(),c=getComputedStyle(btn),k=document.createElement('i');
      k.style.color='var(--muted)';o.append(k);const mu=getComputedStyle(k).color;k.remove();
      return {n:ids.length,bad,picked:M.S.ref.id,meta:o.querySelector('.meta').innerText,spans:Math.abs(r.width-a.width)<1,h:r.height,line:c.borderTopColor===mu&&c.borderTopWidth==='1px',
        gone:!document.getElementById('ov-measure')&&!M.getMap().getSource('measure')}})()""")
    ok(f'{tag} place cards: every one has "Show conditions" alone, with no launch to set and no distance', pc['n'] >= 80 and not pc['bad'], str(pc)[:300])
    ok(f'{tag} the card of the picked place is the same as the others', pc['picked'] == 'pier-4-beach' and pc['meta'] == 'Launch & Landing · East River · Brooklyn', pc['meta'])
    ok(f'{tag} one button spans the card, at least 44 px tall, with the stronger outline', pc['spans'] and pc['h'] >= 44 and pc['line'], str(pc)[:300])
    ok(f'{tag} the distance panel and its line on the map are gone', pc['gone'])
    pin = await ev("(()=>{const e=document.querySelector('.mk.place.ref');return e&&{label:e.getAttribute('aria-label'),cur:e.getAttribute('aria-current'),n:document.querySelectorAll('.mk.place[aria-current]').length}})()")
    ok(f'{tag} the picked place keeps its pin; a screen reader hears it as the current one, not as a reference launch', bool(pin) and pin['label'] == 'Pier 4 Beach, Launch & Landing' and pin['cur'] == 'true' and pin['n'] == 1, str(pin))
    await ev("window.__mwt.openPlace('%s')" % pid); await pg.wait_for_timeout(400)
    if w < 900:
        # the sheet lowers while a card is open, so the card never covers Less and More, and returns after (owner, Dec 28)
        g = await ev("""(()=>{const c=document.querySelector('#ov-place').getBoundingClientRect(),s=document.querySelector('#sheet').getBoundingClientRect(),m=document.querySelector('#s-more').getBoundingClientRect(),
          e=document.elementFromPoint(m.x+m.width/2,m.y+m.height/2),b=document.querySelector('.ctrls').getBoundingClientRect();
          return {sheet:window.__mwt.S.sheet,top:Math.round(c.top),bottom:Math.round(c.bottom),sheetTop:Math.round(s.top),more:!!(e&&e.closest('#s-more')),btnTop:Math.round(b.top)}})()""")
        ok(f'{tag} location card: the sheet lowers to its smallest size, More can be tapped, the card ends above the sheet', g['sheet'] == 'map' and g['more'] and g['bottom'] <= g['sheetTop'] and g['top'] == g['btnTop'], str(g))
        await ev("document.querySelector('#ov-place .x').click()"); await pg.wait_for_timeout(600)
        ok(f'{tag} location card: closing it returns the sheet to the size it had', await S('sheet') == 'partial', str(await S('sheet')))
        await ev("window.__mwt.openPlace('%s')" % pid); await pg.wait_for_timeout(500)
        await setS("{sheet:'partial'}"); await pg.wait_for_timeout(700)
        ok(f'{tag} location card closes when the sheet is raised by hand, and the sheet stays where it was put', await ev("document.querySelector('#ov-place').hidden") is True and await S('sheet') == 'partial')
        await ev("window.__mwt.openPlace('%s')" % pid); await pg.wait_for_timeout(500)
    await setS("{sheet:'expanded'}"); await pg.wait_for_timeout(700)
    if w < 900: ok(f'{tag} location card closes when the sheet expands', await ev("document.querySelector('#ov-place').hidden") is True and await S('sheet') == 'expanded')
    # list mode and event inspection lowers the sheet
    await pg.click('[data-group=tidal][data-mode=list]'); await pg.wait_for_timeout(500)
    rows = await ev("document.querySelectorAll('#g-tidal .evlist tbody tr').length")
    tw = await ev("(()=>{const th=[...document.querySelectorAll('#g-tidal .evlist thead th')].map(e=>e.textContent);const d=[...document.querySelectorAll('#g-tidal .evlist tr.flood td.tw, #g-tidal .evlist tr.ebb td.tw')].map(e=>e.textContent);return {th,d}})()")
    ok(f'{tag} tidal list has a Toward column with compass and degrees', tw['th'] == ['Time', 'Event', 'Toward', 'Value'] and all(re.fullmatch(r'[NSEW]{1,3} \d{3}°', x) for x in tw['d']), str(tw))
    names = await ev("[...document.querySelectorAll('#g-tidal .evlist .slackr .lab span')].map(x=>x.textContent)")
    ok(f'{tag} event list names each slack before Flood or Ebb', all(n in ('Slack before Flood','Slack before Ebb') for n in names), str(names))  # late in the day there may be none left
    ok(f'{tag} tidal list has events', rows >= 1, str(rows))  # today's list starts at the last current event, so late in the day it is short
    fl = await ev("""(()=>{const S=window.__mwt.S, now=Date.now(); const evs=[...document.querySelectorAll('#g-tidal .evlist [data-event]')].map(b=>+b.dataset.event);
      const ids=Object.keys(S.cev); const all=ids.flatMap(k=>S.cev[k]).filter(e=>e.t<=now).map(e=>e.t); const past=evs.filter(t=>t<=now);
      return {first:evs[0], pastCur: past.filter(t=>all.includes(t)).length, earliestPast: past.length?Math.min(...past):null}})()""")
    nx = await ev("""(()=>{const S=window.__mwt.S, now=Date.now(), tr=[...document.querySelectorAll('#g-tidal .evlist tbody tr')], row=tr.findIndex(r=>r.classList.contains('dayrow'));
      const ev=tr.map((r,i)=>({i,t:+(r.querySelector('[data-event]')||{dataset:{}}).dataset.event,tide:r.classList.contains('tide')})).filter(e=>e.t), up=ev.filter(e=>e.t>now), day=t=>new Date(t).toLocaleDateString('en-US',{timeZone:'America/New_York'}),
        in_=new Set(ev.map(e=>e.t)), has=l=>l.length&&l.filter(e=>e.t>=ev[0].t&&e.t<=ev.at(-1).t).every(e=>in_.has(e.t)); // one station's whole list is there, first row to last
      return {cur:up.filter(e=>!e.tide).length, tide:up.filter(e=>e.tide).length, sorted:ev.every((e,k)=>!k||e.t>=ev[k-1].t), split:ev.every(e=>(day(e.t)!==day(now)&&e.t>now)===(row>=0&&e.i>row)),
        whole:Object.values(S.cev).some(l=>has(l))&&Object.values(S.thl).some(l=>has(l))}})()""")
    ok(f'{tag} tidal list today always has the next two current events and the next two tides, later ones under Tomorrow, and leaves out nothing between its first and last row (decisions, Dec 28 and 31)', nx['cur'] >= 2 and nx['tide'] >= 2 and nx['sorted'] and nx['split'] and nx['whole'], str(nx))
    al = await ev("(()=>{const r=document.querySelector('#g-tidal .evlist tr.nowrow td');return r?getComputedStyle(r).textAlign:'none'})()")
    ok(f'{tag} Now row in the tidal list is left aligned', al in ('left', 'start'), al)
    ok(f'{tag} tidal list today starts at the last current event before now', fl['first'] is not None and fl['pastCur'] == 1 and fl['earliestPast'] == fl['first'], str(fl))
    await pg.screenshot(path=f'tests/out/t_list_{w}.png')
    btn = pg.locator('#g-tidal .slackr [data-event], #g-tidal [data-event]').first
    if await btn.count():
        et = int(await btn.get_attribute('data-event'))
        await btn.click(); await pg.wait_for_timeout(700)
        ok(f'{tag} list event shows the map at exact time', await S('t') == et and (await S('sheet') == 'partial' or not mobile), str(await S('sheet')))
    else: ok(f'{tag} list event shows the map at exact time', False, 'slack row missing')
    await setS("{tideView:'charts',t:null,exact:false,sheet:'expanded'}"); await pg.wait_for_timeout(600)
    # weather tabs + list
    for tab in ['weather', 'precip', 'wind']:
        await pg.click(f'[data-tab={tab}]'); await pg.wait_for_timeout(250)
    await pg.click('[data-group=weather][data-mode=list]'); await pg.wait_for_timeout(400)
    rowsW = await ev("[...document.querySelectorAll('#g-weather .across th[scope=row]')].map(e=>e.textContent)")
    ok(f'{tag} weather list rows incl. gust and rain amount', 'Gust (kt)' in rowsW and 'Rain (in)' in rowsW, str(rowsW))
    tr = await ev("""(()=>{const S=window.__mwt.S, g=Object.values(S.wx||{}).map(w=>w&&w.g).filter(g=>g&&g.qpf), h=Math.floor(Date.now()/36e5)*36e5; const old=g.map(x=>x.qpf);
      g.forEach(x=>{x.qpf=new Map(x.qpf); x.qpf.set(h,0); x.qpf.set(h+36e5,0.002); x.qpf.set(h+72e5,0.01); x.qpf.set(h+108e5,null);}); window.__tr=()=>g.forEach((x,i)=>{x.qpf=old[i]}); return g.length})()""")
    await setS("{weatherView:'charts'}"); await pg.wait_for_timeout(400); await setS("{weatherView:'list'}"); await pg.wait_for_timeout(500)
    tc = await ev("(()=>{const r=[...document.querySelectorAll('#g-weather tr')].find(r=>/^Rain \\(in\\)/.test(r.innerText)); if(!r) return null; const td=[...r.querySelectorAll('td')]; return {t:td.slice(0,6).map(x=>x.innerText.trim()), a:td.slice(0,6).map(x=>x.firstElementChild&&x.firstElementChild.getAttribute('aria-label')), fits:td.slice(0,6).every(x=>x.scrollWidth<=x.clientWidth+1)}})()")
    await ev("window.__tr&&window.__tr()")
    k = tc['t'].index('<0.01') if tc and '<0.01' in tc['t'] else 0
    ok(f'{tag} weather list: a trace reads less than 0.01, a true zero stays 0 (decision, Dec 28)', k > 0 and tc['a'][k] == 'Less than 0.01 in' and tc['t'][k - 1] == '0' and tc['fits'] and '0.00' not in tc['t'], f'{tr} {tc}')
    ok(f'{tag} weather list: Feels like under Air temp, Rain chance renamed, group rules', rowsW.index('Feels like (°F)') == rowsW.index('Air temp (°F)') + 1 and 'Rain chance' in rowsW and 'Rain (%)' not in rowsW and await ev("document.querySelectorAll('#g-weather .across tr.grp').length") == 2, str(rowsW))
    hd = await ev("[...document.querySelectorAll('#g-weather .across thead th')].slice(1,3).map(e=>e.textContent)")
    hr0 = await ev("(()=>{const H=3600e3,h=Math.floor(Date.now()/H)*H-H;return new Date(h).toLocaleString('en-US',{timeZone:'America/New_York',hour:'numeric'}).replace(' ',' ')})()")
    midnight = await ev("new Date().getHours() === 0")  # in the midnight hour the hour before now is yesterday, so today starts at Now
    ok(f'{tag} weather list today starts one hour before now', len(hd) == 2 and ((not hd[0].startswith('Now') and hd[1].startswith('Now')) or (midnight and hd[0].startswith('Now'))), str(hd) + ' expected first ' + hr0)
    last = await ev("(()=>{const th=[...document.querySelectorAll('#g-weather .across thead th')];return th.length?th[th.length-1].textContent:''})()")
    ok(f'{tag} weather list runs to 12 AM', last.replace('\u202f', ' ').replace('\xa0', ' ').strip().endswith('12 AM'), last)
    await setS("{weatherView:'charts',atmoTab:'wind'}"); await pg.wait_for_timeout(500)
    await ev("document.querySelector('#ch-wind svg.chart').scrollIntoView({block:'center'})"); await pg.wait_for_timeout(200)
    wb = await ev("(()=>{const r=document.querySelector('#ch-wind svg.chart').getBoundingClientRect();return [r.left+r.width*0.8,r.top+r.height*0.6]})()")
    # touching the chart shows the hour in the header above it; lifting the finger brings the day back (decision, Dec 27)
    await pg.mouse.move(wb[0], wb[1]); await pg.mouse.down(); await pg.wait_for_timeout(200)
    wt = await ev("(()=>{const t=document.querySelector('#g-weather .readout.touch');return t?[...t.children].map(c=>c.textContent.replace(/\\s+/g,' ').trim()).join('|'):''})()")
    ok(f'{tag} wind header while touching: hour, speed and compass point, gusts, measured or forecast, no "from"', bool(re.fullmatch(r'\d{1,2} (AM|PM)\|\d+ (kt|mph) [NSEW]{1,3}\|(Gusts \d+ (kt|mph)|No gusts) · (Measured|Forecast)', wt)), wt)
    await pg.mouse.up(); await pg.wait_for_timeout(200)
    ok(f'{tag} wind header returns to the day when the finger lifts', not await ev("!!document.querySelector('#g-weather .readout.touch')") and bool(re.search(r'Gusts up to \d+|No gusts|No wind', await ev("document.querySelector('#g-weather .readout').innerText"))))
    wl = await ev("""(()=>{const svg=document.querySelector('#ch-wind svg.chart'),ps=[...svg.querySelectorAll('path')].filter(p=>p.getAttribute('stroke')==='var(--line)'&&p.getAttribute('fill')==='none');
      const g=[...svg.querySelectorAll('path')].filter(p=>p.getAttribute('stroke')==='var(--gust)');
      const xs=[...svg.querySelectorAll('line')].map(l=>+l.getAttribute('x1')).filter(x=>x>0);return {n:ps.length,gn:g.length,b:ps.map(p=>{const b=p.getBBox();return [Math.round(b.x),Math.round(b.x+b.width)]}),w:svg.viewBox.baseVal.width}})()""")
    ok(f'{tag} wind chart: one continuous wind line and one gust line (feedback, Dec 18)', wl['n'] == 1 and wl['gn'] == 1, str(wl))
    ok(f'{tag} wind chart: the line reaches the end of the day', wl['n'] == 1 and wl['b'][0][1] >= wl['w'] - 40, str(wl))
    wsl = await ev("(document.querySelector('#g-weather .wline')||{}).innerText||''")
    ok(f'{tag} wind summary names gusts and their time', not re.search(r'Now|Later|≈', wsl) and bool(re.search(r'Gusts may reach \d+ (kt|mph) around \d+', wsl)) and not await ev("!!document.querySelector('#g-weather .obsnote')"), wsl)
    await setS("{atmoTab:'weather'}"); await pg.wait_for_timeout(400)
    hs = await ev("[...document.querySelectorAll('#g-weather .hstrip .t')].map(e=>e.textContent.replace(/\\s/g,' '))")
    ok(f'{tag} hourly weather runs to 12 AM (feedback, Dec 18)', bool(hs) and hs[-1].endswith('12 AM'), str(hs[-3:]))
    # each hour reads time, icon, temperature, chance, then the amount when there is one (owner, Dec 28: as before Dec 28)
    hc = await ev("""(()=>{const S=window.__mwt.S,d=[...document.querySelectorAll('#g-weather .hstrip > div')];
      return {order:[...new Set(d.map(e=>[...e.children].map(c=>c.tagName==='svg'?'icon':c.className).join(' ')))], first:d[0]?d[0].querySelector('.t').textContent:'', pct:d.filter(e=>/^\\d+%$/.test(e.querySelector('.p').textContent)).length, n:d.length}})()""")
    ok(f'{tag} hourly weather: time, icon, temperature, chance in that order, every hour with its chance', all(o in ('t icon m p', 't icon m p q') for o in hc['order']) and hc['first'] != 'Now' and hc['pct'] == hc['n'], str(hc))
    wxl = await ev("(document.querySelector('#g-weather .wline')||{}).innerText||''")
    ok(f'{tag} weather line says only what changes, with its time, or is not there (Copy Matrix wx.summary; decision, Dec 28)', wxl == '' or (bool(re.fullmatch(r'([A-Z][^.]* (around|by) \d{1,2}\s[AP]M(, back around \d{1,2}\s[AP]M)?\.\s?){1,2}', wxl)) and 'range' not in wxl), wxl)
    hdr = await ev("(document.querySelector('#g-weather section').innerText||'')")
    ok(f'{tag} weather header: Feels like shown, H and L for the day', 'Feels like' in hdr and bool(re.search(r'H \d+° L \d+°', hdr)), hdr[:120])
    # Review findings 3.1 and 3.2 (Dec 19): a 60% chance with no amount never reads 0.00 in; missing words never show sun
    await ev("(()=>{const S=window.__mwt.S;for(const k in S.wx){const g=S.wx[k].g;S.wx[k]._q=g.qpf;S.wx[k]._p=g.pop;S.wx[k]._t=S.wx[k].text;g.qpf=new Map();g.pop=new Map([...g.pop].map(([t])=>[t,60]));S.wx[k].text=[];}})()")
    last = await ev("+new Date().toLocaleString('en-US',{timeZone:'America/New_York',hour:'numeric',hourCycle:'h23'})") == 23  # from 11 PM no hour is left today to give an amount for: look at tomorrow
    await setS("{atmoTab:'precip',day:%d}" % last); await pg.wait_for_timeout(500)
    rl = await ev("(document.querySelector('#g-weather .readout')||{}).innerText||''")
    ok(f'{tag} rain: 60% chance with no amount leads with the chance and shows no amount, never 0.00 in', '0.00' not in rl and '60' in rl and 'inches' not in rl, rl)
    await setS("{atmoTab:'weather',day:0}"); await pg.wait_for_timeout(500)
    ic = await ev("[...document.querySelectorAll('#g-weather .hstrip svg')].map(e=>e.getAttribute('aria-label'))")
    ok(f'{tag} weather: missing description shows a neutral icon labelled not available, never sun', bool(ic) and all(x == 'Weather description not available' for x in ic), str(ic[:3]))
    await ev("(()=>{const S=window.__mwt.S;for(const k in S.wx){const w=S.wx[k];if(w._q){w.g.qpf=w._q;w.g.pop=w._p;w.text=w._t;}}})()")
    await setS("{atmoTab:'precip'}"); await pg.wait_for_timeout(300); await setS("{atmoTab:'weather'}"); await pg.wait_for_timeout(300)
    il = await ev("[...document.querySelectorAll('#g-weather .hstrip svg')].map(e=>e.getAttribute('aria-label'))[0]")
    ok(f'{tag} weather icons carry the NWS words as their label', bool(il) and il != 'Weather description not available', str(il))
    fs = await ev("[...document.querySelectorAll('#exp .ghead h2, #exp .srcacc summary h2')].map(e=>getComputedStyle(e).fontSize)")
    # the four condition sections take 24 px; the two supporting ones under them, Nearby and Data, Sources & Glossary, match at 20 px (owner, Dec 29)
    ok(f'{tag} section titles are 24 px, and the two supporting titles match at 20 px', fs == ['24px', '24px', '24px', '24px', '20px', '20px'], str(fs))
    kv = await ev("[...document.querySelectorAll('#g-weather .readout.wxhead .kv')].map(e=>getComputedStyle(e).fontSize)")
    ok(f'{tag} section titles 24 px, larger than the key figure at 20 px (owner, Dec 28)', fs[0] == '24px' and bool(kv) and all(x == '20px' for x in kv), str(fs[:1]) + str(kv))
    ok(f'{tag} no icon in a section title', await ev("document.querySelectorAll('#exp .ghead h2 svg').length") == 0)
    ph = await ev("[...document.querySelectorAll('#exp .phead h3')].map(e=>e.textContent.trim()+' '+getComputedStyle(e).fontSize)")
    ok(f'{tag} sub-titles Current and Tide Height are the size of the key figures, 20 px (owner, Dec 29)', ph == ['Current 20px', 'Tide Height 20px'] and all(x == '20px' for x in kv), str(ph) + str(kv))
    swc = await ev("(()=>{const th=document.querySelector('#g-swell .swth th'),td=document.querySelector('#g-swell .swtd td');return th&&td?[getComputedStyle(th).color,getComputedStyle(td).color]:null})()")
    ok(f'{tag} swell row labels in the light text colour', bool(swc) and swc[0] == swc[1], str(swc))
    dark = await ev("[...document.querySelectorAll('#g-swell svg text')].filter(t=>t.textContent.trim()&&getComputedStyle(t).fill==='rgb(0, 0, 0)').length")
    ok(f'{tag} swell height scale readable (not default black)', dark == 0, str(dark))
    await setS("{atmoTab:'wind'}"); await pg.wait_for_timeout(300)
    await setS("{weatherView:'list'}"); await pg.wait_for_timeout(300)
    rows = await ev("[...document.querySelectorAll('#g-weather .across th[scope=row]')].map(t=>t.textContent)")
    wcell = await ev("(document.querySelector('#g-weather .across tr:nth-child(4) td .wdir')||{}).textContent||''")
    ok(f'{tag} weather list: one Wind row with arrow and compass point, no From row', 'From' not in rows and 'Wind' in rows and wcell.strip() in ('N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'), f'{rows} {wcell}')
    body = await ev("document.body.innerText")
    ok(f'{tag} wording: Max, never Peak; no bin numbers; no From in the Wind tile', 'Peak' not in body and not __import__('re').search(r'\bbin \d', body) and 'From ' not in await ev("document.getElementById('dock').textContent"))
    ok(f'{tag} Tide Height icon: neutral arrows over water in the card heading', 'M12 3.5V13' in await ev("document.querySelector('#p-tide .phead svg').innerHTML"))
    tt = await ev("(()=>{const b=document.querySelector('#readings [data-go=tide]');return {c:b.querySelector('.c').textContent,icons:[...document.querySelectorAll('#readings .lb svg')].map(e=>e.closest('.reading').dataset.go)}})()")
    ok(f'{tag} Tide Height tile says Rising or Falling in words, and only Weather has an icon (owner, Dec 30)', tt['c'] in ('Rising', 'Falling') and tt['icons'] in (['weather'], []), tt)
    vis = "(()=>{const m=window.__mwt.getMap();if(!m||!m.getLayer('base-satellite-usgs'))return 'no map';const sat=['satellite-usgs','satellite-nys'].map(k=>m.getLayoutProperty('base-'+k,'visibility')); return [...sat, window.__mwt.S.base==='chart'?'visible':'none'].join()})()"
    seq = [await ev(vis)]
    for bk in ('satellite', 'chart', 'standard'):
        await setS("{base:'%s'}" % bk); await pg.wait_for_timeout(250); seq.append(await ev(vis))
    bases = '|'.join(seq) if seq[0] != 'no map' else 'no map'
    ok(f'{tag} map selection: one base at a time, Standard by default and after reset (chart drawn: tests/hybrid_chart_test.py)', bases in ('no map', 'none,none,none|visible,visible,none|none,none,visible|none,none,none'), bases)
    await pg.click('[data-group=weather][data-mode=charts]')
    # date: day 9 is tidal only
    await setS("{day:9}"); await pg.wait_for_timeout(900)
    wtxt = await ev("document.getElementById('g-weather').textContent")
    ok(f'{tag} beyond 7 days: weather says not published, tides still shown', 'reach 7 days' in wtxt and await ev("document.querySelectorAll('#p-tide svg.chart').length") == 1, wtxt[:80])
    await setS("{day:0}"); await pg.wait_for_timeout(400)
    await pg.screenshot(path=f'tests/out/t_exp_{w}.png')
    await setS("{sheet:'partial'}"); await pg.wait_for_timeout(500)

    # nav and screens
    nvi = await ev("(()=>{const a=document.querySelector('#nav [data-tab=explore]'),g=(k)=>document.querySelector('#nav [data-tab='+k+'] svg');return {circle:!!a.querySelector('svg circle'),d:a.querySelector('svg path').getAttribute('d'),label:a.textContent.trim(),same:['route','trip','settings'].every(k=>g(k).getAttribute('stroke-width')===g('explore').getAttribute('stroke-width')&&g(k).getBoundingClientRect().width===g('explore').getBoundingClientRect().width)}})()")
    ok(f'{tag} Explore in the navigation is the map icon, not the magnifying glass, at the size and line weight of the other three', not nvi['circle'] and nvi['d'].startswith('M3 6l5-2') and nvi['label'] == 'Explore' and nvi['same'], str(nvi))
    nav = await ev("[...document.querySelectorAll('#nav a')].map(a=>a.textContent.trim())")
    ok(f'{tag} nav Explore, Route, Trip, Settings', nav == ['Explore', 'Route', 'Trip', 'Settings'], str(nav))
    await pg.click('#c-bell'); await pg.wait_for_timeout(400)
    ok(f'{tag} notifications show live NWS alerts', 'Small Craft Advisory' in await ev("document.getElementById('screen').textContent"))
    nl = await ev("[...document.querySelectorAll('#screen article.notice')].filter(a=>!a.matches('[data-cg]')).map(a=>({c:a.className,l:a.querySelector('.lvl').textContent,bg:getComputedStyle(a).backgroundColor}))")
    lv = [x['l'].lstrip('!i').split(' · ')[0] for x in nl]
    ok(f'{tag} notifications: official NWS types, Warning, Watch, Advisory, Statement, in that order', lv == ['Warning', 'Warning', 'Watch', 'Advisory', 'Advisory', 'Statement'] and len({x['bg'] for x in nl}) == 3, str(lv))
    ex = await ev("(()=>{const s=document.querySelector('#screen');return {h:[...s.querySelectorAll('h2')].map(e=>e.textContent),t:/Sample data|Example notices/.test(s.textContent)}})()")
    ok(f'{tag} notifications: only live notices, no samples (owner, Dec 27)', ex['h'][:2] == ['Weather alerts', 'Coast Guard notices'] and not ex['t'], str(ex))
    cg = await ev("(()=>{const s=document.querySelector('#screen'),t=[...s.querySelectorAll('article.notice h3')].map(e=>e.textContent);return {near:[...s.querySelectorAll('article.notice')].filter(a=>a.matches('[data-cg]')&&!a.closest('.region')).map(a=>a.querySelector('h3').textContent),rest:s.querySelectorAll('.region article').length,ex:/Exception: human-powered vessels/.test(s.textContent),who:/example|\\d{3}[-. ]\\d{3}[-. ]\\d{4}/i.test(s.textContent)}})()")
    ok(f'{tag} notifications: Coast Guard notices near the default launch, Pier 66 exception and fireworks among them, the rest one tap away, no reporter shown', any('Pier 66' in x for x in cg['near']) and any('Fireworks' in x for x in cg['near']) and cg['rest'] > 0 and cg['ex'] and not cg['who'], str(cg))
    ok(f'{tag} notifications: NWS WHAT and WHERE shown as summary and place', await ev("(()=>{const a=[...document.querySelectorAll('#screen article.notice')].find(x=>x.querySelector('h3').textContent==='Small Craft Advisory');const l=[...a.querySelectorAll('.cghead>p')].map(e=>e.textContent);return l[0].endsWith('Advisory · Weather')&&l[1].includes('Winds 20 to 25 kt')&&/^(Until|From|[A-Z][a-z]{2})/.test(l[2])&&l[3].includes('New York Harbor')&&l.length===4&&!/NYC area/.test(a.textContent)})()"))
    await ev("location.hash='explore'"); await pg.wait_for_timeout(300)
    if mobile:
        # sheet drag: from partial, drag the handle up -> expanded, then down -> map
        g = await ev("(()=>{const r=document.getElementById('grab').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
        await pg.mouse.move(g[0], g[1]); await pg.mouse.down(); await pg.mouse.move(g[0], g[1] - 200, steps=8); await pg.mouse.up(); await pg.wait_for_timeout(600)
        ok(f'{tag} drag handle up expands', await S('sheet') == 'expanded', await S('sheet'))
        await setS("{sheet:'partial'}"); await pg.wait_for_timeout(500)
        await pg.wait_for_function("!document.getElementById('sheet').getAnimations().length")  # a slow machine is still moving the sheet, and the handle with it
        g = await ev("(()=>{const r=document.getElementById('grab').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
        await pg.mouse.move(g[0], g[1]); await pg.mouse.down(); await pg.mouse.move(g[0], g[1] + 160, steps=8); await pg.mouse.up(); await pg.wait_for_timeout(600)
        ok(f'{tag} drag handle down shows full map', await S('sheet') == 'map', await S('sheet'))
        vis = await ev("getComputedStyle(document.getElementById('readings')).display")
        ok(f'{tag} full map hides the four readings', vis == 'none', vis)
        await pg.screenshot(path=f'tests/out/t_map_{w}.png')
    ok(f'{tag} no page errors', not errs, '; '.join(errs)[:300])
    await b.close()


async def data_states(p):
    b, ctx, pg, errs = await open_page(p, 393, 852, 3)
    await pg.evaluate("location.hash='diag'"); await pg.wait_for_timeout(800)
    dg = await pg.text_content('#screen') or await pg.evaluate("document.body.innerText")
    ok('diagnostics: shows NOAA type codes, markers drawn and the water check', 'NOAA type codes received' in dg and 'drawn on the map now' in dg and 'Water check' in dg and 'spatial arrows' in dg, dg[:300])
    await pg.evaluate("location.hash='explore'"); await pg.wait_for_timeout(500)
    await ctx.set_offline(True); await pg.evaluate("dispatchEvent(new Event('offline'))"); await pg.wait_for_timeout(500)
    msg = (await pg.text_content('#net') or '').strip()
    ok('offline: status shown', msg.startswith('No connection'), msg)
    vals = await pg.evaluate("[...document.querySelectorAll('#readings .v')].map(e=>e.textContent)")
    ok('offline: loaded readings stay visible', all(v != '—' for v in vals), str(vals))
    await pg.screenshot(path='tests/out/t_offline.png')
    await ctx.set_offline(False); await pg.evaluate("dispatchEvent(new Event('online'))"); await pg.wait_for_timeout(1500)
    ok('reconnect: status clears', await pg.is_hidden('#net'))
    ok('offline: no page errors', not errs, '; '.join(errs)[:200]); await b.close()
    for mode, expect, miss in [('noaa-down', 'Tide Height and current stations didn’t load', ['Tide Height']), ('nws-down', 'Weather alerts, Wind and Weather didn’t load', ['Wind', 'Weather']), ('all-down', 'Weather alerts, Coast Guard notices, Current, Wind, Tide Height, Weather and current stations didn’t load', ['Current', 'Wind', 'Tide Height', 'Weather'])]:
        b, ctx, pg, errs = await open_page(p, 393, 852, 3, mode)
        await pg.evaluate("sessionStorage.clear();localStorage.clear()")
        # NWS requests retry twice (1.5 s, then 4 s) before they count as failed, so wait for the status
        try: await pg.wait_for_function("e => (document.querySelector('#net')?.textContent || '').trim().startsWith(e)", arg=expect, timeout=12000)
        except Exception: pass
        msg = (await pg.text_content('#net') or '').strip()
        ok(f'{mode}: the notice names what is missing', msg.startswith(expect), msg)
        items = await pg.evaluate("[...document.querySelectorAll('#readings .reading')].map(b=>[b.querySelector('.lb').textContent,b.querySelector('.v').textContent])")
        ok(f'{mode}: affected readings show a dash, not zero', all(v == '—' for n, v in items if n in miss), str(items))
        if mode == 'noaa-down':
            c = await pg.evaluate("(()=>{const b=document.querySelector('#readings [data-go=current]');return [b.innerText.replace(/\\s+/g,' '),b.getAttribute('aria-label'),!!b.querySelector('.arr')]})()")
            ok('noaa-down: Current falls back to the harbor model, an arrow alone on the tile (owner, Dec 30); a screen reader and the full sheet name the model', 'model' not in c[0] and 'harbor model' in c[1] and c[2], c)
        await pg.click('#net .tx'); await pg.wait_for_timeout(400)
        after = await pg.evaluate("[...document.querySelectorAll('#readings .reading')].map(b=>[b.querySelector('.lb').textContent,b.querySelector('.v').textContent])")
        ok(f'{mode}: closed, the notice stays away and the tiles keep their dash', await pg.is_hidden('#net') and all(v == '—' for n, v in after if n in miss), str(after))
        await pg.screenshot(path=f'tests/out/t_{mode}.png')
        ok(f'{mode}: no page errors', not errs, '; '.join(errs)[:200]); await b.close()
    # The notice is about what is on screen (owner, Dec 28): one failed request for a station out of view says nothing
    b, ctx, pg, errs = await open_page(p, 393, 852, 3)
    await pg.evaluate('window.__mwt.getMap().jumpTo({zoom:12.3})'); await pg.wait_for_timeout(1500)
    net = "(()=>{const e=document.querySelector('#net');return e.hidden?'':e.innerText.trim()})()"
    order = await pg.evaluate("(()=>{const M=window.__mwt,c=M.getMap().getCenter();return [...M.S.cst].sort((a,b)=>Math.hypot(a.lon-c.lng,a.lat-c.lat)-Math.hypot(b.lon-c.lng,b.lat-c.lat)).map(s=>s.id)})()")
    gone = "([ids,on])=>{const M=window.__mwt;for(const i of ids)if(on)M.S.cgone[i]=M.dayStart();else delete M.S.cgone[i];M.S.net.noaa=on?'error':'ok';M.set({})}"
    async def fails(ids, on=True): await pg.evaluate(gone, [ids, on]); await pg.wait_for_timeout(300); return await pg.evaluate(net)
    n = await fails(order[-1:]); ok('a station out of view failed, every reading on screen is there: no notice', n == '', n); await fails(order[-1:], False)
    n = await fails(order[:1]); ok('a station in view failed: the notice names it', n.startswith('Current at ') and 'didn’t load. Trying again.' in n, n)
    await pg.click('#net .tx'); await pg.wait_for_timeout(300); ok('its X closes it', await pg.evaluate(net) == '')
    await pg.evaluate('window.__mwt.set({})'); await pg.wait_for_timeout(300); ok('closed, it stays closed while that station is still missing', await pg.evaluate(net) == '')
    n = await fails(order[1:2]); ok('another reading going missing shows it again', n.startswith('2 current stations'), n)
    await fails(order[:2], False); ok('everything back: no notice', await pg.evaluate(net) == '')
    n = await fails(order[:1]); ok('the same station failing again later shows it again', n.startswith('Current at '), n)
    await fails(order[:1], False)
    old = "(h)=>{const M=window.__mwt,S=M.S,p=S.focus||S.view||S.ref,k=p.lat.toFixed(3)+','+p.lon.toFixed(3);S.wx[k].got=Date.now()-h*36e5;S.wxfail[k]=true;M.set({})}"
    await pg.evaluate(old, 0.5); await pg.wait_for_timeout(300); ok('a forecast half an hour old that could not be renewed: no notice', await pg.evaluate(net) == '', await pg.evaluate(net))
    await pg.evaluate(old, 2); await pg.wait_for_timeout(300); n = await pg.evaluate(net); ok('one over an hour old says when it came', n.startswith('Wind and Weather last loaded at '), n)
    ok('the notice: no page errors', not errs, '; '.join(errs)[:200]); await b.close()
    # Weather alerts and Coast Guard notices that can't be loaded are said on the map (owner, Dec 28): until then only the bell's spoken label had it
    b, ctx, pg, errs = await open_page(p, 393, 852, 2); down = {'on': True}
    async def cut(route): await (route.abort() if down['on'] else route.fallback())
    ok('alerts and notices are there: no notice', await pg.evaluate(net) == '', await pg.evaluate(net))
    await pg.route('**/alerts/active**', cut); await pg.reload()
    try: await pg.wait_for_function(f"{net}!==''", timeout=12000)
    except Exception: pass
    n = await pg.evaluate(net); ok('weather alerts could not be loaded: the map says so', n == 'Weather alerts didn’t load. Trying again.', n)
    await pg.wait_for_timeout(1500); await picture(pg, 'alerts')
    await pg.click('#net .tx'); await pg.wait_for_timeout(300); ok('its X closes it', await pg.evaluate(net) == '')
    down['on'] = False; await pg.evaluate("(async()=>{const M=window.__mwt;M.S.alerts=false;M.refresh()})()"); await pg.wait_for_timeout(1500)
    ok('alerts are back: no notice, and the bell counts them', await pg.evaluate(net) == '' and await pg.locator('#c-bell .badge').count() == 1, await pg.evaluate(net))
    await pg.evaluate("(()=>{const M=window.__mwt;M.S.alertsMissed=true;M.S.alertsAt=Date.now()-5*6e4;M.set({})})()"); await pg.wait_for_timeout(300); ok('one missed check, 5 minutes on: no notice', await pg.evaluate(net) == '', await pg.evaluate(net))
    await pg.evaluate("(()=>{const M=window.__mwt;M.S.alertsAt=Date.now()-20*6e4;M.set({})})()"); await pg.wait_for_timeout(300); n = await pg.evaluate(net); ok('20 minutes without a full check: it says when alerts were last checked', bool(re.fullmatch(r'Weather alerts last checked at \d+:\d\d\s[AP]M\. Trying again\.', n)), n)
    await picture(pg, 'old alerts')
    await pg.evaluate("(()=>{const M=window.__mwt;M.S.alertsMissed=false;M.S.cg=false;M.set({})})()"); await pg.wait_for_timeout(300); n = await pg.evaluate(net); ok('Coast Guard notices could not be loaded: the map says so', n == 'Coast Guard notices didn’t load. Trying again.', n)
    # the forecast fails while the alerts answer: the full sheet said Loading for good
    down['on'] = True; await pg.unroute('**/alerts/active**'); await pg.evaluate('sessionStorage.clear()'); await pg.route('**/gridpoints/**', cut); await pg.reload(); await pg.wait_for_timeout(9500)
    n = await pg.evaluate(net); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(700); w = await pg.inner_text('#g-weather')
    ok('no forecast while alerts answer: the full sheet says it could not be loaded, with Try again', n.startswith('Wind and Weather didn') and 'could not be loaded' in w and await pg.locator('#g-weather [data-retry=nws]').count() == 1, (n, w))
    ok('missing alerts: no page errors', not errs, '; '.join(errs)[:200]); await b.close()
    b, ctx, pg, errs = await open_page(p, 393, 852, 3, 'up', 'dark')
    await pg.screenshot(path='tests/out/t_dark.png')
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(800)
    await pg.screenshot(path='tests/out/t_dark_exp.png')
    ok('dark scheme: no page errors', not errs); await b.close()
    # Dark is the app theme for testing, whatever the phone's system setting is
    b, ctx, pg, errs = await open_page(p, 393, 852, 3, 'up', 'light')
    bg = await pg.evaluate("getComputedStyle(document.getElementById('sheet')).backgroundColor")
    ok('dark theme applies with a light system setting', bg == 'rgb(11, 34, 48)', bg)
    await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(700)
    acts = "[...document.querySelectorAll('.sheet-acts button')].filter(x=>!x.hidden).map(x=>x.textContent.trim())"
    vis = await pg.evaluate(acts)
    ok('map state: More only, no title (decision, Dec 18)', vis == ['More'] and not await pg.evaluate("document.querySelector('#s-title')") and 'Conditions' not in await pg.evaluate("document.querySelector('.sheet-acts').textContent"), str(vis))
    await pg.click('#s-more'); await pg.wait_for_timeout(700)
    ok('More raises the sheet one step, to Partial', await pg.evaluate("window.__mwt.S.sheet") == 'partial')
    vis = await pg.evaluate(acts)
    ok('partial state: Less on the left, More on the right', vis == ['Less', 'More'], str(vis))
    top = await pg.evaluate("""(()=>{const c=document.createElement('canvas').getContext('2d'),g=document.querySelector('#grab span').getBoundingClientRect(),out={handle:g.top,size:[]};
      for(const id of ['s-less','s-more']){const e=document.querySelector('#'+id+' span'),r=document.createRange();r.selectNodeContents(e);const b=r.getBoundingClientRect(),s=getComputedStyle(e);c.font=s.fontWeight+' '+s.fontSize+' '+s.fontFamily;const m=c.measureText('M');out[id]=+(b.top+(b.height-m.fontBoundingBoxAscent-m.fontBoundingBoxDescent)/2+m.fontBoundingBoxAscent-m.actualBoundingBoxAscent).toFixed(2);out.size.push(s.fontSize)}return out})()""")
    ok('Less and More: 14 px, tops level with the top of the handle', top['size'] == ['14px', '14px'] and all(abs(top[k] - top['handle']) <= 1 for k in ('s-less', 's-more')), str(top))
    gap = "(()=>{const t=document.querySelector('#scrub .thumb').getBoundingClientRect().bottom;return Math.round((document.querySelector('%s').getBoundingClientRect().top-t)*10)/10})()"
    part = await pg.evaluate(gap % '#readings'); await pg.evaluate("window.__mwt.set({sheet:'map'})"); await pg.wait_for_timeout(700); full = await pg.evaluate("Math.round((innerHeight-document.querySelector('#scrub .thumb').getBoundingClientRect().bottom)*10)/10")
    # the navigation is hidden on the full map (owner, Dec 31); the slider keeps the room it had above the navigation, now above the phone's edge or home bar
    ok('slider: the gap to the edge of the phone in Full Map is the one of its own picture (owner, Dec 31), and in Partial the tiles follow the slider by 11 px (owner, Dec 30)', abs(full - 20.5) <= 1.5 and abs(part - 11) <= 1.5, f'{part} and {full} px')
    ok('Full Map hides the navigation', await pg.evaluate("getComputedStyle(document.querySelector('#nav')).visibility") == 'hidden')
    await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(700)
    await pg.click('#s-more'); await pg.wait_for_timeout(700)
    ok('More from Partial opens the full sheet', await pg.evaluate("window.__mwt.S.sheet") == 'expanded')
    vis = await pg.evaluate(acts)
    ok('full sheet: Less only', vis == ['Less'], str(vis))
    box = await pg.evaluate("(()=>{const r=document.getElementById('sheet').getBoundingClientRect(),s=getComputedStyle(document.getElementById('sheet'));return [r.top,r.bottom,innerHeight,s.borderTopLeftRadius,s.borderTopWidth]})()")
    ok('full sheet fills the screen: no strip of map above it', abs(box[0]) <= 0.5 and box[1] >= box[2] - 0.5 and box[3] == '0px' and box[4] == '0px', str(box))
    await pg.click('#s-less'); await pg.wait_for_timeout(700)
    ok('Less from the full sheet goes back one step, to Partial', await pg.evaluate("window.__mwt.S.sheet") == 'partial')
    await pg.click('#s-less'); await pg.wait_for_timeout(700)
    ok('Less from Partial shows the map only', await pg.evaluate("window.__mwt.S.sheet") == 'map')
    sz = await pg.evaluate("(()=>{const r=document.querySelector('#s-more').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})()")
    ok('More is at least 44 px tall', sz[1] >= 44, str(sz))
    # NOAA data stations: markers from MDAPI lists, latest Actual readings on tap
    nd = await pg.evaluate("document.querySelectorAll('.mk.data').length")
    ok('data stations show from NOAA water level, met and current meter lists', nd == 3, str(nd))
    ok('tide station marker is not doubled where a data station sits', await pg.evaluate("document.querySelectorAll('.mk.tide').length") == 0)
    await pg.evaluate("[...document.querySelectorAll('.mk.data')].find(e=>e.getAttribute('aria-label').includes('The Battery')).click()"); await pg.wait_for_timeout(900)
    rows = await pg.evaluate("[...document.querySelectorAll('#ov-place table.obs th')].map(e=>e.textContent)")
    ok('The Battery shows water level, wind, air and water temperature', rows == ['Water level', 'Wind', 'Air temp', 'Water temp'], str(rows))
    # a station card is like a place card (owner, Dec 29): one button across the card, and no distance from the picked place,
    # since nobody plans a trip to a station. The sheet it opens has the tide height with everything else.
    sb = await pg.evaluate("(()=>{const o=document.querySelector('#ov-place'),a=o.querySelector('.acts').getBoundingClientRect();return {b:[...o.querySelectorAll('.acts button')].map(e=>{const r=e.getBoundingClientRect();return [e.innerText.trim(),Math.abs(r.width-a.width)<1,r.height]}),meta:o.querySelector('.meta').innerText}})()")
    ok('station card: Show conditions alone, across the card, at least 44 px tall', sb['b'] == [['Show conditions', True, sb['b'][0][2]]] and sb['b'][0][2] >= 44, str(sb))
    ok('station card: says what the station measures, and no distance from the picked place', sb['meta'] == 'NOAA data station 8518750 · Water level · Weather', sb['meta'])
    await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(900)
    ok('Show conditions on a station opens the sheet there, with its tide height', await pg.evaluate("document.querySelector('#loc-name').textContent") == 'The Battery' and 'Tide Height' in await pg.inner_text('#readings'), await pg.inner_text('#loc-name'))
    await pg.evaluate("window.__mwt.set({focus:null})"); await pg.wait_for_timeout(500)
    await pg.evaluate("[...document.querySelectorAll('.mk.data')].find(e=>e.getAttribute('aria-label').includes('The Battery')).click()"); await pg.wait_for_timeout(900)
    wtxt = await pg.evaluate("[...document.querySelectorAll('#ov-place table.obs td')].map(e=>e.textContent).join(' | ')")
    ok('station wind reads in knots from NOAA english units', '12 kt from WSW · G16' in wtxt, wtxt)
    ok('readings are labeled Actual', 'Actual · Point' in await pg.text_content('#ov-place'))
    await pg.click('#ov-place .x'); await pg.wait_for_timeout(300)
    await pg.evaluate("[...document.querySelectorAll('.mk.data')].find(e=>e.getAttribute('aria-label').includes('Narrows')).click()"); await pg.wait_for_timeout(900)
    ctext = await pg.evaluate("[...document.querySelectorAll('#ov-place table.obs tr')].map(e=>e.textContent).join(' | ')")
    ok('current meter shows measured current toward its direction', 'Current (measured)' in ctext and '1.6 kt toward SSW' in ctext, ctext)
    await pg.click('#ov-place .x'); await pg.wait_for_timeout(300)
    await pg.evaluate("[...document.querySelectorAll('.mk.data')].find(e=>e.getAttribute('aria-label').includes('Kings Point')).click()"); await pg.wait_for_timeout(900)
    krows = await pg.evaluate("[...document.querySelectorAll('#ov-place table.obs th')].map(e=>e.textContent)")
    ok('a missing NOAA reading is left out, not shown as zero', krows == ['Water level'], str(krows))
    await pg.click('#ov-place .x'); await pg.wait_for_timeout(300)
    # Swell & Waves (decision, Dec 19): real NWS waves only, never demo values; trend summary
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(900)
    pl = json.load(open('src/data/places.json')); r0 = await pg.evaluate("window.__mwt.S.ref"); swells = {}
    for i in ('denyse-pier-fort-hamilton-beach', 'pier-84-kayak-dock', 'kaiser-park'):
        q = next(x for x in pl if x['id'] == i); await pg.evaluate("r=>window.__mwt.set({ref:r})", {'kind': 'place', 'id': q['id'], 'name': q['name'], 'sub': q['waterway'], 'lat': q['lat'], 'lon': q['lon']}); await pg.wait_for_timeout(1500)
        await pg.wait_for_function("!document.getElementById('g-swell').innerText.includes('Loading')", timeout=12000)
        swells[i] = (await pg.evaluate("document.getElementById('g-swell').innerText"), await pg.evaluate("!!document.querySelector('#g-swell .swchart')"), await pg.evaluate("document.querySelector('#g-swell .swsub')?.textContent.replace(/\\u00a0/g,' ')"))
    nar, hud, sea = swells.values()
    ok('swell: the line by the date always names the water the waves are for, for the place\'s own cell and the wave model too, and is not there without a chart', nar[2] == 'Today · The Narrows' and hud[2] is None and sea[2].startswith('Today · Lower Bay · Open-Meteo wave model'), str((nar[2], hud[2], sea[2])))
    ok('swell: where the wave model has no values, the chart falls back to the NWS forecast for that water', 'Open-Meteo' not in nar[0] and nar[1], nar[0][:160])
    ok('swell: Pier 84 on the Hudson has no wave forecast near it, and says so in place of another water\'s', 'No local wave forecast available' in hud[0] and not hud[1], hud[0][:200])
    await pg.evaluate("r=>window.__mwt.set({ref:r})", r0); await pg.wait_for_timeout(1500)
    ml = await pg.evaluate("[...document.querySelectorAll('#g-swell .mline span:not(.sub)')].map(e=>e.textContent)")
    ok('swell: harbor forecast line by period; "becoming" is not read as another wave train', ml == ['Today: waves 1 to 2 ft', 'Tonight: waves 2 to 3 ft, SW 2 ft at 3 s, 6.6 kJ'] or ml == ['Tonight: waves 2 to 3 ft, SW 2 ft at 3 s, 6.6 kJ'], str(ml))
    # the rest of the card on NWS's own grid, at the place above where the wave model has no values
    q = next(x for x in pl if x['id'] == 'denyse-pier-fort-hamilton-beach'); await pg.evaluate("r=>window.__mwt.set({ref:r})", {'kind': 'place', 'id': q['id'], 'name': q['name'], 'sub': q['waterway'], 'lat': q['lat'], 'lon': q['lon']}); await pg.wait_for_timeout(1500)
    swinfo = await pg.evaluate("(()=>{const dir=[...document.querySelectorAll('#g-swell .swth th')].some(t=>t.textContent==='From');return {badge:!!document.querySelector('#g-swell .badge'),rows:document.querySelectorAll('#g-swell .swt.swtd tr').length,dir}})()")
    ok('swell card: real NWS waves, no Demo badge, a From row only when NWS gives a direction', not swinfo['badge'] and swinfo['rows'] == (5 if swinfo['dir'] else 4), str(swinfo))
    ok('swell card: no demo values anywhere in the app', 'Demo data' not in await pg.evaluate("document.body.innerText"))
    await pg.evaluate("document.querySelector('#g-swell [data-swi=\"5\"]').scrollIntoView({inline:'center',block:'center'})"); await pg.click('#g-swell [data-swi="5"]'); await pg.wait_for_timeout(300)
    sel = await pg.evaluate("(()=>({top:[...document.querySelectorAll('#g-swell .swm strong')].map(e=>e.textContent),col:[...document.querySelectorAll('#g-swell .swt.swtd tr:nth-child(2) td')].map(e=>e.textContent)[5]}))()")
    ok('swell card: choosing 3 PM shows that interval in the numbers', sel['top'][0] == sel['col'], str(sel))
    ek = await pg.evaluate("(()=>{const L=[...document.querySelectorAll('#g-swell .swth th')].map(e=>e.textContent);const c=n=>[...document.querySelectorAll('#g-swell .swt.swtd tr:nth-child('+(L.indexOf(n)+1)+') td')].map(e=>e.textContent);const H=c('Height'),T=c('Period'),E=c('Energy');const out=[];for(let i=0;i<H.length;i++){const h=parseFloat(H[i]),t=parseFloat(T[i]);if(h>0&&t>0){const f=(a,b)=>1.962*(a*0.3048)**2*b**2;out.push([parseFloat(E[i].replace('<','')),f(h-0.05,t-0.5)-0.06,f(h+0.05,t+0.5)+0.06])}}return out})()")
    ok('swell card: Wave Energy (kJ) = 1.962 × H² (m) × T² (s) for every interval, within display rounding', bool(ek) and all(lo <= v <= hi for v, lo, hi in ek), str(ek))
    eu = await pg.evaluate("(()=>{const L=[...document.querySelectorAll('#g-swell .swth th')].map(e=>e.textContent),E=[...document.querySelectorAll('#g-swell .swt.swtd tr:nth-child('+(L.indexOf('Energy')+1)+') td')];return {cells:E.map(e=>e.textContent),top:[...document.querySelectorAll('#g-swell .swm strong')].pop().textContent,lines:E.map(e=>{const r=document.createRange();r.selectNode(e.firstChild);return r.getClientRects().length})}})()")
    ok('swell card: kJ stands beside every Energy number, on one line, in the table and on top', len(eu['cells']) == 8 and all(re.fullmatch(r'<?[\d.]+ kJ|–', x) for x in eu['cells'] + [eu['top']]) and any('kJ' in x for x in eu['cells']) and set(eu['lines']) == {1}, str(eu))
    ok('swell card: no line under the table says the table again (owner, Jan 1, 2027)', await pg.evaluate("document.querySelectorAll('#g-swell .wline').length") == 0)
    await pg.evaluate("(()=>{const S=window.__mwt.S;for(const k in S.waves){const w=S.waves[k];if(w&&w.g){w.g.waveP=new Map();w.g.waveP2=new Map();}}window.__mwt.set({day:0})})()"); await pg.wait_for_timeout(800)
    await pg.evaluate("document.querySelector('#g-swell [data-swi=\"5\"]').scrollIntoView({inline:'center',block:'center'})"); await pg.click('#g-swell [data-swi="5"]'); await pg.wait_for_timeout(300)
    nper = await pg.evaluate("[...document.querySelectorAll('#g-swell .swm strong')].map(e=>e.textContent)")
    ok('swell card: no period from NWS leaves period and energy empty, never invented', nper[1] == '–' and nper[-1] == '–' and 'Demo data' not in await pg.evaluate("document.getElementById('g-swell').textContent"), str(nper))
    ax = await pg.evaluate("[...document.querySelectorAll('#g-swell .swaxis .ax')].map(e=>e.textContent).filter(t=>/^\\d+$/.test(t))")
    ok('swell chart: fixed 0 to 10 ft scale for small swells', ax == ['0', '2', '4', '6', '8', '10'], str(ax))
    ok('swell: significant wave height explained once, in Data & sources', 'highest third of waves' in await pg.evaluate("document.querySelector('#exp details.srcacc').textContent") and 'highest third' not in await pg.evaluate("document.getElementById('g-swell').textContent"))
    sws = await pg.evaluate("(()=>{const sc=document.querySelector('#g-swell .swscroll');return {cols:document.querySelectorAll('#g-swell .swt.swtd tr:first-child td').length,scrolls:sc.scrollWidth>sc.clientWidth,first:document.querySelector('#g-swell .swt.swtd td').textContent}})()")
    ok('swell: whole day in 8 intervals from 12 AM, scrolling sideways', sws['cols'] == 8 and sws['scrolls'] and sws['first'].startswith('12'), str(sws))
    await pg.evaluate("(()=>{const S=window.__mwt.S;for(const k in S.waves){const w=S.waves[k];if(w&&w.g&&w.g.waveH){for(const t of w.g.waveH.keys())w.g.waveH.set(t,12.4);w.g.waveP=new Map([...w.g.waveH.keys()].map(t=>[t,11]));}}window.__mwt.set({day:0})})()"); await pg.wait_for_timeout(800)
    await pg.click('#g-swell [data-swi="1"]'); await pg.wait_for_timeout(300)
    ax2 = await pg.evaluate("[...document.querySelectorAll('#g-swell .swaxis .ax')].map(e=>e.textContent).filter(t=>/^\\d+$/.test(t))")
    top = await pg.evaluate("(()=>{const p=[...document.querySelectorAll('#g-swell .swchart path')];return p.length?Math.min(...p.map(e=>e.getBBox().y)):-1})()")
    ok('swell chart: a 12.4 ft swell extends the scale to 15 ft and stays inside the chart', ax2 == ['0', '5', '10', '15'] and top > 30, str(ax2) + ' top ' + str(top))
    await pg.evaluate("r=>window.__mwt.set({ref:r})", r0); await pg.wait_for_timeout(800)
    await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(500)
    # bottom navigation stays on every tab
    for tab in ['route', 'trip', 'settings']:
        await pg.evaluate(f"location.hash='{tab}'"); await pg.wait_for_timeout(400)
        vis = await pg.evaluate("(()=>{const n=document.getElementById('nav').getBoundingClientRect();const e=document.elementFromPoint(n.left+n.width/2,n.top+n.height/2);return !!e.closest('#nav')})()")
        ok(f'bottom navigation is visible and tappable on {tab}', vis)
    await pg.click('#nav [data-tab=explore]'); await pg.wait_for_timeout(500)
    ok('navigation returns to Explore', await pg.evaluate("location.hash") in ('#explore', ''))
    lab = await pg.evaluate("[...document.querySelectorAll('.mk.cur')].map(e=>e.getAttribute('aria-label').split(':')[0])")
    ok('current station labels use short names (no "0.2 mi W of")', lab and all(',' not in x for x in lab), str(lab))
    # units in Settings
    await pg.evaluate("location.hash='settings'"); await pg.wait_for_timeout(400)
    # the measuring tool is gone, so the line under Distance names the one other thing the unit changes (owner, Dec 30)
    dl = await pg.evaluate("(()=>{const r=[...document.querySelectorAll('.units .urow')].find(e=>e.querySelector('strong').textContent==='Distance');return r.querySelector('.sub').textContent})()")
    ok('Settings: the line under Distance says "Also used for visibility."', dl == 'Also used for visibility.' and 'measurement' not in await pg.inner_text('.units'), dl)
    await pg.click('[data-unit=wind][data-v=mph]'); await pg.click('[data-unit=dist][data-v=km]'); await pg.wait_for_timeout(300)
    await pg.evaluate("location.hash='explore'"); await pg.wait_for_timeout(600)
    wvm = (await pg.text_content('#readings [data-go=wind] .v')).strip()
    ok('Settings: wind can switch to mph', ' mph' in wvm and 'kt' not in wvm, wvm)
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(900)
    # the Nearby list no longer carries a distance (owner, Dec 29), so the unit is read where a distance still shows: the station lines
    near = await pg.evaluate("[...document.querySelectorAll('#exp .srcacc li')].map(e=>e.textContent).filter(t=>/station:/.test(t)).join(' | ')")
    ok('Settings: distances switch to kilometers', ' km' in near and ' mi ' not in near, near[:200])
    vk = await pg.evaluate("(()=>{const e=[...document.querySelectorAll('#exp .lb')].find(e=>e.textContent.trim()==='Visibility');return e?e.parentElement.textContent:''})()")
    ok('Settings: visibility follows the Distance unit', bool(re.search(r'Visibility\s*[\d.]+\+? km', vk)), vk)
    await pg.evaluate("localStorage.removeItem('mwt14-u-wind');localStorage.removeItem('mwt14-u-dist')")
    await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(600)
    # date picker opens with focus on the selected day
    await pg.click('#t-date'); await pg.wait_for_timeout(300)
    ok('date picker focuses the selected day, not the close button', await pg.evaluate("document.activeElement.getAttribute('aria-pressed')") == 'true')
    ok('dark default: no page errors', not errs); await b.close()


async def review_checks(p):
    b, ctx, pg, errs = await open_page(p, 360, 780, 1)
    pg.set_default_timeout(5000)
    await pg.evaluate("window.__mwt.set({sheet:'expanded',day:1})")
    await pg.wait_for_timeout(1200)
    names = json.load(open('src/data/displayNames.json'))
    places = json.load(open('src/data/places.json'))
    for width in [360, 393, 430]:
        await pg.set_viewport_size({'width': width, 'height': 800})
        await pg.wait_for_timeout(300)
        clipped = await pg.evaluate("""names => {
          const h = document.querySelector('.exp-head h1'), title = h.textContent;
          const clipped = names.filter(n => { h.textContent = n; return h.scrollWidth > h.clientWidth + 1 || h.scrollHeight > h.clientHeight + 1; });
          h.textContent = title;
          return clipped;
        }""", [names.get(x['id'], x['name']) for x in places])
        ok(f'{width} all location titles fit', not clipped, clipped)
    for sel in ['[data-info=tidal]', '[data-info=weather]', '[data-info=swell]', '#m-info']:
        await pg.click(sel)
        ok(sel + ' accessible heading', await pg.locator('#dlg').evaluate("d=>!!d.querySelector('#'+d.getAttribute('aria-labelledby'))?.innerText"))
        await pg.keyboard.press('Escape')
    for value, label in [('null', 'loading'), ('false', 'could not be loaded'), ('[]', 'Notices nearby: 0')]:
        await pg.evaluate("window.__mwt.set({alerts:" + value + ",near:{app:{list:" + value + ",at:Date.now(),tried:Date.now(),missed:false}},cg:{items:[],checked:Date.now(),bySource:[1,1],missing:false}})")
        await pg.wait_for_timeout(300)
        actual = await pg.get_attribute('#m-notices', 'aria-label')
        ok('Marine ' + label, label in actual, actual)
    await pg.evaluate("""()=>{for(const w of Object.values(window.__mwt.S.wx)){
        w.g.qpf=new Map([...w.g.temp.keys()].map(t=>[t,[9,17].includes(new Date(t).getHours())?0.1:0]));
        w.g.pop=new Map([...w.g.temp.keys()].map(t=>[t,[9,17].includes(new Date(t).getHours())?80:0]));
    }window.__mwt.set({atmoTab:'rain'})}""")
    await pg.wait_for_timeout(600)
    rain = ' '.join((await pg.inner_text('#g-weather')).split())
    ok('Rain summary: chance and amount in the header, no start or end times (decision, Dec 27 and 28)', 'chance of precipitation' in rain and 'About 0.2 inches possible' in rain and 'around' not in rain, rain[-160:])
    calls = []
    async def alerts(route):
        calls.append(route.request.url)
        await route.fulfill(json={"features":[]}, headers={"Access-Control-Allow-Origin":"*"})
    await pg.route('**/alerts/active**', alerts)
    # another place is picked the way the first screen picks one: the card has no "Set as launch" (owner, Dec 29)
    await pg.evaluate("(id)=>window.__mwt.pick(id)", await pg.locator('#exp [data-place]').first.get_attribute('data-place'))
    await pg.wait_for_timeout(750)
    ref = await pg.evaluate('window.__mwt.S.ref')
    point = f"{ref['lat']:.4f},{ref['lon']:.4f}"
    zones = await pg.evaluate("(() => { const r = window.__mwt.S.ref; return window.__mwt.placeZones ? window.__mwt.placeZones(r.id) : []; })()")
    ok('New launch requests matching alerts', bool(calls) and any(point in c for c in calls), calls)
    ok('New launch also requests its shore and marine zone alerts', all(any(f'zone={z}' in c for c in calls) for z in zones) and len(zones) >= 1, [calls, zones])
    await pg.evaluate("window.__mwt.set({focus:{kind:'water',id:'away',name:'Test inlet',lat:40.51,lon:-74.2},cst:[],tst:[]})")
    await pg.wait_for_timeout(500)
    ok('Current unavailable', 'No nearby current station' in await pg.inner_text('#p-current'))
    ok('Tide unavailable', 'No local tide prediction available' in await pg.inner_text('#p-tide'))
    # The Marine notices view names the water in view, the one its list and the count are about (owner, Dec 29); the bell names the launch
    await pg.evaluate("document.getElementById('m-notices').click()"); await pg.wait_for_timeout(400)
    ok('Inspected water keeps notice coverage explicit', 'NWS marine alerts for the water at Test inlet' in await pg.inner_text('#screen') or 'NWS marine alerts for water within 5 miles of Test inlet' in await pg.inner_text('#screen'), (await pg.inner_text('#screen'))[:200])
    sheet = await pg.evaluate('window.__mwt.S.sheet')
    await pg.evaluate("document.getElementById('n-back')?.click()"); await pg.wait_for_timeout(300)
    ok('Explore on Marine notices returns to the sheet as it was left', await pg.evaluate("location.hash === '#explore' && document.getElementById('screen').hidden") and await pg.evaluate('window.__mwt.S.sheet') == sheet, sheet)
    await pg.click('#m-notices')
    await pg.wait_for_timeout(500)
    ok('Notification destination names the same water', 'Test inlet' in await pg.inner_text('#screen'))
    await pg.evaluate("location.hash='notifications'"); await pg.wait_for_timeout(400)
    ok('The bell still names the launch', f"NWS alerts for {ref['name']} and the harbor" in await pg.inner_text('#screen'), ref['name'])
    ok('No browser errors', not errs, errs)
    await b.close()

async def weather_refresh_checks(p):
    b, ctx, pg, errs = await open_page(p, 402, 874, 1)
    await pg.evaluate("window.__mwt.set({sheet:'expanded', atmoTab:'weather'})")
    await pg.wait_for_timeout(600)
    for width in [360, 393, 402, 430]:
        await pg.set_viewport_size({'width':width, 'height':874})
        for mode in ['list', 'charts']:
            await pg.evaluate("m=>window.__mwt.set({weatherView:m,tideView:m})", mode)
            await pg.wait_for_timeout(250)
            offsets = await pg.evaluate("""()=>['tidal','weather'].map(k=>{
                const s = document.querySelector('#g-'+k+' .ghead > .seg');
                return s.parentElement.getBoundingClientRect().right-s.getBoundingClientRect().right;
            })""")
            ok(f'{width}px {mode} both switches aligned right', all(abs(v)<1 for v in offsets), offsets)
    requests = []
    async def updated(route):
        requests.append(route.request.url)
        grid = F.grid(40, 27, marine=False)
        for v in grid['properties']['temperature']['values']:
            v['value'] = 0
        await route.fulfill(json=grid, headers={'Access-Control-Allow-Origin':'*'})
    await pg.route(re.compile(r'/gridpoints/OKX/\d+,\d+$'), updated)
    await pg.evaluate("""()=>{
        const now = Date.now;
        Date.now = ()=>now()+31*60000;
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    await pg.wait_for_timeout(1900)
    temp = await pg.inner_text('#g-weather .wxhead .kv', timeout=4000)
    ok('Stale weather reloaded without changing place or day', bool(requests) and '32°' in temp.replace('\n', ''), [requests,temp])
    ok('No errors during weather refresh', not errs, errs)
    await b.close()


async def refresh_state_checks(p):
    """Review, Dec 20: loading, unavailable and none stay distinct, and a refresh keeps what is shown."""
    b, ctx, pg, errs = await open_page(p, 402, 874, 1)
    await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(800)
    # 1. A refresh keeps the alert count; a failed refresh keeps the list
    gate = {'mode': None}
    async def alerts(route):
        if gate['mode'] == 'slow': await asyncio.sleep(2.5)
        if gate['mode'] == 'fail': return await route.abort()
        await route.fallback()
    await pg.route('**/alerts/active**', alerts)
    before = await pg.inner_text('#m-notices strong')
    gate['mode'] = 'slow'; await pg.evaluate("window.__mwt.refresh()"); await pg.wait_for_timeout(400)
    ok('Refresh keeps the alert count while new alerts load', await pg.inner_text('#m-notices strong') == before, before)
    await pg.wait_for_timeout(2600)
    gate['mode'] = 'fail'; await pg.evaluate("window.__mwt.refresh()"); await pg.wait_for_timeout(800)
    ok('A failed alert refresh keeps the last list', await pg.inner_text('#m-notices strong') == before, before)
    gate['mode'] = None
    # 2. Swell and the harbor forecast are fetched again once older than 30 minutes
    seen = []
    pg.on('request', lambda r: seen.append(r.url))
    await pg.evaluate("""()=>{const now=Date.now; Date.now=()=>now()+31*60000; window.__mwt.refresh();}""")
    await pg.wait_for_timeout(2500)
    ok('Refresh fetches the wave model again', any('marine-api.open-meteo.com' in u for u in seen), len(seen))
    ok('Refresh fetches the NWS harbor forecast again', any('/zones/forecast/' in u for u in seen), len(seen))
    ok('Refresh asks nothing for the harbor entrance, which no section shows a forecast for', not any('40.3690,-73.7030' in u for u in seen), len(seen))
    await b.close()
    # 3. Far-off dates: Loading while NOAA answers, the chart after, "NOAA ... unavailable" if it fails
    for card, cls, word in [('current', '#p-current', 'current'), ('tide', '#p-tide', 'tide')]:
        b, ctx, pg, errs = await open_page(p, 402, 874, 1)
        st = {'mode': 'slow'}
        async def far(route):
            u = route.request.url
            if ('currents_predictions' in u and 'range=72' in u) or ('product=predictions' in u and 'begin_date' in u):
                if st['mode'] == 'fail': return await route.abort()
                await asyncio.sleep(3)
            await route.fallback()
        await pg.route('**/api.tidesandcurrents.noaa.gov/**', far)
        await pg.evaluate("window.__mwt.set({sheet:'expanded', day:40})"); await pg.wait_for_timeout(700)
        ok(f'Far date {card}: Loading while NOAA answers, not "No predictions"', f'Loading NOAA {word} predictions' in await pg.inner_text(cls), (await pg.inner_text(cls))[:80])
        await pg.wait_for_timeout(9000)
        ok(f'Far date {card}: the chart once NOAA answers', await pg.evaluate(f"!!document.querySelector('{cls} svg')"), (await pg.inner_text(cls))[:80])
        st['mode'] = 'fail'; await pg.evaluate("window.__mwt.set({day:60})"); await pg.wait_for_timeout(10500)
        ok(f'Far date {card}: a failed load says NOAA is unavailable', f'NOAA {word}s unavailable' in await pg.inner_text(cls) and 'No ' + word not in await pg.inner_text(cls), (await pg.inner_text(cls))[:80])
        ok(f'Far date {card}: no page errors', not errs, errs)
        await b.close()


async def later_dates(p):
    """Every date in the row, and one from the calendar, shows the same station arrows as today, with that date's values.
    Until Dec 27 a station loaded for one date was never asked for another, so later dates lost nearly all their arrows."""
    b, ctx, pg, errs = await open_page(p, 393, 852, 1); ev = pg.evaluate
    ARROWS = "()=>[...document.querySelectorAll('.mk.cur:not(.model)')].map(e=>{const a=e.querySelector('.arw');return {say:e.getAttribute('aria-label'),shape:a.dataset.shape,dir:Math.round(+a.dataset.dir)}})"
    slow = {'on': False}
    async def noaa(route):
        if slow['on'] and 'interval=6' in route.request.url: await asyncio.sleep(2)
        await route.fallback()
    await pg.route('**/api.tidesandcurrents.noaa.gov/**', noaa)
    async def tap(day):
        await ev("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(600)
        await pg.locator(f'[data-day="{day}"]').first.click(); await ev("window.__mwt.set({sheet:'map'})")
    async def right(day, tag):  # at noon and in the last hour: every station has its arrow, and the main ones NOAA's own speed and direction
        for name, h in (('noon', 12), ('11:30 PM', 23.5)):
            t = await ev("([d,h])=>{const M=window.__mwt,t=M.dayStart(d)+h*36e5;if(t<Date.now())return 0;M.set({day:d,t,exact:false});return t}", [day, h])
            if not t: continue
            await pg.wait_for_timeout(500)
            try: await pg.wait_for_function("document.querySelectorAll('.mk.cur:not(.model)').length>=window.__mwt.S.cst.length", timeout=15000)  # a busy test machine draws late; never is a fault
            except Exception: pass
            a = await ev(ARROWS); n = await ev('window.__mwt.S.cst.length'); when = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc)
            ok(f'{tag}, {name}: an arrow at every station', len(a) == n == 9, (len(a), n))
            for sid, sname, off in (('NYH1920', 'Brooklyn Bridge', 0), ('NYH1927', 'The Battery', 25)):
                me = next((x for x in a if x['say'].startswith(sname)), None); v = F.cur_v(sid, when)
                good = bool(me) and (abs(v) < 0.4 and me['shape'] == 'bar' or f'{abs(v):.1f} knots' in me['say'] or f'{abs(v) + 0.04:.1f} knots' in me['say'] or f'{abs(v) - 0.04:.1f} knots' in me['say'])
                ok(f'{tag}, {name}: {sname} has that date\'s own speed and direction', good and (me['shape'] == 'bar' or me['dir'] == (40 if v > 0 else 220) + off), (round(v, 2), me))
    # a place first seen on a later date, then the others
    await ev("window.__mwt.set({sheet:'map'})"); slow['on'] = True; await tap(3); await pg.wait_for_timeout(500)
    early = await ev(ARROWS); ok('Later date, still loading: no estimate stands in for a main station', not any('estimated' in x['say'] and re.match('Brooklyn|The Battery', x['say']) for x in early), early)
    await ev("window.__mwt.getMap().jumpTo({center:[-74.005,40.703],zoom:11})"); await pg.wait_for_timeout(6500); slow['on'] = False
    await right(3, 'Date row, day 4')
    for d, nm in ((0, 'back on today'), (1, 'day 2'), (2, 'day 3'), (4, 'day 5')):
        await tap(d); await pg.wait_for_timeout(2500); await right(d, f'Date row, {nm}')
    await ev("window.__mwt.set({day:40,t:null,exact:false})"); await pg.wait_for_timeout(3000); await right(40, 'Calendar, 40 days ahead')
    ok('Later dates: no page errors', not errs, errs); await b.close()


async def past_midnight(p):
    """A page left open past midnight, or past the time picked: the date on screen, the readings and the arrows stay about the same date (owner,
    Dec 28). Until then the date button moved on a day over the picked day's readings. Only the page's clock moves; the data is the fixtures'."""
    b, ctx, pg, errs = await open_page(p, 393, 852, 2); ev = pg.evaluate
    await ev("(()=>{const real=Date.now.bind(Date);let off=0;Date.now=()=>real()+off;window.__to=(t)=>{off+=t-Date.now()}})()")
    LOOK = "()=>({date:document.querySelector('#t-date span').textContent,time:document.querySelector('#t-label').textContent,tiles:[...document.querySelectorAll('#readings .reading')].map(e=>e.innerText.replace(/\\s+/g,' ').trim()),arrows:[...document.querySelectorAll('.mk.cur:not(.model)')].map(e=>e.getAttribute('aria-label')).sort(),day:window.__mwt.S.day,now:document.querySelector('#t-now').getAttribute('aria-pressed')})"
    back = "document.dispatchEvent(new Event('visibilitychange'))"
    # a time later today, then the clock passes it
    await ev("window.__mwt.set({day:0,t:Math.ceil(Date.now()/9e5)*9e5+18e5,exact:false})"); await pg.wait_for_timeout(500); a = await ev(LOOK); ok('a time ahead is picked', a['now'] == 'false', a)
    await ev("window.__to(window.__mwt.S.t+16*6e4)"); await ev(back); await pg.wait_for_timeout(600); a = await ev(LOOK)
    ok('16 minutes after the picked time: the app is back on Now, not on a time that is over', a['now'] == 'true' and await ev("window.__mwt.S.t") is None, a)
    # two dates ahead at 2:45 PM, over midnight, with the app left open: nothing is touched
    await ev("window.__mwt.set({day:2,t:window.__mwt.dayStart(2)+14.75*36e5,exact:false})"); await pg.wait_for_timeout(3500); a = await ev(LOOK)
    await ev("window.__to(window.__mwt.dayStart(1)+5000)"); await pg.wait_for_timeout(33000); c = await ev(LOOK)
    ok('past midnight: the same date, time, readings and arrows', all(a[k] == c[k] for k in ('date', 'time', 'tiles', 'arrows')) and a['arrows'] and (a['day'], c['day']) == (2, 1), (a, c))
    # the full sheet, over the next midnight
    await ev("window.__mwt.set({sheet:'expanded',day:3,t:null,exact:false})"); await pg.wait_for_timeout(2500)
    ROW = "()=>({on:document.querySelector('.days [aria-pressed=true]').getAttribute('aria-label'),head:document.querySelector('.datectx strong').textContent,today:document.querySelector('.days [data-day=\"0\"]').innerText.replace(/\\s+/g,' ')})"
    a = await ev(ROW); await ev("window.__to(window.__mwt.dayStart(1)+5000)"); await ev(back); await pg.wait_for_timeout(1500); c = await ev(ROW)
    ok('full sheet past midnight: the same date is marked in the row and named above the cards, and Today is the new date', a['on'] == c['on'] == a['head'] == c['head'] and a['today'] != c['today'], (a, c))
    # the full sheet on Now, over midnight: today is the new date, with its own events
    await ev("window.__mwt.set({day:0,t:null,exact:false})"); await pg.wait_for_timeout(1500); a = await ev(ROW); await ev("window.__to(window.__mwt.dayStart(1)+5000)"); await ev(back); await pg.wait_for_timeout(2500); c = await ev(ROW)
    ok('full sheet on Now past midnight: Today is the new date, and its tide chart is there', c['on'] == 'Today' and a['today'] != c['today'] and await ev("!!document.querySelector('#p-tide .ch svg')"), (a, c))
    # the calendar left open over midnight
    await ev("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(700); await pg.click('#t-date'); await pg.wait_for_timeout(300)
    if not await pg.locator('#dlg [data-d="2"]').count(): await pg.click('#dlg .mnext'); await pg.wait_for_timeout(200)
    want = await pg.get_attribute('#dlg [data-d="2"]', 'aria-label')
    await ev("window.__to(window.__mwt.dayStart(1)+5000)"); await ev(back); await pg.wait_for_timeout(600); await pg.click('#dlg [data-d="2"]'); await pg.wait_for_timeout(600); c = await ev(LOOK)
    num = re.search(r'(\d+)(?:,|$)', want).group(1); ok('the calendar left open over midnight: the date tapped is the date shown', re.search(r' (\d+)', c['date']).group(1) == num and c['day'] == 1, (want, c))
    ok('Past midnight: no page errors', not errs, errs); await b.close()


async def notices_by_water(p):
    """The Marine Activity count and its list follow the water in view, the bell the place picked (owner, Dec 29). The alerts are like those of
    that day: a Small Craft Advisory on the ocean side (ANZ355), none in New York Harbor (ANZ338)."""
    ends = F.iso(F.H0 + dt.timedelta(hours=30)); one = lambda i, ev, codes: {'properties': {'id': i, 'event': ev, 'headline': ev, 'description': '* WHAT...Northwest winds 15 to 25 kt with gusts up to 30 kt and seas 6 to 11 feet.', 'severity': 'Minor', 'senderName': 'NWS Upton NY', 'ends': ends, 'geocode': {'UGC': codes}}}
    sea = one('sea', 'Small Craft Advisory', ['ANZ350', 'ANZ353', 'ANZ355']); net = {'alerts': [sea], 'down': False}; H = {'Access-Control-Allow-Origin': '*'}
    async def alerts(route):
        if net['down']: return await route.abort()
        z = re.search(r'zone=([^&]+)', route.request.url); z = set(z[1].replace('%2C', ',').split(',')) if z else {'ANZ338'}
        await route.fulfill(json={'features': [a for a in net['alerts'] if z & set(a['properties']['geocode']['UGC'])]}, headers=H)
    async def zone(route):  # the NWS marine zone at a point: ocean, harbor, the Sound off New Haven or none
        lat, lon = map(float, re.search(r'point=([-\d.]+)(?:,|%2C)([-\d.]+)', route.request.url).groups()); i = 'ANZ355' if lat < 40.6 and lon > -74 else 'ANZ338' if lat < 40.8 else 'ANZ331' if lat < 41.4 and lon > -73 else None
        await route.fulfill(json={'features': [{'properties': {'id': i, 'name': i}}] if i else []}, headers=H)
    b = await p.chromium.launch(args=['--no-sandbox'])
    async def start(place):
        ctx = await b.new_context(viewport={'width': 393, 'height': 852}, has_touch=True, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await F.install(pg, 'up', place=place); await pg.route('**/alerts/active**', alerts); await pg.route(re.compile(r'/zones\?type=coastal'), zone); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(3500)
        await pg.evaluate("window.__mwt.set({cg:{items:[],checked:Date.now(),bySource:[1,1],missing:false},sheet:'expanded'})"); await known(pg); return ctx, pg, errs
    async def known(pg):  # the count has its answer
        await pg.wait_for_timeout(600); await pg.wait_for_function("(()=>{const e=document.querySelector('#m-notices strong');return !!e&&e.textContent!=='…'})()", timeout=15000)
    count = lambda pg: pg.inner_text('#m-notices strong')
    async def see(pg, i): await pg.evaluate("(i)=>window.__mwt.openPlace(i)", i); await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(400); await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await known(pg)
    async def page(pg):  # the list the count opens
        await pg.evaluate("document.getElementById('m-notices').click()"); await pg.wait_for_timeout(500)
        o = await pg.evaluate("(()=>{const s=document.getElementById('screen');return {n:s.querySelectorAll('article.notice:not([data-cg])').length,t:s.innerText}})()"); await pg.evaluate("document.getElementById('n-back').click()"); await pg.wait_for_timeout(500); return o
    async def belled(pg):
        o = await pg.evaluate("document.querySelector('#c-bell').getAttribute('aria-label')"); await pg.evaluate("location.hash='notifications'"); await pg.wait_for_timeout(500)
        t = await pg.inner_text('#screen'); await pg.evaluate("document.getElementById('n-back').click()"); await pg.wait_for_timeout(500); return o, t

    # nothing picked: the app is at the Brooklyn Bridge
    ctx, pg, errs = await start(False)
    n, o = await count(pg), await page(pg); ok('Brooklyn Bridge: the ocean advisory is not counted, and its list says there are none within 5 miles', n == '0' and o['n'] == 0 and 'No active marine alerts' in o['t'] and 'within 5 miles of Brooklyn Bridge' in o['t'], (n, o))
    l, t = await belled(pg); ok('and the bell still counts and lists it, for all New York City waters', l == 'Notifications, 1 active' and 'Small Craft Advisory' in t and 'NWS alerts for all New York City waters' in t, (l, t[:200]))
    await see(pg, 'dyckman-street-beach'); o = await page(pg)
    ok('Dyckman Street: no marine zone for its water, so the list names the nearest ones', await count(pg) == '0' and 'NWS has no marine zone for the water at Dyckman Street beach. These are for the nearest ones, New York Harbor and western Long Island Sound.' in o['t'], (await count(pg), o['t'][:260]))
    ok('water in view, nothing picked: no page errors', not errs, errs); await ctx.close()

    # outside the harbor: near wherever it is; at a distance not known; and water the notices are not about (tests/notices_outside_test.mjs has the rest)
    ctx, pg, errs = await start(False)
    async def water(name, lat, lon):
        await pg.evaluate("""([n,lat,lon])=>{const o={kind:'aid',src:'US Coast Guard',issued:new Date(Date.now()-864e5).toISOString(),starts:null,ends:null,retires:null,sureTime:true,type:'Aid to navigation',sum:'Reported off station.',text:[]};
          window.__mwt.set({cg:{checked:Date.now(),bySource:[1,1],missing:false,items:[{...o,id:'bnm:1',title:'West Haven Channel Buoy 7 off station',pts:[[41.281,-72.925]],sure:true},{...o,id:'bnm:2',title:'Hudson River Lighted Buoy 158 off station',pts:null,outside:true,side:'hudson',from:41.64,sure:true}]},
            focus:{kind:'water',id:'w'+lat,name:n,sub:'',lat,lon},sheet:'expanded'})}""", [name, lat, lon])
        await known(pg); n = await count(pg); return n, (await page(pg))['t'].split('Coast Guard notices', 1)[1]
    n, t = await water('New Haven Harbor', 41.27, -72.92); ok('New Haven Harbor: the notice there is counted and listed as nearby', n == '1' and 'West Haven Channel Buoy 7' in t.split('Rest of the region')[0] and 'No active Coast Guard' not in t, (n, t[:300]))
    n, t = await water('Hudson River', 41.92, -73.96); ok('the Hudson at Kingston: a dash, and the notice is shown with its distance not known', n == '—' and "We can't tell which notices are within 5 miles of here." in t and 'Hudson River · distance not known' in t and 'Lighted Buoy 158' in t.split('Rest of the region')[0] and 'No active Coast Guard' not in t, (n, t[:300]))
    await pg.evaluate("location.hash='notifications-marine'"); await pg.wait_for_timeout(500); await pg.screenshot(path='tests/out/t_notices_outside.png'); await pg.evaluate("document.getElementById('n-back').click()"); await pg.wait_for_timeout(400)
    n, t = await water('Barnegat Bay', 40.04, -74.06); ok('Barnegat Bay: a dash, and the page says the app has no notices for it', n == '—' and 'Not available for Barnegat Bay' in t and 'Coast Guard notices online' in t and 'No active Coast Guard' not in t, (n, t[:300]))
    ok('outside the harbor: no page errors', not errs, errs); await ctx.close()

    # Pier 4 Beach picked, Riis Landing in view
    ctx, pg, errs = await start(True)
    ok('Pier 4 Beach picked: none there', await count(pg) == '0', await count(pg)); bell0 = await belled(pg)
    await see(pg, 'riis-landing-beach'); n, o = await count(pg), await page(pg)
    ok('Riis Landing in view: the ocean advisory is counted, and it is in the list the count opens', n == '1' and o['n'] == 1 and 'Small Craft Advisory' in o['t'] and 'No active marine alerts' not in o['t'], (n, o)); await pg.screenshot(path='tests/out/t_notices_water.png')
    ok('and the bell is unchanged: Pier 4 Beach and the harbor, none active', await belled(pg) == bell0 and bell0[0] == 'Notifications' and 'NWS alerts for Pier 4 Beach and the harbor' in bell0[1] and 'Small Craft' not in bell0[1], bell0)
    net['alerts'] = [one('h', 'Gale Warning', ['ANZ338'])]; await pg.evaluate('window.__mwt.refresh()'); await pg.wait_for_timeout(1500)
    a = await pg.evaluate("document.querySelector('#c-bell').getAttribute('aria-label')"); ok('a harbor warning: counted by the bell', a == 'Notifications, 1 active', a)
    net['alerts'] = [sea]

    # a check that fails is a dash, never a number, and never "none"
    net['down'] = True; await pg.evaluate("(()=>{const M=window.__mwt;M.S.near={};M.set({})})()"); await pg.wait_for_timeout(7500)  # NWS is asked three times, 1.5 and 4 seconds apart
    n, a, o = await count(pg), await pg.get_attribute('#m-notices', 'aria-label'), await page(pg)
    ok('the check fails: a dash, and the list says it could not be loaded', n == '—' and 'some could not be loaded' in a and 'NWS alerts could not be loaded' in o['t'] and 'No active marine alerts' not in o['t'] and 'Not loaded' in o['t'], (n, a, o))
    net['down'] = False; await pg.evaluate("document.getElementById('m-notices').click()"); await pg.wait_for_timeout(400); await pg.click('#screen [data-retry=nws]'); await pg.wait_for_timeout(1500)
    t = await pg.inner_text('#screen'); ok('Try again brings the list back', 'Small Craft Advisory' in t and 'could not be loaded' not in t, t[:200])
    ok('water in view: no page errors', not errs, errs); await b.close()


async def closed_cards(p):
    """Coast Guard cards are closed until tapped (owner, Dec 30: "It may be a challenge to scan all notifications"): how serious, what, when and where;
    one tap anywhere on the card opens the rest in it, by touch, keyboard or screen reader, and Close goes back to its own row."""
    b = await p.chromium.launch(args=['--no-sandbox']); errs = []
    for w in (393, 320):
        ctx = await b.new_context(viewport={'width': w, 'height': 852}, has_touch=True, timezone_id='America/New_York'); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await F.install(pg, 'up'); await pg.goto(F.BASE + '#notifications-marine'); await pg.wait_for_function("!!document.querySelector('#screen [data-cg]')", timeout=15000)
        see = lambda: pg.evaluate("[...document.querySelectorAll('#screen [data-cg]')].map(c=>{const q=(s)=>c.querySelector(s);return {t:q('h3 button').textContent,seen:c.innerText.replace(/\\s+/g,' '),open:!q('.cgbody').hidden,x:q('h3 button').getAttribute('aria-expanded'),h:Math.round(q('.cghead').getBoundingClientRect().height),over:q('.cghead').scrollWidth>c.clientWidth+1,rest:!!c.closest('.region')}})")
        c = [x for x in await see() if not x['rest']]; p66 = next(x for x in c if 'Pier 66' in x['t'])
        ok(f'{w} px: every card starts closed, at least 44 px high, and fits', len(c) > 2 and all(not x['open'] and x['x'] == 'false' and x['h'] >= 44 and not x['over'] for x in c), c)
        ok(f'{w} px: closed, Pier 66 says when and "Exception for paddlers", and keeps the rule for later', 'In effect now' in p66['seen'] and 'Exception for paddlers' in p66['seen'] and 'human-powered' not in p66['seen'], p66)
    ok('a fireworks card says what, where and when, closed', any(re.fullmatch(r'Fireworks near .+', x['t']) and re.search(r'No entry \w{3}, \w{3} \d+, ', x['seen']) for x in c), [x['t'] for x in c])
    box = await pg.evaluate("(()=>{const h=document.querySelector('#screen [data-cg] .cghead');h.scrollIntoView({block:'center'});const r=h.getBoundingClientRect();return [r.right-8,r.bottom-5]})()"); await pg.mouse.click(*box); await pg.wait_for_timeout(200)
    a = (await see())[0]; ok('a tap on the corner of a card opens it: the rule, the words and Close', a['open'] and a['x'] == 'true' and 'Close' in a['seen'] and 'Exception: human-powered vessels' in a['seen'], a)
    await pg.evaluate("window.__mwt.S.cg={...window.__mwt.S.cg,checked:window.__mwt.S.cg.checked-6e4};window.__mwt.set({})"); await pg.wait_for_timeout(300); ok('a new check of the list keeps it open', (await see())[0]['open'])
    await pg.click('#screen .cg.open [data-close]'); await pg.wait_for_timeout(200); f = await pg.evaluate("(()=>{const e=document.activeElement,r=e.closest('.cg').getBoundingClientRect(),s=document.getElementById('screen').getBoundingClientRect();return [e.matches('.cg h3 button'),r.top>=s.top-1&&r.top<s.bottom]})()")
    ok('Close closes it, with focus on its own row, in view', not (await see())[0]['open'] and f == [True, True], f)
    await pg.keyboard.press('Enter'); one = (await see())[0]['open']; await pg.keyboard.press('Space'); ok('Enter and Space open and close it', one and not (await see())[0]['open'])
    # the weather cards on the same screen open the same way (owner, Dec 30: "NWS and USCG cards have different rules for expanding?")
    wx = lambda: pg.evaluate("[...document.querySelectorAll('#screen .notice.cg:not([data-cg])')].map(c=>{const q=(s)=>c.querySelector(s),b=q('[data-open]');return {t:q('h3').textContent,lines:[...c.querySelectorAll('.cghead>p')].map(e=>e.textContent.replace(/^[!i]/,'')),x:b&&b.getAttribute('aria-expanded'),open:!!q('.cgbody')&&!q('.cgbody').hidden,seen:c.innerText,arrow:!!q('.cghead>.i')}})")
    v = await wx(); sca = next(x for x in v if x['t'] == 'Small Craft Advisory')
    ok('a weather card is closed too, and says how serious, what with its numbers, when and where', sca['x'] == 'false' and not sca['open'] and sca['arrow'] and sca['lines'][0] == 'Advisory · Weather' and 'Winds 20 to 25 kt' in sca['lines'][1] and sca['lines'][2].startswith('Until ') and sca['lines'][3] == 'New York Harbor' and 'IMPACTS' not in sca['seen'] and 'Full alert' not in sca['seen'], sca)
    ok('a weather alert with nothing more to read has no arrow and no button', all(x['arrow'] == (x['x'] is not None) for x in v) and any(not x['arrow'] for x in v), [(x['t'], x['arrow']) for x in v])
    box = await pg.evaluate("(()=>{const c=[...document.querySelectorAll('#screen .notice.cg:not([data-cg])')].find(x=>x.querySelector('h3').textContent==='Small Craft Advisory').querySelector('.cghead');c.scrollIntoView({block:'center'});const r=c.getBoundingClientRect();return [r.left+20,r.bottom-6]})()"); await pg.mouse.click(*box); await pg.wait_for_timeout(200)
    sca = next(x for x in await wx() if x['t'] == 'Small Craft Advisory'); ok("a tap low on it opens it in place: the National Weather Service's words, its office and Close", sca['open'] and sca['x'] == 'true' and all(x in sca['seen'] for x in ("The National Weather Service's words", '* WHAT...', '* WHERE...', 'NWS Upton NY', 'Close')), sca)
    await pg.click('#screen .cg.open:not([data-cg]) [data-close]'); await pg.wait_for_timeout(200); shut = next(x for x in await wx() if x['t'] == 'Small Craft Advisory'); at = await pg.evaluate("document.activeElement.textContent"); await pg.keyboard.press('Enter'); again = next(x for x in await wx() if x['t'] == 'Small Craft Advisory')
    ok('Close shuts it with focus on its title, and Enter opens it again', not shut['open'] and at == 'Small Craft Advisory' and again['open'], (shut['open'], at, again['open']))
    ok('closed cards: no page errors', not errs, errs[:3]); await b.close()


async def refresh_button(p):
    """Refresh on the notices screen (owner, Dec 29: "There is no user feedback that something has happened when I tapped the refresh"): a spinner in
    the button at once, then words for what it brought. How old the list is is said as a plain fact, and an old list never says "no new notices"."""
    f = F.coast_guard(); net = {'min': 200, 'down': False, 'drop': 1, 'nws': False}; H = {'Access-Control-Allow-Origin': '*'}
    async def notices(route):
        if net['down']: return await route.abort()
        gone = [n for n in f['notices'] if n['source'] != 'NWS'][:net['drop']]
        await route.fulfill(json={**f, 'generated': (F.NOW - dt.timedelta(minutes=net['min'])).strftime('%Y-%m-%dT%H:%M:%SZ'), 'notices': [n for n in f['notices'] if n not in gone]}, headers=H)
    async def alerts(route): await (route.abort() if net['nws'] else route.fulfill(json={'features': []}, headers=H))
    b = await p.chromium.launch(args=['--no-sandbox']); ctx = await b.new_context(viewport={'width': 393, 'height': 852}, has_touch=True, device_scale_factor=2, timezone_id='America/New_York'); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await F.install(pg, 'up'); await pg.route('**/notices-data/notices.json', notices); await pg.route('**/alerts/active**', alerts); await pg.goto(F.BASE + '#notifications-marine')
    await pg.wait_for_function("!!document.querySelector('.cgline')", timeout=15000)
    see = lambda: pg.evaluate("(()=>{const q=(s)=>document.querySelector('#screen '+s),b=q('#cg-retry'),t=(e)=>e?e.innerText.replace(/\\s+/g,' ').trim():'';return {line:t(q('.cgline')),res:t(q('.res.cg')),label:t(b),about:b.getAttribute('aria-label'),spin:!!b.querySelector('.spin'),busy:b.getAttribute('aria-busy'),focus:document.activeElement===b,w:Math.round(b.getBoundingClientRect().width),h:Math.round(b.getBoundingClientRect().height),n:document.querySelectorAll('#screen [data-cg]').length,said:document.getElementById('said').textContent,all:document.getElementById('screen').innerText}})()")
    async def tap(): await pg.click('#cg-retry'); await pg.wait_for_timeout(250); mid = await see(); await pg.wait_for_function("!document.querySelector('#cg-retry .spin')", timeout=30000); await pg.wait_for_timeout(200); return mid, await see()
    old = await see(); at = re.search(r'Notices as of (.+? [AP]M)', old['line'])
    ok('an old list: its time as a plain fact, then where to check', bool(at) and re.fullmatch(r'Notices as of .+? [AP]M\. Check USCG notices before you launch\.', old['line']) is not None and 'out of date' not in old['all'] and 'Try again' not in old['all'], old['line'])
    ok('the button says Refresh, and what it refreshes', old['label'] == 'Refresh' and old['about'] == 'Refresh Coast Guard notices' and old['h'] >= 44, old)
    mid, now = await tap()
    ok('a tap: a spinner in the button at once, the same width, with the notices still there', mid['spin'] and mid['busy'] == 'true' and mid['label'] == 'Refresh' and mid['w'] == old['w'] and mid['n'] == old['n'] > 0, mid)
    ok('nothing newer to load: it says so, and never "no new notices"', now['line'] == f'No update yet. {old["line"]}' and 'No new notices' not in now['all'] and now['said'] == now['line'], now)
    ok('the button is ready again and keeps focus', now['focus'] and now['busy'] is None, now)
    net['min'] = 30; mid, now = await tap()
    ok('checked again half an hour ago, same notices: no new notices, with that time', re.fullmatch(r'No new notices as of .+? [AP]M', now['line']) is not None and at[1] not in now['line'], now['line'])
    net.update(min=10, drop=0); mid, now = await tap()
    ok('a new notice: it loads, with the new time', re.fullmatch(r'✓ Notices as of .+? [AP]M', now['line']) is not None and now['said'].startswith('Notices as of'), now['line'])
    kept = now['line'].replace('✓ ', ''); n = now['n']; net['down'] = True; mid, now = await tap()
    ok('the refresh fails: it says so, and the notices and their time stay', now['res'] == "Couldn't refresh. Check your connection." and now['line'] == kept and now['n'] == n > old['n'] and now['res'] in now['said'], now)
    await pg.evaluate("location.hash='explore'"); await pg.wait_for_timeout(300); await pg.evaluate("location.hash='notifications-marine'"); await pg.wait_for_timeout(300); now = await see()
    ok('back on the screen later: the earlier tap is forgotten', now['line'] == kept and now['res'] == '', now['line'])
    net['nws'] = True; await pg.evaluate("(()=>{const M=window.__mwt;M.S.near={};M.S.alerts=false;M.set({})})()"); await pg.wait_for_function("!!document.querySelector('#screen [data-retry=nws]')", timeout=30000)
    await pg.click('#screen [data-retry=nws]'); await pg.wait_for_timeout(250); mid = await pg.evaluate("!!document.querySelector('#screen [data-retry=nws] .spin')"); await pg.wait_for_function("!document.querySelector('#screen [data-retry=nws] .spin')", timeout=40000)
    t = await pg.inner_text('#screen'); ok('weather alerts that still cannot be checked: the same spinner and words', mid and "Couldn't refresh. Check your connection." in t and 'could not be loaded' in t, (mid, t[:300]))
    net['nws'] = False; await pg.click('#screen [data-retry=nws]'); await pg.wait_for_timeout(1800); t = await pg.inner_text('#screen'); ok('and they load once NWS answers', 'could not be loaded' not in t and "Couldn't refresh" not in t and 'No active marine alerts' in t, t[:300])
    ok('Refresh: no page errors', not errs, errs); await b.close()


async def main():
    only = sys.argv[1:]
    async with async_playwright() as p:
        for w, h, d in WIDTHS:
            if not only or str(w) in only: await checks(p, w, h, d)
        if not only or '393' in only or 'dates' in only: await later_dates(p); await past_midnight(p)
        if not only or 'refresh' in only: await weather_refresh_checks(p); await refresh_state_checks(p)
        if not only or 'review' in only: await review_checks(p)
        if not only or 'review' in only or 'notices' in only: await notices_by_water(p); await closed_cards(p); await refresh_button(p)
        if not only or 'data' in only: await data_states(p)
    bad = [k for k, v in OUT.items() if not v]
    print(f'\n{len(OUT) - len(bad)}/{len(OUT)} passed (fixture data, not live NOAA/NWS)')
    for k in bad: print('  FAILED:', k)
    sys.exit(1 if bad else 0)

asyncio.run(main())
