"""Look only: does NOAA's data service answer, and how. Usage: noaa_up.py <minutes>"""
import sys, time, urllib.request, urllib.error, datetime as dt
U = 'https://api.tidesandcurrents.noaa.gov/'
Q = {'tide': U + 'api/prod/datagetter?product=predictions&station=8518750&date=today&datum=MLLW&interval=hilo&units=english&time_zone=gmt&format=json', 'current': U + 'api/prod/datagetter?product=currents_predictions&station=NYH1920&date=today&interval=MAX_SLACK&units=english&time_zone=gmt&format=json&bin=13', 'stations': U + 'mdapi/prod/webapi/stations/8518750.json'}
end = time.time() + 60 * float(sys.argv[1]); good = 0
while time.time() < end and good < 3:
    out = []
    for k, u in Q.items():
        t = time.time()
        try: r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'MyWaterTrails tests', 'Origin': 'https://example.org'}), timeout=25); b = r.read(); out.append(f'{k} {r.status} {len(b)} bytes, {time.time() - t:.1f} s, cors {r.headers.get("access-control-allow-origin")}')
        except urllib.error.HTTPError as e: out.append(f'{k} HTTP {e.code} {e.read()[:80]}')
        except Exception as e: out.append(f'{k} {type(e).__name__} {str(e)[:80]} after {time.time() - t:.1f} s')
    ok = all(' 200 ' in x and 'cors None' not in x for x in out); good = good + 1 if ok else 0
    print(dt.datetime.now(dt.timezone.utc).strftime('%H:%M:%S'), 'UP' if ok else 'DOWN', ' | '.join(out), flush=True); time.sleep(20)
