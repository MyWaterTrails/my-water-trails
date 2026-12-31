"""The intro screen, the place search and the paddler's own location (owner, Dec 27 and 28). Fixture data only (see fixtures.py).
The most important check: the phone's exact position is in no request and in nothing the phone keeps.
Usage: python3 tests/intro_test.py"""
import asyncio, json, sys
sys.path.insert(0, 'tests')
import fixtures as F
from overlap import OVER
from playwright.async_api import async_playwright

bad = []
def ok(name, good, seen=''):
    print(('PASS ' if good else 'FAIL ') + name + (f'  [{seen}]' if seen != '' else ''), flush=True)
    if not good: bad.append(name)

NEAR = {'latitude': 40.76903, 'longitude': -73.99054, 'accuracy': 40}   # Midtown, 0.3 miles from Pier 96
BOSTON = {'latitude': 42.36, 'longitude': -71.06, 'accuracy': 40}
# a phone that answers as told: a list of ['ok', lat, lon, accuracy] or ['no', code], the last one again and again
PHONE = """(list)=>{let i=0;const next=()=>list[Math.min(i++,list.length-1)],say=(a,y,n)=>a[0]==='ok'?y({coords:{latitude:a[1],longitude:a[2],accuracy:a[3]},timestamp:Date.now()}):n({code:a[1],message:''});window.__asked=0;
  Object.defineProperty(navigator,'geolocation',{value:{watchPosition(y,n){window.__asked++;let k=0;const t=setInterval(()=>{if(k++>8)return clearInterval(t);say(next(),y,n)},300);return t},clearWatch(t){clearInterval(t)},getCurrentPosition(y,n){window.__asked++;setTimeout(()=>say(next(),y,n),100)}}})}"""
STATE = """()=>{const M=window.__mwt,S=M.S,t=(s)=>(document.querySelector(s)||{textContent:null}).textContent,m=M.getMap(),c=m.getCenter(),d=document.querySelector('#intro');
  return {open:d.open,step:d.dataset.step,title:t('#in-t'),note:t('#in-note b'),name:t('#loc-name'),sub:t('#loc-sub'),ret:document.querySelector('#c-ret').dataset.state,ref:[S.ref.id,S.ref.lat,S.ref.lon],you:S.you&&[S.you.lat,S.you.lon],dots:document.querySelectorAll('.mk.you').length,at:[c.lat,c.lng],zoom:m.getZoom(),saved:{...localStorage},focus:document.activeElement.id||document.activeElement.dataset.a||document.activeElement.className}}"""
KEPT = """async()=>{const out=[JSON.stringify({...localStorage}),JSON.stringify({...sessionStorage}),document.cookie,location.href];
  for(const d of await indexedDB.databases()){const db=await new Promise((r,x)=>{const q=indexedDB.open(d.name);q.onsuccess=()=>r(q.result);q.onerror=x});for(const s of db.objectStoreNames){const st=db.transaction(s).objectStore(s);for(const f of ['getAll','getAllKeys'])out.push(JSON.stringify(await new Promise((r)=>{const q=st[f]();q.onsuccess=()=>r(q.result)})))}}return out.join('\\n')}"""


async def visit(b, geo=None, w=393, h=852, phone=None, url='#explore', mode='up', seen=False, place=True):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 900, is_mobile=w < 900, device_scale_factor=2, timezone_id='America/New_York', **({'geolocation': geo, 'permissions': ['geolocation']} if geo else {}))
    pg = await ctx.new_page(); pg.sent = []; pg.on('pageerror', lambda e: ok(f'no page error: {e}', False))
    pg.on('request', lambda r: pg.sent.append(r.url + ' ' + (r.post_data or '')))
    if phone: await pg.add_init_script(f'({PHONE})({json.dumps(phone)})')
    await F.install(pg, mode, intro=not seen, place=place); await pg.goto(F.BASE + url); await pg.wait_for_timeout(2500); return ctx, pg

async def unanswered(b, **k):
    """Explore with the intro screen not answered: a first visit by a link to Settings, which it does not cover, then the Explore button."""
    ctx, pg = await visit(b, url='#settings', **k); await pg.evaluate("location.hash='#explore'"); await pg.wait_for_timeout(1500); return ctx, pg

# the place's name on the sheet is words only: nothing in it to tap or to reach with the keyboard, and no arrow (owner, Dec 28)
PLAIN = "(q)=>{const h=document.querySelector(q);return h.tagName==='H1'&&h.getClientRects().length>0&&!h.querySelector('button,a,svg,[role],[tabindex],[aria-haspopup]')&&!h.closest('button,a')}"
async def find(pg):
    """The search, from the intro screen's own button: with a place chosen there is no other way to it for now."""
    await pg.goto(F.BASE + '?intro#explore'); await pg.reload(); await pg.wait_for_timeout(1500); await pg.click('[data-a=enter]'); await pg.wait_for_timeout(300)

# launches and landings marked or named on the map as if they were picked (owner, Dec 28: "Do not mark a land based marker unless selected by the user")
MARKED = "[...document.querySelectorAll('.mk.place')].filter(e=>e.classList.contains('ref')||/reference/.test(e.getAttribute('aria-label'))||(!e.querySelector('.lbl').hidden&&window.__mwt.getMap().getZoom()<14.5)).map(e=>e.getAttribute('aria-label'))"

# the buttons on the open place card, and the words of setting a launch or measuring from one, which no card carries (owner, Dec 29)
ACTS = "[...document.querySelectorAll('#ov-place .acts button')].map(e=>e.innerText.trim())"
CARD_SETS = lambda t: any(w in t.lower() for w in ('set as launch', 'reference launch', 'straight line', 'distance from'))

