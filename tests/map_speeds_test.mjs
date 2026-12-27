// Current arrows: NOAA's own direction, and which speeds are shown. Sample data, no network, no browser.
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { currentAt, addDirection, currentSeries, mergeSeries, lacksDirection } = await import('../src/data/noaa.js');
const { planSpeeds, reach, badgeAt, badgeGap } = await import('../src/ui/speeds.js');
const { ARROW_PTS, BAR_PTS } = await import('../src/icons.js');
let n = 0; const ok = (what, fn) => { fn(); n++; console.log('PASS', what); };

// ---------- direction ----------
const T0 = Date.parse('2026-12-27T20:00:00Z'), M6 = 6 * 60e3, H = { id: 'NYH1919', type: 'H' }, near = (a, b, e = 0.01) => assert.ok(Math.abs(a - b) < e, `${a} is not ${b}`);
const row = (k, v) => ({ t: T0 + k * M6, v, ty: '', fd: 10, ed: 190 }), series = [row(0, 0.3), row(1, 0.2), row(2, 0.1), row(3, -0.02), row(4, -0.2)];
const gmt = (t) => new Date(t).toISOString().slice(0, 16).replace('T', ' ');
const own = (list) => ({ current_predictions: { cp: list.map(([sp, dir], k) => ({ Time: gmt(T0 + k * M6), Speed: String(sp), Direction: String(dir) })) } });
const real = addDirection(series, own([[0.556, 328], [0.5, 350], [0.44, 10], [0.4, 96], [0.1, 180]]));
const events = [{ t: T0 - 3 * 3600e3, v: 0, ty: 'slack', fd: 10, ed: 190 }, { t: T0 + 3 * M6, v: 0, ty: 'slack', fd: 10, ed: 190 }, { t: T0 + 3 * 3600e3, v: -1, ty: 'ebb', fd: 10, ed: 190 }];
const at = (ser, t) => currentAt(H, { events, series: ser }, t);
ok("speed and direction are NOAA's own, not the average flood line", () => { const c = at(real, T0); near(c.kt, 0.556); near(c.dir, 328); assert.equal(c.type, 'flood'); near(c.axis, 0.3); assert.equal(c.estimated, false); });
ok('between two rows the direction turns the short way, across north', () => { const c = at(addDirection(series, own([[1, 350], [1, 10]])), T0 + M6 / 2); near(Math.min(c.dir, 360 - c.dir), 0, 0.1); });
ok('at a published Slack, water still moving over a quarter knot keeps its arrow', () => { const c = at(real, T0 + 3 * M6); near(c.kt, 0.4); near(c.dir, 96); assert.notEqual(c.type, 'slack'); });
ok('at a published Slack with little movement it says Slack', () => { const c = at(addDirection(series, own([[0.1, 0], [0.1, 0], [0.1, 0], [0.2, 90], [0.2, 90]])), T0 + 3 * M6); assert.equal(c.type, 'slack'); assert.equal(c.kt, 0); });
ok('without NOAA\'s direction the average one is used and marked as an estimate', () => { const c = at(series, T0); near(c.dir, 10); near(c.kt, 0.3); assert.equal(c.estimated, true); });
ok('a station with only Slack and Max keeps its estimate', () => { const c = currentAt({ id: 'ACT1', type: 'S' }, { events, series: [] }, T0 + 2 * 3600e3); assert.equal(c.source, 'table3'); assert.equal(c.dir, 190); });
ok('a bad or empty direction reply changes nothing', () => { assert.deepEqual(addDirection(series, { error: 1 }), series); assert.deepEqual(addDirection(series, own([[1, 'x']])), series); });

ok('at the exact turn the arrow takes the name of what comes next', () => { const s2 = addDirection([row(0, 0.1), row(1, 0), row(2, -0.1)], own([[0.4, 90], [0.4, 96], [0.4, 100]])), ev = [{ t: T0 + M6, v: 0, ty: 'slack', fd: 10, ed: 190 }, { t: T0 + 3 * 3600e3, v: -1, ty: 'ebb', fd: 10, ed: 190 }]; assert.equal(currentAt(H, { events: ev, series: s2 }, T0 + M6).type, 'ebb'); });
ok('at a published Max without NOAA\'s direction, a main station is marked as an estimate', () => { const ev = [{ t: T0, v: 1, ty: 'flood', fd: 10, ed: 190 }]; assert.equal(currentAt(H, { events: ev, series: [] }, T0).estimated, true); });
ok('a later reply without directions never wipes the ones already there', () => { const m = mergeSeries(real, series); near(m[0].dir, 328); near(m[0].sp, 0.556); });

