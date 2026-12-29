import json, urllib.request
for i in ('ACT3681', 'ACT3691', 'ACT3696', 'ACT3711', 'ACT3721', 'ACT3726', 'ACT3676', 'ACT3741'):
    for r in ('currentpredictionoffsets', 'bins', 'details'):
        for u in (f'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/{i}_1/{r}.json', f'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/{i}/{r}.json'):
            try: d = json.load(urllib.request.urlopen(u, timeout=30)); print(i, r, json.dumps(d)[:420]); break
            except Exception as e: pass
