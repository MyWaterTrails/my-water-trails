// The place search, the closest launch and the area kept on the phone. The app's own list, no network, no browser.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { searchPlaces, waterways, refOfPlace, refNearYou, refOfStation, nearestStation, areaOf, refOfArea, isPicked, refOfWaterway, refKey, closestLaunch, AREA_NM, spotName, HARBOR, SKIPPED, isChosen } = await import('../src/places.js');
const P = JSON.parse(readFileSync(new URL('../src/data/places.json', import.meta.url), 'utf8')), by = (id) => P.find((p) => p.id === id);
let n = 0; const ok = (what, fn) => { fn(); n++; console.log('PASS', what); };
const names = (q) => searchPlaces(P, q).places.map((p) => p.name), waters = (q) => searchPlaces(P, q).waterways.map((w) => w.name);

ok('with nothing typed, every waterway and every place is there once', () => { assert.equal(waters('').length, 11); assert.equal(new Set(names('')).size, P.length); });
ok('"Hud" finds the Hudson River and its 10 places from north to south', () => { assert.deepEqual(waters('Hud'), ['Hudson River']); const l = searchPlaces(P, 'Hud').places; assert.equal(l.length, 10); assert.ok(l.every((p, i) => !i || p.lat <= l[i - 1].lat)); });
ok('a whole number comes first: "pier 4" is Pier 4 before Pier 40', () => { assert.equal(names('pier 4')[0], 'Pier 4 Beach'); assert.ok(names('pier 4').includes('Pier 40 public access dock')); });
ok('every place is found first by its own name', () => { for (const p of P) assert.equal(names(p.name)[0], p.name); });
ok('Street and St, Avenue and Ave, Fort and Ft find the same places', () => { assert.ok(names('59th street')[0] === '59th St boat ramp'); assert.ok(names('dyckman st')[0].startsWith('Dyckman')); assert.ok(names('manhattan avenue')[0].startsWith('Manhattan Ave')); assert.equal(names('ft totten')[0], 'Fort Totten kayak launch'); });
ok('a borough finds its places, and capitals and apostrophes do not matter', () => { assert.ok(names('staten').length >= 9); assert.equal(names('HALLETT’S')[0], names('halletts')[0]); assert.equal(names('mcneil')[0], 'McNeil Park kayak launch'); });
ok('words from the name and the waterway together find it', () => assert.deepEqual(names('valentino red hook'), ['Valentino Pier beach']));
ok('what is not there finds nothing', () => { for (const q of ['zzz', '350 5th avenue', '!!', '<b>x']) { assert.equal(names(q).length, 0, q); assert.equal(waters(q).length, 0, q); } });

ok('a waterway starts at a real launch on it, and says which', () => { for (const w of waterways(P)) { const r = refOfWaterway(w), l = by(r.id); assert.equal(l.waterway, w.name); assert.equal(l.type, 'launch'); assert.deepEqual([r.lat, r.lon], [l.lat, l.lon]); assert.equal(r.sub, 'Near ' + l.name); assert.equal(spotName(r), l.name); } });
const ST = [{ id: 'A1', name: 'Pier 40, 0.3 mi W of', lat: 40.73, lon: -74.018, type: 'S', bin: 3 }, { id: 'A2', name: 'The Battery', lat: 40.70, lon: -74.02 }, { id: 'A3', name: 'Alpine', lat: 40.95, lon: -73.91 }], YOU = { lat: 40.76903, lon: -73.99054, acc: 40, at: 1 };
ok('the area kept is a station of NOAA, read back as one that is not selected', () => { for (const s of ST) { const r = refOfArea(JSON.parse(JSON.stringify(areaOf(s)))); assert.deepEqual(r, refOfStation(s)); assert.equal(r.kind, 'station'); assert.equal(r.sub, 'Nearest NOAA current station'); assert.ok(!isChosen(r) && !P.some((p) => isPicked(r, p))); assert.deepEqual(Object.keys(areaOf(s)), ['id', 'name', 'lat', 'lon']); } });
ok('the nearest station is the nearest one that has predictions', () => { assert.equal(nearestStation(ST, YOU).id, 'A1'); assert.equal(nearestStation(ST, YOU, (s) => s.id !== 'A1').id, 'A2'); assert.equal(nearestStation(null, YOU), null); assert.equal(nearestStation([], YOU), null); });
ok('your location opens on the station, with no launch, and holds nothing of your position', () => { const r = refNearYou(ST[0], YOU, by('pier-96-kayak-dock')); assert.equal(r.id, 'A1'); assert.ok(!isChosen(r)); assert.ok(r.zoom < 13.6 && r.zoom >= 10.5); assert.doesNotMatch(JSON.stringify(r), /40\.76|73\.99/); assert.equal(refNearYou(ST[0], ST[0], P[0]).zoom, 13.6); });
ok('without NOAA\'s list it opens on the water nearby, and names no launch', () => { const l = by('pier-96-kayak-dock'), r = refNearYou(null, YOU, l); assert.equal(r.name, 'Hudson River'); assert.equal(r.sub, 'Near you'); assert.ok(!isChosen(r) && !P.some((p) => isPicked(r, p))); assert.deepEqual([r.lat, r.lon], [l.lat, l.lon]); });
ok('only a launch or landing the user picked counts as picked', () => { for (const p of P) { assert.ok(isPicked(refOfPlace(p), p)); assert.ok(isChosen(refOfPlace(p))); } for (const r of waterways(P).map(refOfWaterway)) assert.ok(!P.some((p) => isPicked(r, p))); });
ok('Skip opens at a station, which is no launch and counts as no choice', () => { assert.equal(SKIPPED.kind, 'station'); assert.ok(!P.some((p) => isPicked(SKIPPED, p) || p.id === SKIPPED.id)); assert.ok(!isChosen(SKIPPED) && !isChosen(HARBOR) && isChosen(refOfPlace(P[0]))); });
ok('an unknown or broken saved area is refused, and so is a launch saved by an older version', () => { for (const k of [null, undefined, '', 'gone', 'pier-4-beach', 'near:pier-4-beach', 7, {}, [], { id: 'x' }, { id: 'x', name: 'y', lat: '40', lon: -74 }, { id: 'x', name: 'y', lat: 40 }]) assert.equal(refOfArea(k), null); });

ok('the closest launch, never a shore stop', () => { assert.equal(closestLaunch(P, { lat: 40.7690, lon: -73.9905 }).p.id, 'pier-96-kayak-dock'); for (const p of P) { const c = closestLaunch(P, p); assert.equal(c.p.type, 'launch'); if (p.type === 'launch') assert.equal(c.d, 0); } });
ok('15 miles is the edge of the area: White Plains is in reach, Boston and Montauk are not', () => { assert.ok(closestLaunch(P, { lat: 41.03, lon: -73.77 }).d < AREA_NM); assert.ok(closestLaunch(P, { lat: 42.36, lon: -71.06 }).d > AREA_NM); assert.ok(closestLaunch(P, { lat: 41.04, lon: -71.95 }).d > AREA_NM); });
console.log(`${n} passed`);