// ---------- NOAA hands the same reply to the next request of that length, whatever kind it asks for ----------
const store = new Map(); globalThis.sessionStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
const kept = new Map(); let calls = 0;
globalThis.fetch = async (u) => {
  calls++; const q = new URL(u).searchParams, k = q.get('station') + q.get('range'); if (!kept.has(k)) kept.set(k, q.get('vel_type') || 'default');
  const cp = series.map((e) => (kept.get(k) === 'speed_dir' ? { Time: gmt(e.t), Speed: '0.5', Direction: 77 } : { Time: gmt(e.t), Velocity_Major: e.v, meanFloodDir: 10, meanEbbDir: 190 }));
  return { ok: true, status: 200, json: async () => ({ current_predictions: { cp } }) };
};
const full = (ser) => ser.length === series.length && ser.every((e) => e.dir === 77 && Number.isFinite(e.v));
{ const a = await currentSeries({ id: 'A', type: 'H', bin: 1 }, T0); ok('a main station gets both its series and NOAA\'s own directions', () => assert.ok(full(a))); }
{ kept.set('B60', 'speed_dir'); kept.set('B61', 'default'); const b = await currentSeries({ id: 'B', type: 'H', bin: 1 }, T0); ok('when someone else\'s request left the other kind behind, it asks another way', () => assert.ok(full(b))); }
{ for (const r of [61, 63, 65]) kept.set('C' + r, 'default'); const c = await currentSeries({ id: 'C', type: 'H', bin: 1 }, T0); ok('with no directions to be had it keeps the series, and knows they are missing', () => { assert.equal(c.length, series.length); assert.ok(lacksDirection({ type: 'H' }, c)); assert.ok(!lacksDirection({ type: 'S' }, c)); }); kept.set('C61', 'speed_dir'); const n0 = calls, d = await currentSeries({ id: 'C', type: 'H', bin: 1 }, T0); ok('and asking again later asks NOAA again, only for the directions', () => { assert.ok(full(d)); assert.equal(calls - n0, 1); }); }

// ---------- which speeds show ----------
const ext = reach(ARROW_PTS, 36, 0), item = (id, x, y, o = {}) => ({ id, model: false, top: false, full: { x, y }, small: { x, y }, ext, w: 54, h: 22, ...o }), view = { l: 0, t: 0, r: 393, b: 600 };
const rects = (items, p) => items.flatMap((o) => { const q = p.get(o.id); if (!q.full || !q.seen) return []; const b = badgeAt(o.ext, o.w, o.h, q.side); return [{ id: o.id, l: o.full.x + ext.l, r: o.full.x + ext.r, t: o.full.y + ext.t, b: o.full.y + ext.b }, { id: o.id, l: o.full.x + b.x, r: o.full.x + b.x + o.w, t: o.full.y + b.y, b: o.full.y + b.y + o.h }]; });
ok('a speed touches its arrow or sits at most 1 px away, at every angle, size and side', () => {
  for (const pts of [ARROW_PTS, BAR_PTS]) for (const size of [32, 38, 46]) for (let r = 0; r < 360; r += 7) for (const side of ['below', 'above', 'left', 'right']) for (const w of [40, 54, 62]) { const e = reach(pts, size, r), b = badgeAt(e, w, 22, side), g = badgeGap(e, w, 22, b.x, b.y); assert.ok(g >= 0.4 && g <= 1, `${size} px, ${r} degrees, ${side}: ${g}`); }
});
ok('an arrow just past the edge leaves no cut-off speed behind', () => { const p = planSpeeds({ items: [item('a', -30, 300), item('b', 2, 100)], view }); assert.equal(p.get('a').full, false); assert.equal(p.get('b').full, false); });
const over = (a, b) => a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t;
ok('no speed covers another arrow or speed, in 300 crowded views, and no station is hidden', () => {
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let k = 0; k < 300; k++) {
    const items = Array.from({ length: 40 }, (_, i) => item('s' + i, rnd() * 393, rnd() * 600, { model: i > 25 })), p = planSpeeds({ items, view }), R = rects(items, p);
    for (const a of R) for (const b of R) if (a.id < b.id) assert.ok(!over(a, b), `view ${k}: ${a.id} over ${b.id}`);
    for (const o of items) { const q = p.get(o.id); if (!o.model) assert.ok(!q.off); if (!o.model && q.seen && !q.full) for (const r of R) if (r.id !== o.id) assert.ok(!(o.small.x > r.l && o.small.x < r.r && o.small.y > r.t && o.small.y < r.b && r.b - r.t < 23), `view ${k}: a speed covers ${o.id}`); }
    assert.ok(R.length, `view ${k}: no speed at all`);
  }
});
ok('the selected arrow and the place\'s station always show their speed', () => { const items = [item('sel', 100, 100, { top: true }), ...Array.from({ length: 8 }, (_, i) => item('s' + i, 90 + i * 4, 100 + i * 3))]; const p = planSpeeds({ items, view, blocked: [{ l: 60, r: 140, t: 60, b: 140 }] }); assert.ok(p.get('sel').full); });
ok('nothing is placed under the sheet or a button', () => { const p = planSpeeds({ items: [item('a', 100, 590), item('b', 100, 300), item('c', 300, 100)], view, blocked: [{ l: 280, r: 320, t: 80, b: 120 }] }); assert.equal(p.get('a').full, false); assert.equal(p.get('c').full, false); assert.ok(p.get('b').full); });
ok('a harbor model arrow gives way to a station', () => { const p = planSpeeds({ items: [item('st', 100, 100), item('m1', 112, 108, { model: true }), item('m2', 300, 300, { model: true })], view }); assert.ok(p.get('st').full); assert.ok(p.get('m1').off); assert.ok(p.get('m2').full && !p.get('m2').off); });
ok('of the sides that fit, the speed goes where there is most water', () => { const p = planSpeeds({ items: [item('a', 100, 100)], view, dry: (r) => (r.t > 100 ? 1 : 0) }); assert.equal(p.get('a').side, 'above'); });
console.log(`\n${n} passed`);
