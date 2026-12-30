// Which NOAA station gives the readings for a place: the nearest one on the same water (MWT-042). The list of stations is NOAA's own, Dec 29.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { overWater, sameWater } from '../src/water.js';
import { keepApart } from '../src/data/noaa.js';
import { spotOf } from '../src/data/arrowSpots.js';
import { nm } from '../src/util.js';
const json = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url)));
const PLACES = json('../src/data/places.json'), ALL = json('fixtures/current-stations.json'), KEPT = keepApart(ALL);
const ok = (name, f) => { f(); console.log('PASS ' + name); }, first = (p) => sameWater(KEPT, p)[0]?.s.name || null, at = (lat, lon) => ({ lat, lon }), st = (n) => { const s = KEPT.find((x) => x.name.startsWith(n)); assert.ok(s, n); return s; };

ok('of NOAA\'s 143 stations here 140 are kept: only three close copies are left out', () => {
  assert.equal(ALL.length, 143); const out = ALL.filter((s) => !KEPT.includes(s)).map((s) => s.name);
  assert.deepEqual(out.sort(), ['Roosevelt Is., west of, off 63rd Street', 'Throgs Neck, 0.2 mile S of (Willets Point)', 'Throgs Neck, 0.4 mile south of']);
});
ok('the stations that were hidden are back', () => { for (const n of ['Roosevelt Island, east of, off 36th', 'Harlem River, south end', 'Henry Hudson Bridge', 'Bayonne Bridge', 'Newark Bay Entrance', 'Madison Ave. Bridge', 'Manhattan, off 31st', 'Old Field Point, 1 mile']) st(n); });
ok('over the Harlem River the readings come from the Harlem River, not from the Hudson', () => {
  for (const n of ['Broadway Bridge', 'West 207th Street Bridge', 'High Bridge', 'Macombs Dam Bridge', 'Madison Ave. Bridge', 'Willis Ave. Bridge', 'Harlem River, south end']) { const [lon, lat] = spotOf(st(n)); assert.equal(first(at(lat, lon)), st(n).name); }
  const w = (id) => first(PLACES.find((p) => p.id === id));
  assert.equal(w('west-202nd-st-kayak-launch'), 'West 207th Street Bridge'); assert.match(w('muscota-marsh-dock'), /^Henry Hudson Bridge/); assert.equal(w('swindler-cove-park-boat-landing'), 'West 207th Street Bridge'); assert.equal(w('rock-dock-landing'), 'Harlem River, south end');
});
ok('over every station the sheet reads that very station, as its arrow does', () => { const bad = KEPT.filter((s) => { const [lon, lat] = spotOf(s); return first(at(lat, lon)) !== s.name; }).map((s) => s.name + ' reads ' + first(at(spotOf(s)[1], spotOf(s)[0]))); assert.deepEqual(bad, []); });
ok('a narrow strip of land is never crossed', () => {
  assert.equal(overWater(at(40.5790, -73.8160), 2.5)(at(40.5905, -73.8206)), null, 'the ocean off Rockaway Beach and Jamaica Bay');
  assert.equal(overWater(at(40.8290, -73.9340), 1.5)(at(40.8330, -73.9520)), null, 'the Harlem River and the Hudson');
  const chan = overWater(at(40.7625, -73.9460), 2.5)(at(40.7667, -73.9497)); assert.ok(chan > 2 * nm(at(40.7625, -73.9460), at(40.7667, -73.9497)), 'round Roosevelt Island, not over it');
});
ok('the Beach Channel arrow stands in Jamaica Bay, and the ocean off Rockaway Beach reads no bay station', () => { const b = st('Beach Channel'), [lon, lat] = spotOf(b); assert.ok(lat > 40.588); assert.equal(first(at(lat, lon)), b.name); assert.notEqual(first(at(40.5790, -73.8160)), b.name); });
ok('where NOAA lists the nearest station as weak and variable, a farther one never stands in for it', () => { for (const id of ['hunts-point-riverside-park', 'flushing-bay-boat-ramp']) { const p = PLACES.find((x) => x.id === id); assert.ok(p, id); assert.equal(sameWater(KEPT, p)[0].s.type, 'W', id); } });
ok('every launch and Shore Stop reads the nearest station its own water leads to, or none', () => {
  let none = 0;
  for (const p of PLACES) { const l = sameWater(KEPT, p); if (!l.length) { none++; continue; } const to = overWater(p, 2.5); assert.ok(to(at(spotOf(l[0].s)[1], spotOf(l[0].s)[0])) !== null); assert.ok(l.every((x) => x.d >= l[0].d && nm(p, x.s) <= 1.5), p.name); }
  assert.equal(none, 9);
});
ok('well inland, or outside the area the picture covers, the straight line counts', () => { assert.equal(overWater(at(40.7000, -73.8500), 9)(at(40.7060, -73.9977)), nm(at(40.7000, -73.8500), at(40.7060, -73.9977))); assert.ok(overWater(at(40.97, -73.2), 2)(at(40.97, -73.21)) < 1); });
ok('it takes a few thousandths of a second', () => { const t = performance.now(); for (const p of PLACES) sameWater(KEPT, p); assert.ok((performance.now() - t) / PLACES.length < 25); });
