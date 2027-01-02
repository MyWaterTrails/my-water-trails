// Where the waves measured at the harbor entrance are shown: only on the ocean, or on water that opens straight onto it (owner, Jan 1,
// 2027). The stations are NOAA's own lists. Usage: node tests/ocean_waters_test.mjs [list]
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { nameAt, oceanside } from '../src/water.js';
import { OPEN_TO_OCEAN } from '../src/data/oceanWaters.js';
import { spotOf } from '../src/data/arrowSpots.js';
import { oceanWaters, OPENING } from './ocean_waters.mjs';
const json = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url))), PLACES = json('../src/data/places.json'), EAST = json('fixtures/east-end-stations.json');
const STATIONS = [...new Map([...json('fixtures/current-stations.json'), ...json('fixtures/tide-stations.json'), ...Object.values(EAST).flat()].map((s) => [s.id, s])).values()];
const ok = (name, f) => { f(); console.log('PASS ' + name); }, at = (lat, lon) => ({ lat, lon }), by = Object.fromEntries(STATIONS.map((s) => [s.id, s]));
const waterOf = (s) => { const [lon, lat] = spotOf(s); return nameAt(at(lat, lon)); };

ok('the list is what the maps in the app give, with room between a real opening and a thin beach', () => {
  const { wide, bodies } = oceanWaters(), open = wide.filter(([, n]) => n >= OPENING), thin = wide.filter(([, n]) => n < OPENING);
  assert.deepEqual(OPEN_TO_OCEAN, open.map(([n]) => n)); assert.ok(Math.min(...open.map(([, n]) => n)) >= 2 * Math.max(...thin.map(([, n]) => n)), JSON.stringify(wide)); assert.ok(bodies[0] > 1000 && bodies[1] < 1000, String(bodies));
});
ok(`of the ${PLACES.length} launches and landings, these 7 and no other`, () => assert.deepEqual(PLACES.filter(oceanside).map((p) => p.name).sort(),
  ['Fort Wadsworth Beach', 'Kaiser Park', 'Midland Beach kayak launch', 'Plumb Beach kayak launch', 'Riis Landing beach', 'Rockaway Point kayak launch', 'South Beach kayak launch']));
ok('stations on the ocean side', () => assert.deepEqual(['NYH1901', 'NYH1903', 'NYH1905', 'ACT3571', 'ACT3556', 'ACT3541', '8517741', '8516881'].filter((id) => !by[id] || !oceanside(by[id])), []));
ok('not Brooklyn Bridge, nor any station on a river, in the Upper Bay, the Narrows, Jamaica Bay or the Sound', () => {
  assert.equal(oceanside(by.NYH1920), false);
  const inner = /River|Upper Bay|The Narrows|Kill|Jamaica Bay|Newark Bay|Sound|Tappan Zee|Haverstraw|Raritan|Sandy Hook Bay|Great South Bay|Peconic|Huntington|Buttermilk|Hell Gate/, is = STATIONS.filter((s) => inner.test(waterOf(s) || ''));
  assert.ok(is.length > 100, String(is.length)); assert.deepEqual(is.filter(oceanside).map((s) => s.name), []);
});
ok('a station stands where its arrow does: NOAA\'s rounded position for the Beach Channel bridge is on the ocean side of the Rockaways', () => { assert.equal(oceanside(at(by.ACT3596.lat, by.ACT3596.lon)), true); assert.equal(oceanside(by.ACT3596), false); });
ok('each side of the Rockaways has its own water', () => { assert.equal(oceanside(at(40.5720, -73.8160)), true); assert.equal(oceanside(at(40.5905, -73.8206)), false); });
ok('out to Montauk: the ocean off Shinnecock, and not Montauk\'s harbor or the Sound. South of Montauk NOAA gives the water no name, so it is not known', () => {
  assert.equal(oceanside(at(40.8300, -72.4000)), true); assert.ok(!nameAt(at(41.0350, -71.9170)), 'Ditch Plains');
  for (const [lat, lon] of [[41.0350, -71.9170], [41.0650, -71.9300], [41.0505, -71.9620], [41.0900, -71.9300]]) assert.equal(oceanside(at(lat, lon)), false, `${lat}, ${lon}`);
});
ok('a cove off the Sound that carries the ocean\'s name on the picture is not the ocean', () => { for (const [lat, lon] of [[40.8870, -73.4225], [40.8880, -73.3710]]) { assert.equal(nameAt(at(lat, lon)), 'Atlantic Ocean', `${lat}, ${lon}`); assert.equal(oceanside(at(lat, lon)), false, `${lat}, ${lon}`); } });
ok('not known, so not shown: off the picture, well inland, on a lake', () => { for (const [lat, lon] of [[39.36, -74.40], [41.73, -73.945], [40.659, -73.968], [40.7857, -73.9625]]) assert.equal(oceanside(at(lat, lon)), false, `${lat}, ${lon}`); });
ok('it takes a few thousandths of a second', () => { const t = performance.now(); for (const s of STATIONS) oceanside(s); assert.ok((performance.now() - t) / STATIONS.length < 5, String((performance.now() - t) / STATIONS.length)); });
if (process.argv[2] === 'list') for (const s of STATIONS.filter(oceanside)) console.log(s.id, s.name, '|', waterOf(s));