RINGS = "document.querySelectorAll('.mk.sel,.mk.water').length"
NOTHING = lambda s: not {'mwt14-ref', 'mwt14-area'} & set(s['saved']) and 'pier-' not in json.dumps({k: v for k, v in s['saved'].items() if k not in ('mwt14-cg4',)}).lower()  # no place kept on the phone
# the station nearest the place on the sheet, and the one nearest to you; W is NOAA's weak and variable, listed without predictions
NEAREST = "(you)=>{const S=window.__mwt.S,p=you?S.you:S.focus||S.view||S.ref;return S.cst.filter(s=>s.type!=='W').map(s=>[Math.hypot(s.lat-p.lat,(s.lon-p.lon)*.758),s.id]).sort((a,b)=>a[0]-b[0])[0][1]}"

# the intro screen not answered: what the sheet and the buttons around it say (owner, Dec 28: "Give users the choice")
ASKS = """()=>{const M=window.__mwt,S=M.S,m=M.getMap(),q=(s)=>document.querySelector(s),on=(s)=>!!q(s)&&q(s).getClientRects().length>0,open=q('#intro').open;
  return {ok:!open&&S.ref.id==='harbor'&&!S.focus&&!S.view&&on('#loc-ask')&&!on('#loc-name')&&on('#ask-loc')&&on('#ask-enter')&&!on('#readings')&&on('#c-ret')&&q('#c-ret').dataset.job==='find'&&!on('#s-more')&&S.sheet==='partial',
    open,ref:S.ref.id,sheet:S.sheet,zoom:m.getZoom(),title:q('#loc-ask').textContent,sub:q('#loc-sub').textContent,buttons:[...document.querySelectorAll('#asks button')].map(e=>e.innerText.trim()),ret:on('#c-ret'),more:on('#s-more'),pier4:document.body.innerText.includes('Pier 4 Beach'),saved:localStorage.getItem('mwt14-ref'),pins:document.querySelectorAll('.mk.place').length,refs:document.querySelectorAll('.mk.place.ref').length,arrows:document.querySelectorAll('.mk.cur').length}}"""


