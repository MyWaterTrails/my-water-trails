"""Today's Tidal List leaves out nothing between its first and last row, and always reaches the next two current events and the next two tides (owner,
Dec 31). Every row is compared with NOAA's own list for Brooklyn Bridge (NYH1920, tides 8517847), kept here as NOAA sent it on Dec 30.
Usage: python3 tests/list_no_gaps_test.py [0/3]"""
import asyncio, datetime as dt, importlib, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.async_api import async_playwright
# month, day, hour, minute in New York, then what: s slack, f max flood, e max ebb (knots), H high, L low (feet)
CUR = """12300020f2.4 12300237s 12300550e2.72 12300903s 12301248f2.55 12301513s 12301838e2.53 12302140s 12310118f2.46 12310336s 12310703e2.68 12311007s
12311346f2.58 12311612s 12311940e2.71 12312235s 01010209f2.69 01010432s 01010808e2.89 01011103s 01011437f2.73 01011705s 01012043e2.77 01012330s
01020304f2.74 01020531s 01020910e2.97 01021159s 01021533f2.74 01021801s 01022138e2.88 01030022s 01030358f2.8 01030627s 01031003e3.06 01031252s
01031625f2.75 01031853s 01032225e2.97 01040111s 01040449f2.85 01040719s 01041051e3.09 01041341s 01041714f2.73 01041940s 01042309e3"""
TIDE = """12300128H4.622 12300730L0.247 12301343H4.527 12301959L-0.235 12310225H4.616 12310834L0.317 12311443H4.13 12312050L-0.13 01010325H4.66 01010932L0.321
01011550H3.849 01012143L0.017 01020429H4.724 01021030L0.321 01021656H3.75 01022235L0.151 01030524H4.844 01031124L0.303 01031749H3.746 01032324L0.262
01040610H4.93 01041215L0.278 01041834H3.737"""
NY = dt.timezone(dt.timedelta(hours=-5))
def read(s): return [(dt.datetime(2026 if x[0] == '1' else 2027, int(x[:2]), int(x[2:4]), int(x[4:6]), int(x[6:8]), tzinfo=NY), x[8], float(x[9:] or 0)) for x in s.split()]
CUR, TIDE = read(CUR), read(TIDE); clock = lambda t: t.strftime('%-I:%M %p')
def row(e):
    t, k, v = e
    return clock(t) + ' ' + ({'s': 'Slack', 'f': 'Max Flood', 'e': 'Max Ebb', 'H': 'High', 'L': 'Low'}[k]) + ' ' + (f'{v:.1f} ft' if k in 'HL' else f'{v:.1f} kt')
def wanted(now, day, cur, tide):
    """What the List must show, worked out from NOAA's list alone."""
    d0 = now.replace(hour=0, minute=0) + dt.timedelta(days=day); d1 = d0 + dt.timedelta(days=1); every = sorted(cur + tide)
    if day: return [row(e) for e in every if d0 <= e[0] < d1]
    past = [e for e in cur or tide if e[0] <= now][-1][0]; ends = [[e for e in l if e[0] > now][1][0] for l in (cur, tide) if l]
    out = []; to = [e for e in every if past <= e[0] and (e[0] < d1 or e[0] <= max(ends))]
    for i, e in enumerate(to):
        if e[0] > now and (not i or to[i - 1][0] <= now): out.append('Now · ' + clock(now))
        if e[0] >= d1 and to[i - 1][0] < d1: out.append('Tomorrow · ' + d1.strftime('%a, %b %-d'))
        out.append(('Yesterday ' if e[0] < d0 else '') + row(e))
    return out
