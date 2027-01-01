// The name of the water at a place: NOAA's own, for the water at that very point, never the nearest label across land (data/waterNames.js, tests/water_names.py).
// On Dec 31 the sheet said "Brooks Lake" at Bayonne Bridge. The list of stations is NOAA's own, Dec 29. Usage: node tests/water_names_test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { nameAt, overWater } from '../src/water.js';
import { NAMES } from '../src/data/waterNames.js';
import { spotOf } from '../src/data/arrowSpots.js';
const json = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url))), PLACES = json('../src/data/places.json'), ALL = json('fixtures/current-stations.json');
const ok = (name, f) => { f(); console.log('PASS ' + name); }, at = (lat, lon) => ({ lat, lon });
const is = (rows) => { const bad = rows.map(([what, lat, lon, want]) => [what, want, nameAt(at(lat, lon))]).filter(([, want, got]) => want !== got); assert.deepEqual(bad, []); };

ok('Bayonne Bridge is the Kill Van Kull, not a lake a mile and a half away on land', () => is([['Bayonne Bridge', 40.6417, -74.1433, 'Kill Van Kull']]));
ok('each side of a narrow piece of land has its own water', () => is([
  ['Spuyten Duyvil, Hudson side', 40.8800, -73.9290, 'Hudson River'], ['High Bridge', 40.8417, -73.9308, 'Harlem River'], ['the Hudson across Manhattan from it', 40.8417, -73.9530, 'Hudson River'],
  ['off Rockaway Beach', 40.5720, -73.8160, 'Atlantic Ocean'], ['Beach Channel bridge', 40.5905, -73.8206, 'Jamaica Bay'], ['Elizabethport', 40.6467, -74.1850, 'Arthur Kill'], ['Tottenville', 40.5133, -74.2550, 'Arthur Kill'], ['Tufts Point', 40.5567, -74.2233, 'Arthur Kill'], ['Newark Bay north of Bayonne Bridge', 40.6750, -74.1350, 'Newark Bay']]));
ok('from north to south and back: the Hudson, the harbor, the Sound and Montauk', () => is([
  ['Bear Mountain', 41.3200, -73.9840, 'Hudson River'], ['Haverstraw', 41.1976, -73.9300, 'Haverstraw Bay'], ['Tarrytown', 41.0780, -73.8800, 'Tappan Zee'], ['Yonkers', 40.9450, -73.9080, 'Hudson River'], ['Brooklyn Bridge', 40.7060, -73.9977, 'East River'],
  ['the Statue of Liberty', 40.6900, -74.0300, 'Upper Bay'], ['Red Hook to Governors Island', 40.6850, -74.0130, 'Buttermilk Channel'], ['Verrazzano', 40.6064, -74.0450, 'The Narrows'], ['off Coney Island', 40.5500, -74.0000, 'Lower Bay'], ['Jamaica Bay', 40.6170, -73.8350, 'Jamaica Bay'],
  ['City Island', 40.8400, -73.7700, 'Long Island Sound'], ['Lake Montauk, the harbor that opens to the Sound', 41.0650, -71.9300, 'Lake Montauk'], ['the Sound side of Montauk', 41.0900, -71.9300, 'Block Island Sound'], ['the ocean south of Montauk, which NOAA leaves without a name', 41.0000, -71.9000, '']]));
ok('every NOAA current station from the Hudson to Montauk lies in water that has a name', () => { const none = ALL.filter((s) => { const [lon, lat] = spotOf(s); return !nameAt(at(lat, lon)); }).map((s) => s.name); assert.deepEqual(none, []); });
ok('a station that NOAA calls after a water is in that water', () => {
  const W = ['Hudson River', 'East River', 'Harlem River', 'Newark Bay', 'Kill Van Kull', 'Arthur Kill', 'Newtown Creek', 'Jamaica Bay', 'Hackensack River', 'Passaic River', 'Raritan River', 'Bronx River', 'Eastchester Bay', 'The Narrows', 'Hell Gate', 'Gowanus Bay', 'Little Neck Bay', 'Manhasset Bay', 'Hempstead Harbor'];
  const off = ['Newtown Creek']; // NOAA puts this one in the East River, off the creek's mouth
  const bad = ALL.filter((s) => !off.includes(s.name)).map((s) => { const [lon, lat] = spotOf(s), w = W.find((x) => s.name.replace(/ entrance/i, '').includes(x)); return w && !/entrance|off |mouth/i.test(s.name) ? [s.name, w, nameAt(at(lat, lon))] : null; }).filter((x) => x && x[1] !== x[2]); assert.deepEqual(bad, []);
});
ok('no tidal water is called after a lake or a pond on land', () => { const still = NAMES.filter((n) => /\b(lake|ponds?|reservoir)\b/i.test(n)); console.log('  tidal waters that NOAA itself calls so:', still.join(', ')); assert.ok(!still.includes('Brooks Lake')); });
ok('off the picture and well inland there is none', () => { assert.equal(nameAt(at(40.6590, -73.9680)), null, 'Prospect Park Lake'); assert.equal(nameAt(at(41.7300, -73.9450)), null, 'the Hudson at Poughkeepsie, north of the picture'); });
ok('it takes a few thousandths of a second', () => { const t = performance.now(); for (const p of PLACES) nameAt(p); assert.ok((performance.now() - t) / PLACES.length < 5); });
if (process.argv[2] === 'list') for (const s of ALL) { const [lon, lat] = spotOf(s); console.log(s.name, '|', nameAt(at(lat, lon))); }