# after Skip: NOAA's current station at Brooklyn Bridge, on the water (owner, Dec 28: "choose a station not a land based location as default")
SKIP = """()=>{const M=window.__mwt,S=M.S,m=M.getMap(),c=m.getCenter(),q=(s)=>document.querySelector(s),on=(s)=>!!q(s)&&q(s).getClientRects().length>0,r=[...document.querySelectorAll('.mk.cur.sel')];
  return {ok:!q('#intro').open&&S.ref.id==='NYH1920'&&!S.focus&&!S.view&&q('#loc-name').textContent==='Brooklyn Bridge'&&q('#loc-sub').textContent==='NOAA current station NYH1920'&&on('#loc-name')&&!on('#asks')&&!on('#loc-ask')&&on('#readings')&&on('#c-ret')&&q('#c-ret').dataset.state==='at'&&Math.abs(m.getZoom()-13.6)<.01&&Math.hypot(c.lat-40.706,c.lng+73.9977)<.02,
    name:q('#loc-name').textContent,sub:q('#loc-sub').textContent,sheet:S.sheet,zoom:m.getZoom(),values:[...document.querySelectorAll('#readings .v')].map(e=>e.textContent),ring:r.map(e=>e.getAttribute('aria-label')),saved:localStorage.getItem('mwt14-ref')||localStorage.getItem('mwt14-area'),you:S.you,dots:document.querySelectorAll('.mk.you').length}}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])

        # ---------- first visit, and only the first ----------
        ctx, pg = await visit(b, phone=[['no', 1]]); st = lambda: pg.evaluate(STATE); s = await st()
        ok('the first visit opens on the question', s['open'] and s['step'] == 'ask' and s['title'] == 'Where are you paddling?', s['title'])
        ok('the phone is not asked for a location until you tap', await pg.evaluate('window.__asked') == 0)
        words = await pg.evaluate("[...document.querySelectorAll('#intro .in-sub,#intro button,#intro .in-priv')].map(e=>e.innerText)")
        ok('the words are the approved ones', words == ['See the current, wind and tide there.', 'Use my location', 'Enter a launch or waterway', 'We don’t save or share your exact location.', 'Skip to the map'], words)
        ok('a screen reader hears every button by its words', all([await pg.locator('#intro').get_by_role('button', name=x, exact=True).count() == 1 for x in ('Use my location', 'Enter a launch or waterway', 'Skip to the map')]))
        ok('nothing behind it can be reached', await pg.evaluate("(()=>{const e=document.elementFromPoint(360,30);return !!e.closest('#intro')})()"))
        await pg.reload(); await pg.wait_for_timeout(2000); ok('left unanswered, it asks again next time', (await st())['open'])
        await pg.click('[data-a=skip]'); await pg.wait_for_timeout(1500); s = await st()
        await pg.wait_for_timeout(2000); a = await pg.evaluate(SKIP); ok('Skip opens at the Brooklyn Bridge current station, with its readings', a['ok'] and a['sheet'] == 'partial' and all(any(c.isdigit() for c in v) for v in a['values']), a)
        ok('nothing is selected: no ring, no launch marked, and nothing is kept', a['ring'] == [] and await pg.evaluate(MARKED) == [] and a['saved'] is None and a['dots'] == 0, [a['ring'], await pg.evaluate(MARKED), a['saved']])
        await pg.click('#c-bell'); await pg.wait_for_timeout(400); t = await pg.inner_text('#screen'); al = [u for u in pg.sent if '/alerts/active' in u]; ok('after Skip the bell still covers all New York City waters', 'NWS alerts for all New York City waters' in t and 'the launches and landings in New York City' in t and al and all('point=' not in u and 'ANZ338' in u for u in al), t[:200]); await pg.click('#n-back'); await pg.wait_for_timeout(300)
        await pg.evaluate("location.hash='#notifications-marine'"); await pg.wait_for_timeout(400); t = await pg.inner_text('#screen'); ok('and the marine notices are those near Brooklyn Bridge', 'miles of Brooklyn Bridge' in t, t[:300]); await pg.evaluate("location.hash='#explore'"); await pg.wait_for_timeout(300)
        await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1500); ok('More opens its detailed conditions', 'Tidal Conditions' in await pg.inner_text('#exp')); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(500)
        await pg.evaluate("window.__mwt.getMap().easeTo({center:[-73.955,40.72],zoom:13,duration:300},{originalEvent:{}})"); await pg.wait_for_timeout(1000); await pg.evaluate("window.__mwt.set({view:{kind:'view',id:'v',name:'East River',sub:'',lat:40.72,lon:-73.965}})"); await pg.wait_for_timeout(500); r = await pg.evaluate("document.querySelectorAll('.mk.cur.sel').length"); s = await st(); job = await pg.get_attribute('#c-ret', 'aria-label')
        ok('moved away: nothing gets a ring, and Brooklyn Bridge is nobody\'s pick, so the button offers your location, not a way back (owner, Dec 31)', s['name'] == 'East River' and s['ret'] == 'at' and job == 'Use my location' and r == 0, [s['name'], r, job])
        await pg.evaluate("document.querySelector('.mk.place[aria-label^=\"Pier 66\"]').click()"); await pg.wait_for_timeout(400); t = await pg.inner_text('#ov-place'); ok('a launch tapped after Skip offers its conditions and nothing else: no launch to set, no distance', await pg.evaluate(ACTS) == ['Show conditions'] and not CARD_SETS(t), t[:80]); await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(1500); s = await st(); ok('Show conditions shows that launch, and marks and keeps nothing', s['name'] == 'Pier 66 kayak dock' and s['ref'][0] == 'NYH1920' and NOTHING(s) and await pg.evaluate(MARKED) == [], [s['name'], s['ref'][0]]); await ctx.close()
        ctx, pg = await visit(b); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(2500); ok('Escape, or the phone\'s Back button, does what Skip does', (await pg.evaluate(SKIP))['ok'], await pg.evaluate(SKIP)); await pg.reload(); await pg.wait_for_timeout(2500); a = await pg.evaluate(SKIP); ok('the next visit opens there too, and still keeps nothing', a['ok'] and a['saved'] is None, a); await ctx.close()
        ctx, pg = await visit(b, w=1280, h=800); await pg.click('[data-a=skip]'); await pg.wait_for_timeout(2500); a = await pg.evaluate(SKIP); ok('on a wide screen Skip opens Brooklyn Bridge with its details', a['ok'] and a['sheet'] == 'expanded', a); await ctx.close()
        ctx, pg = await visit(b, mode='all-down'); await pg.click('[data-a=skip]'); await pg.wait_for_timeout(2500); a = await pg.evaluate(SKIP); ok('with every data source down Skip still opens there', a['ok'], a); await ctx.close()

        # ---------- a later visit with no place chosen: Brooklyn Bridge, as after Skip (owner, Dec 28) ----------
        ctx, pg = await visit(b, seen=True, place=False); st = lambda: pg.evaluate(STATE); a = await pg.evaluate(SKIP)
        ok('a later visit with no place chosen opens at Brooklyn Bridge, with its readings and no question', a['ok'] and a['sheet'] == 'partial' and all(any(c.isdigit() for c in v) for v in a['values']), a)
        ok('nothing is selected: no ring, no launch marked, and nothing is kept', a['ring'] == [] and await pg.evaluate(MARKED) == [] and a['saved'] is None and a['dots'] == 0, [a['ring'], await pg.evaluate(MARKED), a['saved']])
        al = [u for u in pg.sent if '/alerts/active' in u]; ok('its alerts are for all New York City waters', al and all('point=' not in u and 'ANZ338' in u for u in al), al[:1])
        await pg.click('#loc-name'); await pg.wait_for_timeout(300); ok('its name is plain words, and a tap on it does nothing', await pg.evaluate(PLAIN, '#loc-h') and not (await st())['open'] and (await pg.evaluate(SKIP))['ok'])
        # A slowed test browser now and then comes back from a reload with its whole storage empty, a marker the app never touches included. That says
        # nothing about the app, so the visit is done again; the marker still there and the intro screen back is a fault.
        for turn in range(6):
            if turn: await ctx.close(); ctx, pg = await visit(b, seen=True, place=False)
            await pg.evaluate("document.querySelector('.mk.place[aria-label^=\"Pier 66\"]').click()"); await pg.wait_for_timeout(400); await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(7000); await pg.evaluate("localStorage.setItem('test-marker','1')")
            await pg.reload(); await pg.wait_for_timeout(2500); s = await st()
            if await pg.evaluate("localStorage.getItem('test-marker')"): break
            print('the test browser lost its whole storage, once more')
        a = await pg.evaluate(SKIP); ok('once a launch was looked at, the next visit still opens at Brooklyn Bridge, with nothing selected', a['ok'] and a['ring'] == [] and await pg.evaluate(MARKED) == [] and NOTHING(s), [s['name'], s['ref']]); await ctx.close()
        ctx, pg = await visit(b, w=1280, h=800, seen=True, place=False); a = await pg.evaluate(SKIP); ok('the same on a wide screen, with its details', a['ok'] and a['sheet'] == 'expanded', a); await ctx.close()
        ctx, pg = await visit(b, mode='all-down', seen=True, place=False); a = await pg.evaluate(SKIP); ok('and with every data source down', a['ok'], a); await ctx.close()

        # ---------- the intro screen not answered, after a link to another screen: the harbor, and the sheet asks ----------
        ctx, pg = await unanswered(b, phone=[['no', 1]]); st = lambda: pg.evaluate(STATE); a = await pg.evaluate(ASKS)
        ok('Explore after a link to another screen opens the harbor, and the sheet asks', a['ok'] and a['zoom'] == 10 and a['title'] == 'Where are you paddling?' and a['sub'] == 'Choose a place to see its current, wind and tide.' and a['buttons'] == ['Use my location', 'Enter a place'], a)
        ok('no launch is marked as yours, and all of them are on the map', a['refs'] == 0 and a['pins'] == 80 and not a['pier4'] and a['saved'] is None and a['arrows'] > 0, a)
        spot = [u for u in pg.sent if '/points/' in u or '/gridpoints/' in u]; ok('no forecast is asked for a place nobody chose', all('gridpoints' not in u or '/OKX/' in u for u in spot) and len([u for u in spot if '/points/' in u]) <= 1, spot[:3])
        al = [u for u in pg.sent if '/alerts/active' in u]; ok('alerts are asked for all New York City waters, not for one launch', al and all('point=' not in u and 'ANZ338' in u and 'NYC061' in u for u in al), al[:1])
        await pg.focus('#grab'); await pg.keyboard.press('ArrowUp'); await pg.wait_for_timeout(300); ok('the sheet has no detailed size to open yet', (await pg.evaluate(ASKS))['sheet'] == 'partial')
        g = await pg.evaluate("(()=>{const r=document.querySelector('#grab').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()"); y0 = await pg.evaluate("document.querySelector('#sheet').getBoundingClientRect().top")
        await pg.mouse.move(*g); await pg.mouse.down(); [await pg.mouse.move(g[0], g[1] - 40 * i) for i in range(1, 9)]; await pg.mouse.up(); await pg.wait_for_timeout(700); y1 = await pg.evaluate("document.querySelector('#sheet').getBoundingClientRect().top")
        ok('pulled up, it settles back where it was', abs(y0 - y1) < 1 and (await pg.evaluate(ASKS))['ok'], [y0, y1])
        await pg.click('#s-less'); await pg.wait_for_timeout(500); ok('Less leaves the time and the slider, and no name', await pg.evaluate("window.__mwt.S.sheet") == 'map' and await pg.evaluate("document.querySelector('#t-place').textContent") == ''); await pg.click('#s-more'); await pg.wait_for_timeout(500); ok('More brings the question back', (await pg.evaluate(ASKS))['ok'])
        await pg.click('#c-layers'); note = await pg.inner_text('#ov-layers'); await pg.click('#l-key'); await pg.wait_for_timeout(300); t = await pg.inner_text('#dlg'); ok('the map key and the glossary open by themselves', 'Shore Stop' in t and 'Max Flood, Max Ebb' in t and 'Sources' not in t and 'reference launch' not in note); await pg.click('#dlg .x')
        await pg.click('#c-bell'); await pg.wait_for_timeout(400); t = await pg.inner_text('#screen'); ok('the bell says that it covers all New York City waters', 'NWS alerts for all New York City waters' in t and 'Pier 4' not in t.split('Rest of the region')[0].split('Coast Guard notices')[0], t[:160]); await pg.click('#n-back')
        ok('nothing on any of it broke', (await pg.evaluate(ASKS))['ok'])
        await pg.click('#ask-enter'); await pg.wait_for_timeout(300); s = await st(); ok('Enter a place opens the search, with no place marked', s['open'] and s['step'] == 'search' and s['focus'] == 'in-q' and await pg.evaluate("document.querySelectorAll('#in-list [aria-current]').length") == 0)
        await pg.click('[data-a=back]'); ok('Back leaves it asking', (await pg.evaluate(ASKS))['ok'])
        # a launch tapped on the map
        await pg.evaluate("document.querySelector('.mk.place[aria-label^=\"Pier 66\"]').click()"); await pg.wait_for_timeout(400); t = await pg.inner_text('#ov-place'); ok('a launch tapped on the map offers its conditions and nothing else: no launch to set, no distance', await pg.evaluate(ACTS) == ['Show conditions'] and not CARD_SETS(t), t[:80])
        await pg.click('#ov-place [data-a=cond]'); await pg.wait_for_timeout(1500); s = await st(); ok('Show conditions there shows its readings, and still sets nothing', s['name'] == 'Pier 66 kayak dock' and s['ref'][0] == 'harbor' and await pg.is_visible('#readings') and await pg.is_visible('#s-more'), s['name'])
        await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(1500); t = await pg.inner_text('#exp'); ok('with its detailed conditions, measured from no launch', 'Tidal Conditions' in t and 'New York City waters' not in await pg.evaluate("document.querySelector('#exp').textContent"))
        await pg.evaluate("window.__mwt.set({focus:null})"); await pg.wait_for_timeout(500); ok('with nothing left to read, it asks again', (await pg.evaluate(ASKS))['ok'])
        # a place is chosen on the first screen and nowhere else (owner, Dec 29: no "Set as launch" on the card)
        await pg.click('#ask-enter'); await pg.wait_for_timeout(300); await pg.keyboard.type('Pier 4 Beach'); await pg.wait_for_timeout(200); await pg.click('[data-place=pier-4-beach]'); await pg.wait_for_timeout(2500); s = await st()
        ok('a place entered from the question opens there, close in, for this visit', s['name'] == 'Pier 4 Beach' and s['ret'] == 'at' and abs(s['zoom'] - 13.6) < .01 and abs(s['at'][0] - s['ref'][1]) < .02 and 'mwt14-ref' not in s['saved'] and await pg.is_visible('#c-ret') and await pg.is_visible('#readings'), s['zoom'])
        al = [u for u in pg.sent if '/alerts/active' in u][-3:]; ok('and the alerts are now about that launch', any('point=' in u for u in al), al)

        # ---------- a place you enter ----------
        ok('the place name is a heading in plain words, with nothing to open', await pg.evaluate(PLAIN, '#loc-h') and await pg.get_by_role('heading', name='Pier 4 Beach', exact=True).count() == 1 and await pg.get_by_role('button', name='choose another place').count() == 0)
        await pg.click('#loc-name'); await pg.wait_for_timeout(300); ok('a tap on it does nothing', not (await st())['open'])
        await pg.evaluate("window.__mwt.set({sheet:'expanded'})"); await pg.wait_for_timeout(800); ok('and the same on the full sheet', await pg.evaluate(PLAIN, '#exp h1') and await pg.inner_text('#exp h1') == 'Pier 4 Beach' and await pg.evaluate("!document.querySelector('#x-place')")); await pg.evaluate("window.__mwt.set({sheet:'partial'})"); await pg.wait_for_timeout(500)
        order = []
        await pg.evaluate("document.querySelector('#grab').focus()")
        for _ in range(8): await pg.keyboard.press('Tab'); order.append(await pg.evaluate("document.activeElement.id||document.activeElement.dataset.go||document.activeElement.className"))
        ok('the keyboard goes past the name to the date, the slider and the readings', 't-date' in order and 't-range' in order and 'current' in order and 'loc-h' not in order, order)
        await pg.add_init_script(F.CHOSE); await find(pg); s = await st()
        ok('the search opens ready to type', s['open'] and s['step'] == 'search' and s['focus'] == 'in-q', s['focus'])
        ok('the starting place is marked in the list', await pg.evaluate("document.querySelector('#in-list [aria-current=true] b').textContent") == 'Pier 4 Beach')
        await pg.click('[data-a=back]'); ok('Back goes to the question, and the place stays', (await st())['step'] == 'ask' and (await st())['name'] == 'Pier 4 Beach')
        await pg.click('[data-a=enter]'); await pg.keyboard.type('Hud'); await pg.wait_for_timeout(150)
        rows = await pg.evaluate("[...document.querySelectorAll('#in-list b')].map(e=>e.textContent)"); ok('typing Hud lists the Hudson River and its places', rows[0] == 'Hudson River' and 'Pier 96 kayak dock' in rows and len(rows) == 11, len(rows))
        await pg.click('[data-place=pier-96-kayak-dock]'); await pg.wait_for_timeout(2500); s = await st()
        ok('the map and the sheet open there', s['name'] == 'Pier 96 kayak dock' and s['sub'] == 'Hudson River · Manhattan' and s['ret'] == 'at' and abs(s['at'][0] - s['ref'][1]) < .02 and abs(s['zoom'] - 13.6) < .01, f"{s['name']} · {s['sub']} · zoom {s['zoom']}"); ok('a screen reader is on the name of the place, as a heading', s['focus'] == 'loc-h', s['focus']); ok('and mark the launch you picked, only that one', len(await pg.evaluate(MARKED)) == 1 and 'Pier 96' in (await pg.evaluate(MARKED))[0], await pg.evaluate(MARKED))
        ok('with its own readings', await pg.evaluate("[...document.querySelectorAll('#readings .v')].every(e=>/\\d/.test(e.textContent))"), await pg.evaluate("document.querySelector('#readings').innerText.replace(/\\s+/g,' ')"))
        ok('no place is kept', NOTHING(s), sorted(s['saved']))
        await find(pg); await pg.keyboard.type('jamaica'); await pg.click('[data-water]'); await pg.wait_for_timeout(2500); s = await st()
        ok('a waterway opens on the waterway and names the launch it reads', s['name'] == 'Jamaica Bay & Rockaway Inlet' and s['sub'].startswith('Near ') and s['zoom'] == 12, f"{s['name']} · {s['sub']}")
        ok('no launch is marked when you choose a whole waterway', await pg.evaluate(MARKED) == [], await pg.evaluate(MARKED))
        await pg.evaluate("(n)=>document.querySelector(`.mk.place[aria-label^=\"${n}\"]`).click()", s['sub'][5:]); await pg.wait_for_timeout(300); t = await pg.inner_text('#ov-place'); ok('and the card of the launch it reads is the same as any other: its conditions, no launch to set, no distance', await pg.evaluate(ACTS) == ['Show conditions'] and not CARD_SETS(t), ' '.join(t.split())[:120]); await pg.click('#ov-place .x')
        await pg.evaluate("location.hash='#notifications'"); await pg.wait_for_timeout(400); t = await pg.inner_text('#screen'); ok('notices are measured from that launch, by name', 'miles of ' + s['sub'][5:] in t); await pg.evaluate("location.hash='#explore'")
        
        KEEP = "(()=>{const S=window.__mwt.S,m=window.__mwt.getMap(),c=m.getCenter();return JSON.stringify([S.ref.id,S.ref.name,S.t,S.day,S.sheet,document.querySelector('#loc-name').textContent,document.querySelector('#t-label').textContent,document.querySelector('#readings').innerText,c.lat.toFixed(4),c.lng.toFixed(4),m.getZoom()])})()"
        await pg.evaluate("(()=>{const M=window.__mwt,d=new Date();d.setDate(d.getDate()+1);d.setHours(14,45,0,0);M.set({day:1,t:d.getTime(),exact:false})})()"); await pg.wait_for_timeout(1500); was = await pg.evaluate(KEEP); lost = []
        for x in ('#nav [data-tab=route]', '#nav [data-tab=trip]', '#nav [data-tab=settings]', '#c-bell'):
            await pg.click(x); await pg.wait_for_timeout(500); away = await pg.evaluate('location.hash'); await pg.click('#n-back' if x == '#c-bell' else '#nav [data-tab=explore]'); await pg.wait_for_timeout(700); now = await pg.evaluate(KEEP)
            if now != was or away == '#explore': lost.append([away, was, now])
        ok('the chosen place, day, time and map stay after Route, Trip, Settings and Notifications', not lost, lost or was[:120]); await pg.evaluate("window.__mwt.set({day:0,t:null})")
        await find(pg); await pg.keyboard.type('zzz <b>x'); await pg.wait_for_timeout(100); none = await pg.inner_text('#in-list'); ok('nothing found says so, in the words typed', 'No match for “zzz <b>x”' in none, none[:60])
        await pg.click('[data-a=clear]'); ok('Clear empties the field', await pg.input_value('#in-q') == '' and await pg.evaluate("document.querySelectorAll('#in-list button').length") == 91)
        await pg.keyboard.type('mcneil'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(500); ok('Enter takes the only result', (await st())['name'].startswith('McNeil'))
        await find(pg); await pg.keyboard.type('pier'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(200); ok('but never guesses between several', (await st())['open'])
        await ctx.close()

        # ---------- your location ----------
        ctx, pg = await visit(b, NEAR); st = lambda: pg.evaluate(STATE); await pg.click('[data-a=locate]'); await pg.wait_for_timeout(3500); s = await st(); home = s['name']
        ok('your location opens at the station nearest to you', not s['open'] and s['ref'][0] == await pg.evaluate(NEAREST, True) and s['ret'] == 'at', s['name'])
        ok('the sheet says so, and how far it is from you', s['sub'].startswith('Nearest NOAA current station · ') and s['sub'].endswith(' mi from you'), s['sub']); ok('you are marked; no launch or station is selected', await pg.evaluate(MARKED) == [] and await pg.evaluate(RINGS) == 0, await pg.evaluate(MARKED)); ok('you and the station are both on the map', await pg.evaluate("(()=>{const S=window.__mwt.S,m=window.__mwt.getMap(),t=document.querySelector('#sheet').getBoundingClientRect().top;return [S.you,S.ref].every(p=>{const q=m.project([p.lon,p.lat]);return q.x>0&&q.x<innerWidth&&q.y>0&&q.y<t})})()"), s['zoom'])
        dot = await pg.evaluate("(()=>{const e=document.querySelector('.mk.you'),r=e.getBoundingClientRect(),m=window.__mwt.getMap(),S=window.__mwt.S,q=m.project([S.you.lon,S.you.lat]);return {text:e.innerText.trim(),label:e.getAttribute('aria-label'),off:Math.hypot(r.left+r.width/2-q.x,r.top+r.height/2-q.y)}})()")
        ok('one blue dot, marked You, on your spot', s['dots'] == 1 and dot['text'] == 'You' and dot['off'] < 1.5, dot)
        ok('the map is centred on the station, not on you', abs(s['at'][0] - s['ref'][1]) < .0005 and abs(s['at'][1] - s['ref'][2]) < .0005, s['at'])
        ok('no speed covers the dot', not await pg.evaluate("(()=>{const y=[...document.querySelectorAll('.mk.you i,.mk.you .lbl')].map(e=>e.getBoundingClientRect());return [...document.querySelectorAll('.mk.cur:not(.compact):not(.off) .lbl')].filter(l=>{const r=l.getBoundingClientRect();return y.some(k=>r.left<k.right-1&&r.right>k.left+1&&r.top<k.bottom-1&&r.bottom>k.top+1)}).length})()") and not await pg.evaluate(OVER))
        n = len(pg.sent); box = await pg.evaluate("(()=>{const r=document.querySelector('.mk.you i').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()"); await pg.touchscreen.tap(*box); await pg.wait_for_timeout(1500); s = await st()
        ok('a tap on the dot sends nothing and selects nothing', s['ret'] == 'at' and s['name'] == home and not any('/points/' in u for u in pg.sent[n:]))
        # everything the app can do with a place, then look for the position everywhere
        for x in ("window.__mwt.set({sheet:'expanded'})", "window.__mwt.refresh()", "window.__mwt.set({sheet:'partial'})", "location.hash='#notifications-marine'", "location.hash='#explore'"): await pg.evaluate(x); await pg.wait_for_timeout(1500)
        marks = ('40.769', '73.990', '73.991', '40.7690', '73.9905'); pts = sorted({u.split('/points/')[1].split()[0] for u in pg.sent if '/points/' in u}); hit = [u for u in pg.sent if any(m in u for m in marks)]
        ok('the test can tell you from the station', not any(m in f"{s['ref'][1]:.4f} {s['ref'][2]:.4f}" for m in marks), s['ref'])
        ok(f'your exact position is in none of the {len(pg.sent)} requests', not hit and len(pg.sent) > 30, hit[:2] or 'NWS was asked about ' + ', '.join(pts))
        kept = await pg.evaluate(KEPT); ok('and in nothing the phone keeps', not any(m in kept for m in marks) and 'mwt14-area' not in kept and 'mwt14-intro' in kept, f'{len(kept)} characters looked through')
        await ctx.set_geolocation({'latitude': 40.7715, 'longitude': -73.9930, 'accuracy': 20}); await pg.wait_for_timeout(11500); s = await st()
        ok('the dot follows you, and the station stays', abs(s['you'][0] - 40.7715) < 1e-6 and s['name'] == home and ' mi from you' in s['sub'], s['sub'])
        await ctx.clear_permissions(); await pg.wait_for_timeout(12500); s = await st(); ok('it goes away when you switch location off', s['dots'] == 0 and s['you'] is None and s['sub'] == 'Nearest NOAA current station', s['sub'])
        await pg.click('#c-bell'); await pg.wait_for_timeout(400); t = await pg.inner_text('#screen'); ok('the bell is about the water near you', f'NWS alerts for {home} and the harbor' in t and f'miles of {home}' in t and any('/alerts/active' in u and 'point=' in u for u in pg.sent), t[:160]); await pg.click('#n-back')
        await pg.reload(); await pg.wait_for_timeout(2500); s = await st(); a = await pg.evaluate(SKIP); ok('next time: Brooklyn Bridge, no dot, no question, nothing selected', a['ok'] and not s['open'] and s['dots'] == 0 and await pg.evaluate(MARKED) == [] and a['ring'] == [], s['name']); await ctx.close()

        # ---------- what an older version kept (owner, Dec 29: "Pier 4 is still selected by default and it should no longer be") ----------
        for old in ('"pier-4-beach"', '"near:pier-4-beach"', '"waterway:Hudson River"', '{"id":"SUB0003","name":"Test Hudson River, Pier 25","lat":40.72,"lon":-74.018}'):
            ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await pg.add_init_script(f"if(!localStorage.getItem('zz')){{localStorage.setItem('zz','1');localStorage.setItem('mwt14-intro','1');localStorage.setItem({json.dumps('mwt14-area' if old[0] == '{' else 'mwt14-ref')},{json.dumps(old)})}}")
            await F.install(pg, 'up', intro=True); await pg.goto(F.BASE + '#explore'); await pg.wait_for_timeout(3000); a = await pg.evaluate(SKIP); one = a['ok'] and a['ring'] == [] and a['saved'] is None and await pg.evaluate(MARKED) == [] and 'Pier 4' not in await pg.inner_text('#dock')
            await pg.wait_for_timeout(5000); await pg.reload(); await pg.wait_for_timeout(2500); a = await pg.evaluate(SKIP); ok(f'{old} kept by an older version does not come back, on this visit or the next', one and a['ok'] and a['saved'] is None, a); await ctx.close()
        ctx, pg = await visit(b, seen=True, place=False); st = lambda: pg.evaluate(STATE)
        await pg.evaluate("window.__mwt.set({view:{kind:'view',id:'v',name:'Hudson River',sub:'',lat:40.735,lon:-74.02}})"); await pg.wait_for_timeout(500)
        await pg.evaluate("[...document.querySelectorAll('.mk.cur')].find(e=>/NOAA (prediction|published)/.test(e.getAttribute('aria-label'))).click()"); await pg.wait_for_timeout(500); s = await st(); one = await pg.evaluate(RINGS) == 1 and s['sub'].startswith('NOAA current station ') and NOTHING(s)
        await pg.wait_for_timeout(6000); await pg.reload(); await pg.wait_for_timeout(2500); a = await pg.evaluate(SKIP); ok('after looking around and tapping a station, the next visit opens at Brooklyn Bridge, with nothing selected', one and a['ok'] and a['ring'] == [] and a['saved'] is None, a); await ctx.close()

        # ---------- when it does not work ----------
        async def fails(name, title, acts, **k):
            ctx, pg = await visit(b, **k); await pg.click('[data-a=locate]'); await pg.wait_for_timeout(1200)
            for _ in range(20):
                if (await pg.evaluate(STATE))['note']: break
                await pg.wait_for_timeout(500)
            s = await pg.evaluate(STATE); ok(f'{name}: "{title}"', s['open'] and s['note'] == title, s['note']); ok(f'{name}: the message is read out', s['focus'] == 'in-note', s['focus'])
            seen = await pg.evaluate("[...document.querySelectorAll('#in-note button')].map(e=>e.innerText.trim())"); ok(f'{name}: its buttons, without the one that is already below it', seen == acts, seen)
            await pg.click('[data-a=enter]'); await pg.keyboard.type('valentino'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(1200); s = await pg.evaluate(STATE)
            ok(f'{name}: entering a place still works', not s['open'] and s['name'] == 'Valentino Pier beach' and s['dots'] == 0, s['name']); return ctx
        await (await fails('location declined', 'Location is off', ['How to turn it on'])).close()
        await (await fails('far away', 'You’re outside our area', [], geo=BOSTON)).close()
        await (await fails('no position', 'Location not found', ['Refresh'], phone=[['no', 2]])).close()
        await (await fails('only a rough position, 3 miles', 'Location is approximate', ['How to turn it on'], phone=[['ok', 40.769, -73.99, 5000]])).close()
        ctx, pg = await visit(b, phone=[['no', 3], ['ok', 40.769, -73.99, 900], ['ok', 40.769, -73.99, 30]]); await pg.click('[data-a=locate]'); await pg.wait_for_timeout(900); await pg.click('#in-note [data-a=locate]'); await pg.wait_for_timeout(1500); s = await pg.evaluate(STATE)
        ok('Refresh in the message works once the phone knows, and waits for the better answer', not s['open'] and s['sub'].endswith('from you') and await pg.evaluate('window.__mwt.S.you.acc') == 30); await ctx.close()
        ctx, pg = await visit(b, phone=[['ok', 40.769, -73.99, 900]]); await pg.click('[data-a=locate]'); await pg.wait_for_timeout(300); busy = await pg.inner_text('#in-loc'); await pg.click('[data-a=skip]'); await pg.wait_for_timeout(7500); s = await pg.evaluate(STATE)
        ok('Skip while it is looking: it says so, stops, and nothing else opens later', 'Finding you' in busy and (await pg.evaluate(SKIP))['ok'] and s['you'] is None and s['dots'] == 0, busy); await ctx.close()
        ctx, pg = await visit(b, NEAR, mode='all-down'); await pg.click('[data-a=locate]'); await pg.wait_for_timeout(3500); s = await pg.evaluate(STATE); ok('with every data source down it still opens near you, with no launch named', not s['open'] and s['name'] == 'Hudson River' and s['sub'] == 'Near you' and await pg.evaluate(MARKED) == [], [s['name'], s['sub']]); await ctx.close()
        ctx, pg = await visit(b, url='#settings'); ok('a link to another screen is not covered by it', not (await pg.evaluate(STATE))['open']); await ctx.close()
        ctx, pg = await visit(b, url='?intro=1#explore', seen=True); ok('?intro shows it again for a test', (await pg.evaluate(STATE))['open']); await ctx.close()

        # ---------- "Use my location" on the sheet ----------
        async def asked(**k): ctx, pg = await unanswered(b, **k); return ctx, pg, lambda: pg.evaluate(STATE)
        ctx, pg, st = await asked(phone=[['ok', 40.76903, -73.99054, 900], ['ok', 40.76903, -73.99054, 40]]); n0 = await pg.evaluate('window.__asked'); await pg.click('#ask-loc'); await pg.wait_for_timeout(120); busy = await pg.inner_text('#ask-loc'); live = await pg.inner_text('#ask-live'); await pg.wait_for_timeout(3000); s = await st()
        ok('it finds you without leaving the map', n0 == 0 and busy == live == 'Finding you…' and s['ref'][0] == await pg.evaluate(NEAREST, True) and s['dots'] == 1 and not s['open'], [busy, s['name']])
        ok('and still sends your exact position nowhere', not [u for u in pg.sent if any(m in u for m in ('40.769', '73.990', '73.991'))]); await ctx.close()
        for name, title, k in (('declined', 'Location is off', dict(phone=[['no', 1]])), ('far away', 'You’re outside our area', dict(geo=BOSTON)), ('no position', 'Location not found', dict(phone=[['no', 2]]))):
            ctx, pg, st = await asked(**k); await pg.click('#ask-loc'); await pg.wait_for_timeout(1500)
            for _ in range(20):
                s = await st()
                if s['note']: break
                await pg.wait_for_timeout(500)
            ok(f'on the sheet, {name}: "{title}", read out', s['open'] and s['note'] == title and s['focus'] == 'in-note', s['note'])
            await pg.click('[data-a=skip]'); await pg.wait_for_timeout(2000); a = await pg.evaluate(SKIP); ok(f'on the sheet, {name}: Skip opens Brooklyn Bridge, and marks no launch', a['ok'] and await pg.evaluate(MARKED) == [], a); await ctx.close()
        ctx, pg, st = await asked(phone=[['ok', 40.76903, -73.99054, 900]]); await pg.click('#ask-loc'); await pg.click('#ask-enter'); await pg.keyboard.type('mcneil'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(7500); s = await st(); ok('a place entered while it looks wins, and nothing moves later', s['name'].startswith('McNeil') and s['you'] is None and not s['open'], s['name']); await ctx.close()
        ctx, pg, st = await asked(mode='all-down'); a = await pg.evaluate(ASKS); ok('with every data source down it still asks', a['ok'], a); await pg.wait_for_timeout(9000); n = await pg.evaluate("(()=>{const e=document.querySelector('#net');return e.hidden?'':e.innerText.trim()})()"); ok('and the notice names no reading, since none is on screen', n == 'Weather alerts, Coast Guard notices and current stations didn’t load. Trying again.', n); await ctx.close()

        # ---------- it fits, and can be read and tapped ----------
        for w, h in ((320, 568), (360, 640), (393, 852), (844, 390), (820, 1180), (1280, 800)):
            ctx, pg, st = await asked(w=w, h=h); out = await pg.evaluate("""()=>{const o=[],s=document.querySelector('#sheet').getBoundingClientRect(),n=document.querySelector('#nav').getBoundingClientRect();for(const e of document.querySelectorAll('#asks button,#loc-ask,#loc-sub')){const r=e.getBoundingClientRect(),t=e.textContent;if(r.left<s.left||r.right>s.right+1)o.push('outside: '+t);if(e.scrollWidth>e.clientWidth+1&&e.clientWidth)o.push('cut: '+t);if(e.tagName==='BUTTON'&&(r.height<44||r.width<44))o.push('small: '+t);if(innerWidth<900&&e.tagName==='BUTTON'&&r.bottom>n.top+1)o.push('behind the navigation: '+t)}
              const c=getComputedStyle(document.querySelector('#ask-loc'));if(!c.backgroundColor.includes('184, 243, 93'))o.push(c.backgroundColor);return o}"""); a = await pg.evaluate(ASKS); await pg.screenshot(path=f'tests/out/asks-{w}x{h}.png'); ok(f'{w} by {h}: the question on the sheet fits, targets are 44 px', not out and a['ok'], out or a); await ctx.close()
        for w, h in ((320, 568), (360, 640), (375, 812), (393, 852), (430, 932), (844, 390), (820, 1180), (1280, 800)):
            ctx, pg = await visit(b, BOSTON, w, h); out = []
            for step in ('ask', 'note', 'search'):
                if step == 'note': await pg.click('[data-a=locate]'); await pg.wait_for_timeout(700)
                if step == 'search': await pg.click('[data-a=enter]'); await pg.wait_for_timeout(200)
                out += [step + ' ' + x for x in await pg.evaluate("""()=>{const d=document.querySelector('#intro'),D=d.getBoundingClientRect(),o=[];if(d.scrollWidth>d.clientWidth+1)o.push('scrolls sideways');
                  for(const e of d.querySelectorAll('button,h1:not(.vh),p:not(.vh),b,small')){if(!e.offsetParent)continue;const r=e.getBoundingClientRect();if(r.left<D.left-1||r.right>D.right+1)o.push('cut off: '+e.textContent.slice(0,30));if(e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline')o.push('too wide: '+e.textContent.slice(0,30));if(e.tagName==='BUTTON'&&(r.height<43.5||r.width<43.5))o.push('small target: '+e.textContent.slice(0,30)+Math.round(r.height))}
                  const s=d.querySelector('.in-skip');if(s){s.scrollIntoView();const r=s.getBoundingClientRect();if(r.bottom>D.bottom+1)o.push('Skip out of reach')}return o}""")]
                await pg.evaluate("document.querySelectorAll('#intro .in-ask').forEach(e=>e.scrollTop=0)"); await pg.screenshot(path=f'tests/out/intro-{w}x{h}-{step}.png')
            ok(f'{w} by {h}: everything fits, nothing is cut, targets are 44 px', not out, out[:4]); await ctx.close()
        await b.close()
    print(f'{len(bad)} failed: {bad}' if bad else 'all checks passed'); sys.exit(1 if bad else 0)

asyncio.run(main())
