"""Does NOAA always give the same reply to the same question? Asks for the Slack and Max times of a few stations again and again,
with the two lengths the app and tests/day_arrows.py use, and lists every different reply. Added Dec 27, after Macombs Dam Bridge
had times about three hours apart in two replies for the same day.
Usage: python3 tests/noaa_replies.py [rounds]   (needs network)"""
import collections, concurrent.futures, datetime as dt, json, sys, time, urllib.parse, urllib.request
from station_check import API

STATIONS = ('ACT3491', 'ACT3496', 'ACT3656', 'ACT3406'); ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 15
TODAY = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)

def ask(st, day, hours):
    q = {'product': 'currents_predictions', 'station': st, 'begin_date': (TODAY + dt.timedelta(days=day - 1)).strftime('%Y%m%d'), 'range': hours, 'units': 'english', 'time_zone': 'gmt', 'format': 'json', 'interval': 'MAX_SLACK'}
    try:
        with urllib.request.urlopen(API + urllib.parse.urlencode(q), timeout=30) as r: body, head = json.load(r), {k.lower(): v for k, v in r.headers.items()}
    except Exception as e: return 'failed: ' + type(e).__name__, None, {}
    cp = (body.get('current_predictions') or {}).get('cp')
    if not isinstance(cp, list): return 'no list: ' + json.dumps(body)[:120], None, head
    return tuple((e['Time'], e['Type'], e['Velocity_Major'], e.get('meanFloodDir'), e.get('meanEbbDir')) for e in cp), cp, head

def main():
    odd = 0
    for st in STATIONS:
        for day in (0, 12, 45):
            seen = collections.defaultdict(collections.Counter); heads = {}
            with concurrent.futures.ThreadPoolExecutor(4) as ex:
                for hours, (r, _, h) in ex.map(lambda k: (k[1], ask(st, day, k[1])), [(i, x) for i in range(ROUNDS) for x in (192, 96)]):
                    first = r if isinstance(r, str) else r[:12]; seen[first][hours] += 1; heads.setdefault(first, h)
            good = [k for k in seen if not isinstance(k, str)]; odd += len(good) > 1
            print(f'{st}, {day} days ahead: {len(good)} different repl{"y" if len(good) == 1 else "ies"}, {sum(sum(c.values()) for k, c in seen.items() if isinstance(k, str))} without a list')
            if len(seen) > 1:
                for k, c in seen.items():
                    print('   ', dict(c), k if isinstance(k, str) else ' '.join(f'{t[5:]} {ty} {v}' for t, ty, v, _, _ in k[:8])); print('      headers:', {a: b for a, b in heads[k].items() if a in ('server', 'date', 'age', 'via', 'x-cache', 'cache-control', 'last-modified', 'expires')})
            time.sleep(1)
    print(f'{odd} questions had more than one answer')

if __name__ == '__main__': main()
