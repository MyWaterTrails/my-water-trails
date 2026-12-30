// Which NWS marine zone's forecast a place gets: the nearest over water, up to 5 miles (owner, Dec 30). Usage: node tests/marine_zone_test.mjs
import { readFileSync } from 'node:fs';
import { marineZoneOf } from '../src/water.js';
import { miles } from '../src/util.js';
const FIVE = 5 / miles(1), P = JSON.parse(readFileSync('src/data/places.json', 'utf8')), by = Object.fromEntries(P.map((p) => [p.id, p])); let bad = 0;
const ok = (name, good, got) => { if (!good) bad++; console.log(good ? 'PASS' : 'FAIL', name, good ? '' : JSON.stringify(got)); };
const z = (lat, lon, d = FIVE) => marineZoneOf({ lat, lon }, d);
// the marine zone within 1 nmi of each launch, as NWS named it when places.json was made
const own = P.filter((p) => p.nwsMarineZone && marineZoneOf(p, 0.5)), wrong = own.filter((p) => marineZoneOf(p, FIVE).id !== p.nwsMarineZone);
ok(`${own.length} places in a zone get the zone NWS names`, own.length >= 33 && !wrong.length, wrong.map((p) => p.id));
const away = (id) => { const g = marineZoneOf(by[id], FIVE); return g && [g.id, +miles(g.dist).toFixed(1)]; };
ok('Pier 84: New York Harbor, 3.9 miles by water', String(away('pier-84-kayak-dock')) === 'ANZ338,3.9', away('pier-84-kayak-dock'));
ok('Clason Point: the Sound, not the harbor', away('clason-point-park-boat-launch')?.[0] === 'ANZ335', away('clason-point-park-boat-launch'));
ok('Gerritsen Creek: the ocean side, where its water leads', away('gerritsen-creek-kayak-launch')?.[0] === 'ANZ355', away('gerritsen-creek-kayak-launch'));
ok('Dyckman Street: too far', marineZoneOf(by['dyckman-street-beach'], FIVE) === null && z(40.8697, -73.9322, 15)?.id === 'ANZ338', z(40.8697, -73.9322, 15));
ok('Shoelace Park, the Bronx River: too far', marineZoneOf(by['shoelace-park-boat-launch'], FIVE) === null);
ok('Fort Pond Bay and Lake Montauk: the Sound, not the harbor', z(41.0505, -71.962)?.id === 'ANZ332' && z(41.066, -71.92)?.id === 'ANZ332', z(41.0505, -71.962));
ok('Ditch Plains: the ocean south of Montauk', z(41.035, -71.917)?.id === 'ANZ350', z(41.035, -71.917));
ok('the Central Park Reservoir: none', z(40.7857, -73.9625) === null, z(40.7857, -73.9625));
ok('outside the water map: not known here, so NWS is asked', z(39.36, -74.4) === undefined, z(39.36, -74.4));
process.exit(bad ? 1 : 0);
