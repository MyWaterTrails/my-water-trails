"""Can NOAA's replies for a smaller (subordinate) current station be trusted to agree? NOAA publishes only Slack and Max times for
these stations, but the app also asked for a 6-minute series and used it when one came. Added Dec 27, after Macombs Dam Bridge had
currents about three hours off for one date in one run. Asks for the series of every such station, and compares each one that
comes with the station's own Slack and Max times; asks for those times several times over, to see whether they ever change.
Usage: python3 tests/noaa_replies.py   (needs network)"""
import collections, concurrent.futures, datetime as dt, json, sys, urllib.parse, urllib.request
from station_check import API, between

STATIONS = ('ACT3621', 'ACT3596', 'ACT3956', 'ACT3506', 'ACT3346', 'ACT3296', 'ACT3356', 'ACT3876', 'ACT3861', 'ACT3236', 'ACT3556', 'ACT3301', 'ACT3946', 'ACT3656', 'ACT3601', 'ACT3216', 'ACT3226', 'ACT3496', 'ACT3866', 'ACT3256', 'ACT3261', 'ACT3376', 'ACT3306', 'ACT3971', 'ACT3976', 'ACT3551', 'ACT3491', 'ACT3271', 'ACT3211', 'ACT3676', 'ACT3841', 'ACT3611', 'ACT3386', 'ACT3846', 'ACT3196', 'ACT3201', 'ACT3891', 'ACT3366', 'ACT3671', 'ACT3571', 'ACT3406', 'ACT3906', 'ACT3381', 'ACT3966', 'ACT3646', 'ACT3321', 'ACT3936', 'ACT3911', 'ACT3501', 'ACT3481',)
TODAY = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5); DAYS = (0, 2, 12)
ms = lambda s: int(dt.datetime.fromisoformat(s.replace(' ', 'T') + '+00:00').timestamp() * 1000)
ymd = lambda d: (TODAY + dt.timedelta(days=d)).strftime('%Y%m%d')

def ask(job):
    st, day, hours, interval = job
    q = {'product': 'currents_predictions', 'station': st, 'begin_date': ymd(day), 'range': hours, 'units': 'english', 'time_zone': 'gmt', 'format': 'json', 'interval': interval, 'application': 'MyWaterTrails'}
    for k in range(3):
        try:
            with urllib.request.urlopen(API + urllib.parse.urlencode(q), timeout=30) as r: j = json.load(r); break
        except Exception as e: j = {'error': type(e).__name__}
    cp = (j.get('current_predictions') or {}).get('cp')
    return job, cp if isinstance(cp, list) else None, json.dumps(j)[:110]

def main():
    jobs = [(s, d, h, '6') for s in STATIONS for d in DAYS for h in (60, 62)] + [(s, d - 1, h, 'MAX_SLACK') for s in STATIONS for d in DAYS for h in (96, 192, 97)]
    with concurrent.futures.ThreadPoolExecutor(6) as ex: got = {j: (cp, why) for j, cp, why in ex.map(ask, jobs)}
    kinds, off, moved = collections.Counter(), [], []
    for s in STATIONS:
        for d in DAYS:
            lists = [got[(s, d - 1, h, 'MAX_SLACK')][0] for h in (96, 192, 97)]
            seen = {tuple((e['Time'], e['Type']) for e in l if e['Time'][:10].replace('-', '') < ymd(d + 2)) for l in lists if l}
            if len(seen) > 1: moved.append((s, d, [x[:5] for x in seen]))
            base = next((l for l in lists if l), None)
            if not base: kinds['no Slack and Max times'] += 1; continue
            ev = sorted((ms(e['Time']), e['Type'].lower(), abs(float(e['Velocity_Major'])), e['meanFloodDir'] if e['Type'].lower() == 'flood' else e['meanEbbDir']) for e in base)
            sign = lambda e: abs(float(e['Velocity_Major'])) * (-1 if str(e.get('Type')).lower() == 'ebb' else 1)
            for h in (60, 62):
                cp, why = got[(s, d, h, '6')]
                if not cp: kinds['no series: ' + why] += 1; continue
                step = (ms(cp[1]['Time']) - ms(cp[0]['Time'])) / 60000 if len(cp) > 1 else 0; kinds['a reply every 6 minutes' if step <= 6 else 'Slack and Max times instead of a series'] += 1
                if step > 6: continue
                gaps = []
                for e in cp[::15]:
                    want = between(ev, ms(e['Time']))
                    if want and want != 'slack': gaps.append(abs(abs(float(e['Velocity_Major'])) - want[0]))
                if gaps and max(gaps) > 0.25: off.append(f'{s}, {d} days ahead, length {h}: up to {max(gaps):.2f} kt from its own Slack and Max times; series starts {[(e["Time"][5:], e["Velocity_Major"]) for e in cp[:61:10]]}, times {[(e["Time"][5:], e["Type"], e["Velocity_Major"]) for e in base[3:9]]}')
    for k, v in kinds.most_common(): print(f'KIND {v} x {k}')
    print(f'SERIES that disagree with the station\'s own times: {len(off)}'); print('\n'.join('  OFF ' + x for x in off[:25]))
    print(f'TIMES that changed between requests: {len(moved)}'); print('\n'.join('  MOVED ' + str(x) for x in moved[:15]))

if __name__ == '__main__': main()
