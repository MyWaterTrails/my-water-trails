// Which water a tide station or a wave forecast speaks for: the same rule for New York, Long Island and Montauk (Dec 30). NOAA's own list of tide stations, Dec 30.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cellFor, cellNear, nearestByWater, overWater } from '../src/water.js';
import { inArea, tideHilo, tideSeries, waterStations, waterTemp } from '../src/data/noaa.js';
import { ft1, nm } from '../src/util.js';
import { registerHooks } from 'node:module';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
const { waveGrid } = await import('../src/data/waves.js');
const json = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url))), PLACES = json('../src/data/places.json'), TIDE = json('fixtures/tide-stations.json').filter(inArea);
const LIMIT = +/const TIDE_NM = (\d+)/.exec(readFileSync(new URL('../src/store.js', import.meta.url), 'utf8'))[1], CELL = +/const CELL_NM = (\d+)/.exec(readFileSync(new URL('../src/data/waves.js', import.meta.url), 'utf8'))[1], NWS = [1.37, 1.37], MODEL = [5, 3.8], BAY = [40.5789, -73.8067];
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
await ok('up the Hudson to Newburgh and Beacon: the same 4 nautical miles by water, and none where no station is that near', () => {
  for (const [lat, lon, name] of [[41.08, -73.888, 'Tarrytown'], [41.21, -73.945, 'Haverstraw'], [41.284, -73.95, 'Peekskill'], [41.32, -73.982, 'Peekskill'], [41.473, -73.999, 'Newburgh'], [41.533, -73.991, 'Beacon, Flushkill'],
    [41.146, -73.889, null], [41.385, -73.952, null], [41.235, -73.83, null]]) assert.equal(tide(at(lat, lon)), name, lat + ', ' + lon); // the last three: off Ossining, West Point, and the reservoir behind the Croton dam
});
await ok('the ocean off Rockaway and Long Beach never has a bay station', () => { assert.equal(tide(at(40.57, -73.82)), null); assert.match(tide(at(40.58, -73.77)), /East Rockaway Inlet/); assert.match(tide(at(40.565, -73.65)), /Jones Inlet/); });
await ok('the picture of the water reaches from the Arthur Kill to Block Island Sound', () => { assert.equal(overWater(at(41.035, -71.917), 5)(at(41.066, -71.920)), null, 'the ocean and Lake Montauk'); assert.ok(overWater(at(41.066, -71.920), 5)(at(41.085, -71.905)) < 3, 'out of the lake by its inlet'); });
await ok('a wave forecast from off Coney Island or Rockaway is not for the East River, Flushing Bay or Newtown Creek', () => {
  for (const id of ['halletts-cove-beach', 'anable-basin-kayak-dock', 'newtown-creek-nature-walk', '59th-st-boat-ramp', 'pier-4-beach']) assert.equal(cellFor(place(id), at(40.583, -74.0), CELL, MODEL), false, id);
  assert.equal(cellFor(place('flushing-bay-boat-ramp'), at(40.583, -73.833), CELL, MODEL), false); assert.equal(cellFor(place('kaiser-park'), at(40.583, -74.0), CELL, MODEL), true); assert.equal(cellFor(at(41.030, -72.040), at(41.0, -72.0), CELL, MODEL), false, 'Napeague Bay and the ocean behind the beach');
  assert.equal(cellFor(at(41.05, -71.96), at(40.668, -74.04), CELL, MODEL), false, 'Montauk and Upper New York Bay');
});
await ok('a cell that is mostly about other water never stands for a place, not even the cell the place is in', () => {
  // NWS's own cell for each, its middle as NWS gave it on Dec 30
  const own = (id, lat, lon) => cellFor(place(id), at(lat, lon), CELL, NWS, true);
  assert.equal(own('bay-breeze-park-beach-kayak-launch', 40.5789, -73.8067), false, 'on Jamaica Bay, and the cell is the ocean off Rockaway, 4 ft'); assert.equal(own('bayswater-park-kayak-launch', 40.5971, -73.7737), false);
  assert.equal(cellFor(place('bay-breeze-park-beach-kayak-launch'), at(40.583, -73.833), CELL, MODEL), false); assert.equal(cellFor(at(40.615, -73.84), at(40.583, -73.833), CELL, MODEL), false, 'the middle of Jamaica Bay');
  for (const [id, lat, lon] of [['south-beach-kayak-launch', 40.5877, -74.0683], ['fort-wadsworth-beach', 40.6094, -74.0639], ['bayside-marina-boat-ramp', 40.774, -73.7661], ['pier-26-kayak-dock', 40.7145, -74.013]]) assert.equal(own(id, lat, lon), true, id + ': most of the cell is land, and all its water is the place\'s own');
});
await ok('water whose way is not known has no station and no waves: a lake, a point inland, or off the picture', () => {
  for (const [lat, lon, name] of [[40.6535, -73.969, 'Prospect Park Lake'], [40.7855, -73.9625, 'Central Park Reservoir'], [40.7345, -73.8395, 'Meadow Lake'], [40.8905, -73.8935, 'Van Cortlandt Lake'], [40.7, -73.85, 'Forest Park'], [40.25, -73.95, 'off the picture']]) {
    assert.equal(tide(at(lat, lon)), null, name); assert.equal(overWater(at(lat, lon), 9)(at(40.7006, -74.0142)), null, name); assert.equal(cellFor(at(lat, lon), cellNear(at(lat, lon), 0, 0), CELL, NWS, true), false, name);
  }
  assert.match(tide(at(40.44, -74.05)), /Sandy Hook/, 'Sandy Hook Bay is on the picture');
});
await ok('only forecast cells that can count are asked for, never all 24 around a place, and none where no water leads to one', () => {
  const asked = (p) => { let n = 0; for (let x = -2; x <= 2; x++) for (let y = -2; y <= 2; y++) if ((x || y) && cellFor(p, cellNear(p, x, y), CELL, NWS)) n++; return n; };
  assert.ok(asked(at(40.804, -73.864)) <= 8, 'Bronx River'); assert.equal(asked(place('shoelace-park-boat-launch')), 0);
  const step = nm(at(40.7, -74), cellNear(at(40.7, -74), 0, 1)); assert.ok(step > 1.3 && step < 1.33, String(step));
});
await ok('the ocean\'s waves in NWS\'s own cell are not shown at Bay Breeze Park, on the bay', async () => {
  const old = globalThis.fetch, box = (lat, lon) => ({ coordinates: [[[lon, lat], [lon, lat]]] }); let asked = 0;
  const answer = (ownLat, ownLon) => async (u) => { u = String(u); asked++;
    const j = /\/points\//.test(u) ? { properties: { gridId: 'OKX', gridX: 40, gridY: 27, forecastGridData: 'https://api.weather.gov/gridpoints/OKX/40,27', forecastHourly: 'h' } }
      : { geometry: box(ownLat, ownLon), properties: { updateTime: new Date().toISOString(), waveHeight: { uom: 'wmoUnit:m', values: [1.2, 0.9].map((value, i) => ({ validTime: new Date(Date.now() + i * 36e5).toISOString().slice(0, 13) + ':00:00+00:00/PT1H', value })) } } };
    return new Response(JSON.stringify(j), { headers: { 'content-type': 'application/json' } }); };
  try {
    globalThis.fetch = answer(BAY[0], BAY[1]); assert.equal(await waveGrid(place('bay-breeze-park-beach-kayak-launch')), null);
    globalThis.fetch = answer(40.581, -74.0112); const w = await waveGrid(place('kaiser-park')); assert.equal(w?.at.here, true, 'Kaiser Park keeps its own cell'); assert.equal(w.at.name, 'Lower Bay', 'its own cell is named for its water, not for the launch'); assert.ok(asked < 40);
  } finally { globalThis.fetch = old; }
});
await ok('an empty value from NOAA is missing, never zero', async () => {
  const t = new Date(Date.now() - 6e5).toISOString().slice(0, 16).replace('T', ' '); let v = '';
  globalThis.fetch = async (u) => new Response(JSON.stringify(/water_temperature/.test(u) ? { metadata: { name: 'X' }, data: [{ t, v }] } : { predictions: [{ t, v, type: 'H' }, { t: t.replace(/..$/, '59'), v: '0.000', type: 'L' }] }), { headers: { 'content-type': 'application/json' } });
  assert.equal(await waterTemp('1'), null); assert.deepEqual((await tideHilo('1')).map((x) => x.v), [0]); assert.deepEqual((await tideSeries('1', Date.now())).map((x) => x.v), [0], 'a real zero stays');
  v = '44.1'; assert.equal((await waterTemp('1')).f, 44.1);
});
const BAY_PLACES = PLACES.filter((x) => /^Jamaica Bay/.test(x.waterway)); assert.ok(BAY_PLACES.length >= 15);
const SENSORS = json('fixtures/water-temp-stations.json').map((x) => ({ ...x, lon: x.lng })).filter(inArea), STORE = readFileSync(new URL('../src/store.js', import.meta.url), 'utf8'), NEAR = +/const WATER_NM = (\d+)/.exec(STORE)[1];
const sensor = (p) => nearestByWater(SENSORS, p, NEAR)?.s.name ?? null;
await ok('water temperature: the nearest sensor within 6 nautical miles over the water, one rule for every place, or none', () => {
  assert.equal(NEAR, 6); const n = {}; for (const p of PLACES) { const s = sensor(p); n[s] = (n[s] || 0) + 1; }
  assert.deepEqual(n, { 'The Battery': 28, 'Kings Point': 10, null: 42 });
  for (const p of BAY_PLACES) assert.equal(sensor(p), null, p.name);
  for (const [lat, lon, want] of [[41.05, -71.96, 'Montauk'], [41.035, -71.917, null], [41.071, -71.834, null], [40.47, -74.03, 'Sandy Hook'], [40.63, -73.88, null], [40.57, -73.82, null], [40.82, -72.48, null], [40.6535, -73.969, null]]) assert.equal(sensor(at(lat, lon)), want, lat + ', ' + lon);
  assert.doesNotMatch(STORE, /MONTAUK/, 'no sensor or place is written into the rule');
});
await ok('a late water temperature is not shown, a silent sensor has none, and a failed answer is not taken for either', async () => {
  let age = 0, body; const old = globalThis.fetch, t = () => new Date(Date.now() - age * 36e5).toISOString().slice(0, 16).replace('T', ' ');
  try {
    globalThis.fetch = async () => new Response(JSON.stringify({ data: [{ t: t(), v: '32.0' }] })); age = 5.8; assert.equal((await waterTemp('1')).f, 32); age = 6.2; assert.equal(await waterTemp('1'), null);
    globalThis.fetch = async () => new Response(JSON.stringify({ error: { message: 'No data was found. This product may not be offered at this station at the requested time.' } })); assert.equal(await waterTemp('1'), null);
    globalThis.fetch = async () => new Response('busy', { status: 503 }); await assert.rejects(waterTemp('1')); await assert.rejects(waterStations());
    globalThis.fetch = async () => new Response(JSON.stringify({ stations: [] })); await assert.rejects(waterStations(), undefined, 'an empty list is no answer');
  } finally { globalThis.fetch = old; }
});
await ok('a tide a hair under the datum reads 0.0, not -0.0', () => { assert.equal(ft1(-0.02), '0.0'); assert.equal(ft1(-0.06), '-0.1'); assert.equal(ft1(4.04), '4.0'); });
await ok('asking again costs nothing, and the first time a few hundredths of a second', () => { const t = performance.now(); for (const p of PLACES) nearestByWater(TIDE, p, LIMIT); assert.ok((performance.now() - t) / PLACES.length < 60); const u = performance.now(); for (let i = 0; i < 50; i++) nearestByWater(TIDE, PLACES[79], LIMIT); assert.ok((performance.now() - u) / 50 < 5); });
console.log(n + ' passed');