ALL, NONE = 'as NOAA sent it', 'no station near'
CASES = [  # what, when, days ahead, currents, tides, words that must be there
    ('an evening: the overnight Max Flood is there', '2026-12-30 16:40', 0, ALL, ALL, '1:18 AM Max Flood 2.5 kt'),
    ('an evening: the Slack and Max Flood before the second tide are there', '2027-01-02 17:40', 0, ALL, ALL, '12:22 AM Slack 0.0 kt 3:58 AM Max Flood 2.8 kt'),
    ('a morning: today is enough', '2026-12-31 08:00', 0, ALL, ALL, ''),
    ('five minutes before midnight', '2026-12-31 23:55', 0, ALL, ALL, 'Tomorrow · Fri, Jan 1'),
    ('five minutes after midnight', '2027-01-01 00:05', 0, ALL, ALL, 'Yesterday 10:35 PM Slack'),
    ('in the minute of an event', '2026-12-31 19:40', 0, ALL, ALL, ''),
    ('tides and no current', '2026-12-30 21:30', 0, NONE, ALL, 'No nearby current station.'),
    ('a current and no tides', '2026-12-30 21:45', 0, ALL, NONE, 'No local tide prediction available.'),
    ('the next day: that day only', '2026-12-30 16:40', 1, ALL, ALL, ''),
    ('three days on: that day only', '2026-12-30 23:55', 3, ALL, ALL, ''),
    ('NOAA sends no currents', '2026-12-30 16:40', 0, None, ALL, ''),
    ('NOAA sends no tides', '2027-01-02 17:40', 0, ALL, None, ''),
    ('NOAA sends neither', '2026-12-30 16:40', 0, None, None, ''),
]
ROWS = "[...document.querySelectorAll('#g-tidal .evlist tbody tr')].map(r=>{const td=[...r.children];return (td.length>1?[td[0],td[1],td[3]]:td).map(x=>x.innerText.trim()).join(' ').replace(/\\s+/g,' ')})"
DOTS = "[...document.querySelectorAll('#p-current svg.chart circle title,#p-tide svg.chart circle title')].map(x=>x.textContent)"
async def case(b, c, bad):
    name, when, day, cur, tide, says = c; now = dt.datetime.fromisoformat(when).replace(tzinfo=NY); os.environ['MWT_TEST_NOW'] = now.astimezone(dt.timezone.utc).isoformat()
    import fixtures as F
    importlib.reload(F); utc = lambda t: F.fmt(t.astimezone(dt.timezone.utc)); U = dt.timezone.utc
    F.CUR[:] = [] if cur == NONE else [{**F.CUR[0], 'type': 'S'}]; F.TIDE[:] = [] if tide == NONE else [{'id': '8517847', 'name': 'Brooklyn Bridge', 'lat': 40.7033, 'lng': -73.9883}]
    F.cur_events = lambda s, start, hours=192: [] if cur is None else [{'Type': {'s': 'slack', 'f': 'flood', 'e': 'ebb'}[k], 'Time': utc(t), 'Velocity_Major': -v if k == 'e' else v, 'meanFloodDir': 47, 'meanEbbDir': 234, 'Bin': '1'} for t, k, v in CUR if start <= t.astimezone(U) < start + dt.timedelta(hours=hours)]
    F.NO_SERIES.add('NYH1920'); F.tide_hilo = lambda start: [] if tide is None else [{'t': utc(t), 'type': k, 'v': str(v)} for t, k, v in TIDE]; F.tide_series = lambda start: []
    ctx = await b.new_context(viewport={'width': 393, 'height': 852}, timezone_id='America/New_York'); pg = await ctx.new_page(); await F.install(pg); await pg.goto(F.BASE + '#explore')
    await pg.wait_for_function("window.__mwt&&window.__mwt.S.cst&&window.__mwt.S.tst", timeout=40000); await pg.evaluate("d=>window.__mwt.set({sheet:'expanded',tideView:'list',day:d})", day)
    want = [] if cur is None and tide is None else wanted(now, day, CUR if cur == ALL else [], TIDE if tide == ALL else []); got = None
    plain = lambda r: re.sub(r'Slack before (Flood|Ebb)', 'Slack', r)
    for _ in range(24):
        await pg.wait_for_timeout(500); got = [plain(r) for r in await pg.evaluate(ROWS)]; text = ' '.join((await pg.evaluate("document.querySelector('#g-tidal').innerText")).split())
        if got == want and says in ' '.join([*got, text]): break
    good = got == want and says in ' '.join([*got, text]); print('PASS' if good else 'FAIL', f'{name}: {len(got)} rows, as in NOAA\'s list', '' if good else (got, want, text[:200]), flush=True); bad.extend([] if good else [name])
    if want:  # the chart draws that day only; what it draws and the List says must be the same events
        await pg.evaluate("window.__mwt.set({tideView:'charts'})"); await pg.wait_for_timeout(900); dots = [re.sub(r'^(.*M) (slack|flood|ebb)$', r'\1 \2', d) for d in await pg.evaluate(DOTS)]
        d0 = now.replace(hour=0, minute=0) + dt.timedelta(days=day); on = [e for e in (CUR if cur == ALL else []) + (TIDE if tide == ALL else []) if d0 <= e[0] < d0 + dt.timedelta(days=1)]
        drawn = sorted(f'{clock(t)} {dict(s="slack", f="flood", e="ebb")[k]}' if k in 'sfe' else f'{"High" if k == "H" else "Low"} {v:.1f} ft {clock(t)}' for t, k, v in on)
        same = sorted(dots) == drawn; print('PASS' if same else 'FAIL', f'{name}: the chart draws the same {len(drawn)} events of the day', '' if same else (sorted(dots), drawn), flush=True); bad.extend([] if same else [name + ', chart'])
    await ctx.close()
async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        i, n = map(int, (sys.argv[1] if len(sys.argv) > 1 else '0/1').split('/'))  # 0/3 runs every third case, so three can run side by side
        for c in CASES[i::n]: await case(b, c, bad)
        await b.close()
    print('all passed' if not bad else f'FAILED: {bad}'); return bad
if __name__ == '__main__': sys.exit(bool(asyncio.run(main())))
