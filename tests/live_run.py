"""Runs one live check, and tells three endings apart (Dec 30, a day on which NOAA's service failed on and off for hours):
  passed       the check ran and found nothing wrong
  failed       the check found something wrong while the data services answered: look at the app
  NOT CHECKED  it found something wrong, but a data service did not answer the app in that time, so nothing is known. It is tried again when NOAA is steady,
               three times at most. It is never counted as passed: the run's last line names it, and it has to run again before a merge.
One rule for every live check, so none of them has to know about outages. A fault that no missing answer can cause fails at once.
Usage: python tests/live_run.py arrow_land standard 3/4"""
import asyncio, datetime as dt, json, os, pathlib, re, subprocess, sys, time, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
SERVICES = ('tidesandcurrents.noaa.gov', 'weather.gov', 'open-meteo.com')
SURE = re.compile(r"^ON LAND|page errors: \[|^MOVED", re.M)  # never caused by a missing answer
TRIES, BUDGET = 3, float(os.environ.get('LIVE_MINUTES', 85)) * 60

def once(args, log):
    """The check itself, with an ear on every page it opens: which services did not answer the app?"""
    import runpy
    from playwright.async_api import Browser, BrowserContext, Route
    lost, staged = [], set()
    def keep(): pathlib.Path(log).write_text(json.dumps(lost))
    def listen(pg):
        ours = lambda u: any(s in u.split('/')[2] for s in SERVICES) if u.startswith('http') else False
        def failed(r):
            if ours(r.url) and r.url not in staged and 'ABORTED' not in (r.failure or ''): lost.append([time.time(), r.failure or 'failed', r.url.split('?')[0].split('/')[2]]); keep()
        async def empty(r):  # when it is busy NOAA now and then answers with an empty list
            try: t = await r.text()
            except Exception: return
            if re.search(r'"(cp|predictions)"\s*:\s*\[\s*\]', t[:400]): lost.append([time.time(), 'an empty answer', r.url.split('/')[2]]); keep()
        tasks = set()
        def answered(r):
            if not ours(r.url) or r.url in staged: return
            if r.status >= 500 or r.status == 429: lost.append([time.time(), f'HTTP {r.status}', r.url.split('/')[2]]); keep()
            elif 'datagetter' in r.url: t = asyncio.ensure_future(empty(r)); tasks.add(t); t.add_done_callback(tasks.discard)
        pg.on('requestfailed', failed); pg.on('response', answered); return pg
    def wrap(cls, name, after):
        old = getattr(cls, name)
        async def new(self, *a, **k): return after(self, await old(self, *a, **k))
        setattr(cls, name, new)
    for cls in (Browser, BrowserContext): wrap(cls, 'new_page', lambda self, pg: listen(pg))
    for name in ('abort', 'fulfill'):  # a failure that the check stages itself is no outage
        old = getattr(Route, name)
        def make(old):
            async def new(self, *a, **k): staged.add(self.request.url); return await old(self, *a, **k)
            return new
        setattr(Route, name, make(old))
    keep(); sys.path.insert(0, str(HERE)); sys.argv = args; runpy.run_path(str(HERE / (args[0] + '.py')), run_name='__main__')

def steady(minutes):
    """Waits until NOAA answers six times in a row, 10 seconds apart."""
    q = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?units=english&time_zone=gmt&format=json&'
    good, end = 0, time.time() + minutes * 60
    while good < 6 and time.time() < end:
        try:
            for x in ('product=currents_predictions&station=NYH1920&bin=1&date=today&interval=MAX_SLACK', 'product=predictions&station=8518750&date=today&datum=MLLW&interval=hilo'):
                with urllib.request.urlopen(q + x, timeout=20) as r: r.read()
            good += 1
        except Exception: good = 0
        time.sleep(10)
    return good >= 6

def main(args):
    name, start, log = ' '.join(args), time.time(), '/tmp/live_lost.json'
    for k in range(1, TRIES + 1):
        t0 = time.time(); out = []
        p = subprocess.Popen([sys.executable, '-u', __file__, '--once', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', env={**os.environ, 'LIVE_LOG': log})
        for line in p.stdout: print(line, end='', flush=True); out.append(line)
        code = p.wait(); took = time.time() - t0
        try: lost = json.loads(pathlib.Path(log).read_text())
        except Exception: lost = []
        if code == 0: print(f'LIVE CHECK {name}: passed' + (f' at try {k}' if k > 1 else '')); return 0
        if not lost or SURE.search(''.join(out)): print(f'LIVE CHECK {name}: FAILED. {"The data services answered every request." if not lost else "No missing answer can cause this."}'); return 1
        kinds = {}
        for _, why, host in lost: kinds[f'{host}: {why}'] = kinds.get(f'{host}: {why}', 0) + 1
        print(f'LIVE CHECK {name}: try {k} says nothing about the app, because {len(lost)} requests got no answer: {kinds}', flush=True)
        if k == TRIES or time.time() - start + took + 600 > BUDGET: break
        print('waiting until NOAA answers steadily:', 'it does' if steady(10) else 'it does not, trying all the same', flush=True)
    found = [x.strip()[:200] for x in out if re.match(r'\s*(FAIL|WRONG|DIFFERS|\d+ problems|standard:|chart:|\w*Error)', x)][:8]
    print(f'::warning title=NOT CHECKED: {name}::A data service did not answer the app, so this check says nothing. It is not a pass: run it again before a merge.')
    if f := os.environ.get('GITHUB_STEP_SUMMARY'): open(f, 'a').write(f'### NOT CHECKED: {name}\n\nThis is not a pass. {len(lost)} requests got no answer in the last try: {kinds}\n\nWhat it saw, which may only be the missing answers:\n\n' + ''.join(f'- {x}\n' for x in found) + '\n')
    d = pathlib.Path(os.environ.get('RUNNER_TEMP', '/tmp')) / 'unchecked'; d.mkdir(exist_ok=True); (d / (re.sub(r'\W+', '-', name) + '.txt')).write_text(name + '\n')
    print(f'LIVE CHECK {name}: NOT CHECKED'); return 0

if __name__ == '__main__':
    if sys.argv[1] == '--once': once(sys.argv[2:], os.environ['LIVE_LOG'])
    else: sys.exit(main(sys.argv[1:]))
