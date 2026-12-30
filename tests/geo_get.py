"""Shared by the look-only checks of stations and forecasts."""
import json, time, urllib.request
H = {'User-Agent': 'MyWaterTrails tests', 'Accept': 'application/geo+json, application/json'}
def get(u, n=4):
    for i in range(n):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40))
        except Exception as e:
            err = str(e); time.sleep(2 + 3 * i)
    return {'err': err}
def places():
    P = [(p['id'], p['name'], p['lat'], p['lon']) for p in json.load(open('src/data/places.json'))]
    X = [('Fort Pond Bay', 41.0505, -71.962), ('Off Gin Beach (north shore)', 41.085, -71.905), ('Lake Montauk', 41.066, -71.920), ('Lake Montauk south', 41.055, -71.915), ('Napeague Bay', 41.030, -72.040), ('Off Montauk Point', 41.075, -71.850), ('Ditch Plains (ocean)', 41.035, -71.917), ('Off Montauk village (ocean)', 41.020, -71.950), ('Napeague (ocean)', 40.985, -72.060), ('Block Island Sound', 41.140, -71.800),
         ('Three Mile Harbor', 41.020, -72.185), ('Shinnecock (ocean)', 40.82, -72.48), ('Great South Bay', 40.665, -73.25), ('Fire Island Inlet', 40.628, -73.30), ('Jones Inlet', 40.59, -73.575), ('Off Long Beach (ocean)', 40.565, -73.65), ('Off Rockaway Beach (ocean)', 40.57, -73.82), ('Jamaica Bay middle', 40.615, -73.84), ('Port Washington', 40.835, -73.71), ('Oyster Bay', 40.89, -73.52), ('Stamford', 41.02, -73.54), ('Hempstead Bay', 40.61, -73.58), ('Sandy Hook Bay', 40.44, -74.05)]
    P += [('x' + str(i), *x) for i, x in enumerate(X)]
    return P
