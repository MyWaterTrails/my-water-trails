"""Look only: how NOAA answers for water temperature, status and first words, station by station, as a browser and as a plain script ask."""
import json, time, urllib.request, urllib.error
B = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?units=english&time_zone=gmt&format=json&'
def ask(q, ua):
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + q, headers={'User-Agent': ua, 'Origin': 'null'} if ua else {}), timeout=40); s, h, b = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e: s, h, b = e.code, e.headers, e.read()
    except Exception as e: return str(e)
    return s, h.get('access-control-allow-origin'), h.get('server'), h.get('x-cache'), len(b), b[:160].decode('utf8', 'replace').replace('\n', ' ')
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1'
for k in range(3):
    for s in ('8518750', '8516945', '8531680', '8510560', '8467150', '8465705', '8530973'):
        for q in ('product=water_temperature&date=latest&application=MyWaterTrails', 'product=water_temperature&range=8', 'product=water_level&datum=MLLW&date=latest'):
            print('ANSWER', k, time.strftime('%H:%M:%S'), s, q[8:30], ask(q + '&station=' + s, UA if k != 1 else None), flush=True); time.sleep(1)
    time.sleep(30)
