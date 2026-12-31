"""Look only: NOAA's own Slack, Max, high and low tide times for a pair of stations, as NOAA sends them. python overnight_events.py"""
import json, time, urllib.request
B = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?units=english&time_zone=lst_ldt&format=json'
def get(q):
    for i in range(12):
        try:
            d = json.load(urllib.request.urlopen(B + q, timeout=30))
            if 'error' not in d: return d
        except Exception as e: print('  again', e)
        time.sleep(10)
    return {}
for a, b in (('20261230', '20270104'),):
    for bin in ('', '&bin=13'):
        d = get(f'&product=currents_predictions&interval=MAX_SLACK&station=NYH1920&begin_date={a}&end_date={b}{bin}'); print('CUR', bin, json.dumps(d.get('current_predictions', {}).get('cp', []))[:9000])
    d = get(f'&product=predictions&datum=MLLW&interval=hilo&station=8517847&begin_date={a}&end_date={b}'); print('TIDE', json.dumps(d.get('predictions', [])))
