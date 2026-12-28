"""Temporary (Dec 28): why station_check differs at Hell Gate at the slack. The same moments in two builds, this one and the map build's
03ae04e, beside NOAA's 6-minute rows and NOAA's own value for that very minute. Usage: python3 tests/hell_gate.py"""
import asyncio, math, pathlib, time, urllib.request
from playwright.async_api import async_playwright
from live import open_app
from station_check import get, iso, turn, API, AT, READ
import datetime as dt, urllib.parse
OLD = 'https://raw.githubusercontent.com/MyWaterTrails/my-water-trails/03ae04e80a7f23d1ab15c6d14a165987b0c8c62e/index.html'
ID = 'NYH1924'
def rows(interval, rng):
    q = {'product': 'currents_predictions', 'station': ID, 'begin_date': iso(time.time() * 1000).strftime('%Y%m%d'), 'range': rng, 'interval': interval, 'vel_type': 'speed_dir', 'units': 'english', 'time_zone': 'gmt', 'format': 'json'}
    r = get(API + urllib.parse.urlencode(q)) or {}; cp = (r.get('current_predictions') or {}).get('cp')
    if not isinstance(cp, list) or not cp or 'Speed' not in cp[0]: print(f'interval {interval}: no answer', str(r)[:300]); return {}
    out = {int(dt.datetime.fromisoformat(e['Time'].replace(' ', 'T') + '+00:00').timestamp() * 1000): (float(e['Speed']), float(e['Direction'])) for e in cp}
    k = sorted(out); print(f'interval {interval}: {len(k)} rows, first two {k[1] - k[0]} ms apart'); return out
async def main():
    six = rows('6', '61'); one = rows('1', '37'); new = pathlib.Path('index.html').resolve(); old = new.parent / 'tests/out/old.html'; old.parent.mkdir(parents=True, exist_ok=True)
    old.write_bytes(urllib.request.urlopen(OLD, timeout=60).read())
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
        async def read(name, page):
            ctx = await b.new_context(viewport={'width': 900, 'height': 900}, timezone_id='America/New_York'); pg = await ctx.new_page()
            await open_app(pg, 12000, page.as_uri() + '#explore'); await pg.evaluate("window.__mwt.set({sheet:'map'})")
            await pg.evaluate("window.__mwt.getMap().jumpTo({center:[-73.9383,40.7783],zoom:12})"); await pg.wait_for_timeout(9000)
            ev = await pg.evaluate("(id)=>(window.__mwt.S.cev[id]||[]).filter(x=>x.ty==='slack'&&x.t>Date.now()).slice(0,4).map(x=>x.t)", ID)
            base = 1798481700000  # Dec 28, 18:15 UTC, the moment that differed
            res = {}
            for t in sorted({base + k * 180000 for k in range(-4, 5)} | {e + k * 180000 for e in ev for k in (-2, 0, 2)}):
                await pg.evaluate(AT, t); await pg.wait_for_timeout(700); r = next((x for x in await pg.evaluate(READ) if x['id'] == ID), None); res[t] = r and (r['shape'], r['text'], r['dir'])
            await ctx.close(); return res
        A, B = await asyncio.gather(read('this build', new), read('03ae04e', old)); await b.close()
    print('| UTC | this build | map build 03ae04e | NOAA row before | NOAA row after | between the rows | NOAA for that minute |')
    f = lambda o: f'{o[0]:.3f} kt {o[1]:.0f}' if o else '-'
    for t in sorted(set(A) | set(B)):
        lo = max((k for k in six if k <= t), default=None); hi = min((k for k in six if k >= t), default=None); mid = None
        if lo and hi:
            w = 0 if hi == lo else (t - lo) / (hi - lo); u, v = [(1 - w) * six[lo][0] * g(math.radians(six[lo][1])) + w * six[hi][0] * g(math.radians(six[hi][1])) for g in (math.sin, math.cos)]; mid = (math.hypot(u, v), math.degrees(math.atan2(u, v)) % 360)
        print('|', iso(t).strftime('%b %d %H:%M:%S'), '|', A.get(t), '|', B.get(t), '|', f(six.get(lo)), '|', f(six.get(hi)), '|', f(mid), '|', f(one.get(t // 60000 * 60000)), '|')
if __name__ == '__main__': asyncio.run(main())
