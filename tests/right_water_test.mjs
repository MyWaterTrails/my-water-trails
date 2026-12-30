// Which water a tide station or a wave forecast speaks for: the same rule for New York, Long Island and Montauk (Dec 30). NOAA's own list of tide stations, Dec 30.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cellFor, cellNear, nearestByWater, overWater } from '../src/water.js';
import { inArea, tideHilo, tideSeries, waterTemp } from '../src/data/noaa.js';
import { ft1, nm } from '../src/util.js';
const json = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url))), PLACES = json('../src/data/places.json'), TIDE = json('fixtures/tide-stations.json').filter(inArea);
const LIMIT = +/const TIDE_NM = (\d+)/.exec(readFileSync(new URL('../src/store.js', import.meta.url), 'utf8'))[1], CELL = +/const CELL_NM = (\d+)/.exec(readFileSync(new URL('../src/data/waves.js', import.meta.url), 'utf8'))[1];
let n = 0; const ok = async (name, f) => { await f(); n++; console.log('PASS ' + name); }, at = (lat, lon) => ({ lat, lon }), tide = (p) => nearestByWater(TIDE, p, LIMIT)?.s.name ?? null, place = (id) => PLACES.find((p) => p.id === id);

await ok('every launch and Shore Stop has a tide station its own water leads to, but Shoelace Park, where the Bronx River has no tide', () => { for (const p of PLACES.filter((x) => x.id !== 'shoelace-park-boat-launch')) { const t = nearestByWater(TIDE, p, LIMIT); assert.ok(t, p.name); assert.ok(t.d >= nm(p, t.s) - 1e-9 && t.d <= LIMIT, p.name); } });
await ok('the nine that had one across land have the right one, or none', () => {
  for (const [id, name] of [['shoelace-park-boat-launch', null], ['bayswater-park-kayak-launch', 'Motts Basin'], ['swindler-cove-park-boat-landing', 'Spuyten Duyvil Creek ent., N.Y.'], ['west-202nd-st-kayak-launch', 'Spuyten Duyvil Creek ent., N.Y.'],
    ['gerritsen-creek-kayak-launch', 'Plumb Beach Channel'], ['plank-road-landing', 'Hunters Point, Newtown Creek'], ['rock-dock-landing', 'Harlem River, Randalls Island'], ['plumb-beach-kayak-launch', 'Kingsborough, Sheepshead Bay'], ['anable-basin-kayak-dock', 'East 41st Street, New York City']]) assert.equal(tide(place(id)), name, id);
});
await ok('Montauk: the bay side and Lake Montauk have their own tide, the ocean side none, and no name or place is written into the rule', () => {
  assert.equal(tide(at(41.0505, -71.962)), 'Montauk, Fort Pond Bay'); assert.match(tide(at(41.066, -71.920)), /Montauk/); assert.match(tide(at(41.10, -71.90)), /Montauk/);
  for (const [lat, lon] of [[41.015, -71.95], [41.071, -71.834], [41.0813, -71.8433]]) assert.equal(tide(at(lat, lon)), null, "the three spots: south of Montauk, 1.2 miles east and 1 mile northeast of the Point");
  assert.equal(tide(at(41.035, -71.917)), null, 'Ditch Plains'); assert.equal(tide(at(41.020, -71.950)), null, 'off the village'); assert.equal(tide(at(40.82, -72.48)), null, 'halfway');
  assert.doesNotMatch(readFileSync(new URL('../src/water.js', import.meta.url), 'utf8'), /Montauk/);
});
await ok('the ocean off Rockaway and Long Beach never has a bay station', () => { assert.equal(tide(at(40.57, -73.82)), null); assert.match(tide(at(40.58, -73.77)), /East Rockaway Inlet/); assert.match(tide(at(40.565, -73.65)), /Jones Inlet/); });
await ok('the picture of the water reaches from the Arthur Kill to Block Island Sound', () => { assert.equal(overWater(at(41.035, -71.917), 5)(at(41.066, -71.920)), null, 'the ocean and Lake Montauk'); assert.ok(overWater(at(41.066, -71.920), 5)(at(41.085, -71.905)) < 3, 'out of the lake by its inlet'); });
await ok('a wave forecast from off Coney Island or Rockaway is not for the East River, Flushing Bay or Newtown Creek', () => {
  for (const id of ['halletts-cove-beach', 'anable-basin-kayak-dock', 'newtown-creek-nature-walk', '59th-st-boat-ramp', 'pier-4-beach']) assert.equal(cellFor(place(id), at(40.583, -74.0), CELL), false, id);
  assert.equal(cellFor(place('flushing-bay-boat-ramp'), at(40.583, -73.833), CELL), false); assert.equal(cellFor(place('kaiser-park'), at(40.583, -74.0), CELL), true); assert.equal(cellFor(at(41.030, -72.040), at(41.0, -72.0), CELL), false, 'Napeague Bay and the ocean behind the beach');
  assert.equal(cellFor(at(41.05, -71.96), at(40.668, -74.04), CELL), false, 'Montauk and Upper New York Bay');
});
await ok('only forecast cells that can count are asked for, never all 24 around a place, and none where no water leads to one', () => {
  const asked = (p) => { let n = 0; for (let x = -2; x <= 2; x++) for (let y = -2; y <= 2; y++) if ((x || y) && cellFor(p, cellNear(p, x, y), CELL)) n++; return n; };
  assert.ok(asked(at(40.804, -73.864)) <= 8, 'Bronx River'); assert.equal(asked(place('shoelace-park-boat-launch')), 0);
  const step = nm(at(40.7, -74), cellNear(at(40.7, -74), 0, 1)); assert.ok(step > 1.3 && step < 1.33, String(step));
});
await ok('an empty value from NOAA is missing, never zero', async () => {
  const t = new Date(Date.now() - 6e5).toISOString().slice(0, 16).replace('T', ' '); let v = '';
  globalThis.fetch = async (u) => new Response(JSON.stringify(/water_temperature/.test(u) ? { metadata: { name: 'X' }, data: [{ t, v }] } : { predictions: [{ t, v, type: 'H' }, { t: t.replace(/..$/, '59'), v: '0.000', type: 'L' }] }), { headers: { 'content-type': 'application/json' } });
  assert.equal(await waterTemp(['1']), null); assert.deepEqual((await tideHilo('1')).map((x) => x.v), [0]); assert.deepEqual((await tideSeries('1', Date.now())).map((x) => x.v), [0], 'a real zero stays');
  v = '44.1'; assert.equal((await waterTemp(['1'])).f, 44.1);
});
await ok('a tide a hair under the datum reads 0.0, not -0.0', () => { assert.equal(ft1(-0.02), '0.0'); assert.equal(ft1(-0.06), '-0.1'); assert.equal(ft1(4.04), '4.0'); });
await ok('asking again costs nothing, and the first time a few hundredths of a second', () => { const t = performance.now(); for (const p of PLACES) nearestByWater(TIDE, p, LIMIT); assert.ok((performance.now() - t) / PLACES.length < 60); const u = performance.now(); for (let i = 0; i < 50; i++) nearestByWater(TIDE, PLACES[79], LIMIT); assert.ok((performance.now() - u) / 50 < 5); });
console.log(n + ' passed');
