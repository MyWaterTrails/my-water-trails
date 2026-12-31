// Where NOAA gives the Ebb's speed and no direction, the arrow points the reverse of NOAA's own Flood, and only there.
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem: () => null, setItem() {} };
const { currentAt, ebbIsOurs } = await import('../src/data/noaa.js');
const H = 3600e3, t0 = Date.parse('2026-12-29T12:00:00Z');
const day = (fd, ed) => ({ series: [], events: [{ t: t0, v: 0, ty: 'slack' }, { t: t0 + 3 * H, v: -1.4, ty: 'ebb' }, { t: t0 + 6 * H, v: 0, ty: 'slack' }, { t: t0 + 9 * H, v: 1.1, ty: 'flood' }, { t: t0 + 12 * H, v: 0, ty: 'slack' }].map((e) => ({ ...e, fd, ed })) });
const ok = (n, f) => { f(); console.log('ok   ' + n); };
const dobbs = { id: 'ACT3681', type: 'S' }, at = (s, p, h) => currentAt(s, p, t0 + h * H);
for (const none of [NaN, null, undefined]) ok(`Dobbs Ferry shows its Ebb when NOAA sends ${none} as the direction`, () => { const c = at(dobbs, day(10, none), 3); assert.equal(c.type, 'ebb'); assert.equal(c.kt, 1.4); assert.equal(c.dir, 190); assert.equal(c.ownDir, true); });
ok('the same between the published times', () => { const c = at(dobbs, day(10, NaN), 4.5); assert.equal(c.type, 'ebb'); assert.equal(c.dir, 190); assert.ok(c.kt > 0.9 && c.kt < 1.1); });
ok('its Flood stays NOAA\'s own', () => { const c = at(dobbs, day(10, NaN), 9); assert.equal(c.type, 'flood'); assert.equal(c.dir, 10); assert.equal(c.ownDir, undefined); });
ok('a direction from NOAA always wins', () => { const c = at(dobbs, day(10, 200), 3); assert.equal(c.dir, 200); assert.equal(c.ownDir, undefined); });
ok('one rule for every station, no list of names', () => { const c = at({ id: 'ACT9999', type: 'S' }, day(320, NaN), 3); assert.equal(c.dir, 140); assert.equal(c.ownDir, true); });
ok('a missing Flood direction is not filled in', () => assert.equal(at(dobbs, day(NaN, NaN), 9), null));
ok('with neither direction from NOAA the Ebb stays without an arrow', () => assert.equal(at(dobbs, day(NaN, NaN), 3), null));
ok('a missing Flood direction is never made from the Ebb', () => assert.equal(at(dobbs, day(NaN, 190), 9), null));
ok('the Sources line knows when the direction is ours', () => { assert.equal(ebbIsOurs(day(10, NaN).events), true); assert.equal(ebbIsOurs(day(10, 200).events), false); assert.equal(ebbIsOurs(day(NaN, NaN).events), false); assert.equal(ebbIsOurs([]), false); assert.equal(ebbIsOurs(undefined), false); });
