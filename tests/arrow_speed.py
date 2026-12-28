"""How long until the current arrows show? Opens built pages at phone size with nothing kept from before, and times the first arrow,
half of them and all of them in view: at the start, after moving the map to the Hudson, and when the app is opened a second time.
Real street map, NOAA and harbor model. Several builds are taken in turn, so all meet the same network.
Usage: python3 tests/arrow_speed.py <rounds> name=page.html [name=page.html ...]   (needs network)"""
import asyncio, pathlib, statistics as st, sys, time
from playwright.async_api import async_playwright

HUDSON = [-74.0135, 40.7600]
# arrows in the part of the map you can see (above the sheet), by kind; a model arrow at rest or left out does not count
IN_VIEW = """window.__seen=()=>{const M=window.__mwt,m=M&&M.getMap&&M.getMap();if(!m)return null;const b=m.getContainer().getBoundingClientRect(),s=document.querySelector('#sheet').getBoundingClientRect(),H=Math.min(b.bottom,s.top);let st=0,mo=0;
  for(const e of document.querySelectorAll('.mk.cur')){if(e.classList.contains('off')||e.classList.contains('still')||!e.querySelector('.arw'))continue;const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;if(x<b.left||x>b.right||y<b.top||y>H)continue;e.classList.contains('model')?mo++:st++}
  return [st,mo]}"""
# reads the count about 20 times a second inside the page, so the test itself adds no delay
WATCH = "window.__log=[];window.__t0=performance.now();clearInterval(window.__iv);window.__iv=setInterval(()=>{const c=window.__seen();if(c)window.__log.push([Math.round(performance.now()-window.__t0),...c])},50)"

def marks(log, base=0):
    end = log[-1]; out = {}
    for name, pick in (('stations', lambda r: r[1]), ('model', lambda r: r[2]), ('all', lambda r: r[1] + r[2])):
        n = pick(end); out[name] = (n, *[None if not n else next((round((r[0] + base) / 1000, 1) for r in log if pick(r) >= max(1, k * n)), None) for k in (0.001, 0.5, 1)])
    return out

async def quiet(pg, least, most):
    """Waits until the number of arrows has not changed for 8 seconds."""
    t = time.time(); last, since = None, time.time()
    while time.time() - t < most:
        await pg.wait_for_timeout(500); c = await pg.evaluate('window.__seen()')
        if c != last: last, since = c, time.time()
        if time.time() - t > least and time.time() - since > 8 and c and sum(c): break

async def one(b, url, slow):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=2, timezone_id='America/New_York', is_mobile=True, has_touch=True); pg = await ctx.new_page(); res = {}
    if slow: cdp = await ctx.new_cdp_session(pg); await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 120, 'downloadThroughput': 1.1e6, 'uploadThroughput': 4e5})
    await pg.add_init_script(IN_VIEW + ';' + WATCH)
    await pg.goto(url, wait_until='commit'); await quiet(pg, 15, 90); res['start'] = marks(await pg.evaluate('window.__log'))
    if not sum(v[0] for v in res['start'].values()): print('  no arrows at the start'); await ctx.close(); return None
    await pg.evaluate("window.__mwt.set({sheet:'map',base:'chart'})"); await pg.wait_for_timeout(9000)
    # a quick move, as with a finger: the clock starts when the map stops
    await pg.evaluate("(c)=>new Promise(r=>{const m=window.__mwt.getMap();m.once('moveend',()=>{" + WATCH + ";r()});m.easeTo({center:c,zoom:12.1,duration:400,padding:{top:0,bottom:0,left:0,right:0}})})", HUDSON)
    await quiet(pg, 10, 60); res['hudson'] = marks(await pg.evaluate('window.__log')); await pg.wait_for_timeout(500)
    pg2 = await ctx.new_page(); await pg.close(); await pg2.add_init_script(IN_VIEW + ';' + WATCH)
    if slow: cdp = await ctx.new_cdp_session(pg2); await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 120, 'downloadThroughput': 1.1e6, 'uploadThroughput': 4e5})
    await pg2.goto(url, wait_until='commit'); await quiet(pg2, 12, 60); res['opened again'] = marks(await pg2.evaluate('window.__log'))
    await ctx.close(); return res

async def main():
    rounds, builds = int(sys.argv[1]), [a.split('=', 1) for a in sys.argv[2:]]; got = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        for r in range(rounds):
            for name, path in builds[r % len(builds):] + builds[:r % len(builds)]:
                for slow in (False, True):
                    try: res = await one(b, pathlib.Path(path).resolve().as_uri() + '#explore', slow)
                    except Exception as e: print('  FAILED', name, str(e).splitlines()[0]); continue
                    if not res: continue
                    for when, m in res.items():
                        for kind, v in m.items(): got.setdefault((slow, when, kind, name), []).append(v)
                    print(f"round {r + 1} {name} {'phone network' if slow else 'fast network'}:", {k: v for k, v in res.items()}, flush=True)
    print('\nMIDDLE OF ALL ROUNDS, seconds to the first arrow / half / all')
    for (slow, when, kind, name), v in sorted(got.items(), key=lambda q: q[0]):
        mid = [st.median([x[i] for x in v if x[i] is not None] or [-1]) for i in (0, 1, 2, 3)]; print(f"{'phone' if slow else 'fast '} | {when:12} | {kind:8} | {name:14} | {mid[0]:.0f} arrows | {mid[1]:.1f} / {mid[2]:.1f} / {mid[3]:.1f} | rounds {len(v)}")

if __name__ == '__main__': asyncio.run(main())
