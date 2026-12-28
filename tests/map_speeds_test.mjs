// Current arrows: NOAA's own direction, and which speeds are shown. Sample data, no network, no browser.
import { cellsOnLand, spotOf } from '../src/data/arrowSpots.js';
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { currentAt, addDirection, currentSeries, mergeSeries, lacksDirection, coversDay, sameTimes, agreedEvents, currentEvents } = await import('../src/data/noaa.js');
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

ok('when most of the water moves across the channel it is called neither Flood nor Ebb', () => { const c = at(real, T0 + 3 * M6); assert.equal(c.type, null); near(c.kt, 0.4); near(c.dir, 96); });
ok('close to a Slack, a strong current already building still says Slack', () => { const s2 = addDirection([row(0, 0.6), row(1, 0), row(2, -0.6)], own([[0.6, 10], [0, 10], [0.6, 190]])), ev = [{ t: T0 + M6, v: 0, ty: 'slack', fd: 10, ed: 190 }]; assert.equal(currentAt(H, { events: ev, series: s2 }, T0).type, 'slack'); assert.equal(currentAt(H, { events: [], series: s2 }, T0).type, 'flood'); });
ok('at a published Max without NOAA\'s direction, a main station is marked as an estimate', () => { const ev = [{ t: T0, v: 1, ty: 'flood', fd: 10, ed: 190 }]; assert.equal(currentAt(H, { events: ev, series: [] }, T0).estimated, true); });
ok('a later reply without directions never wipes the ones already there', () => { const m = mergeSeries(real, series); near(m[0].dir, 328); near(m[0].sp, 0.556); });

// ---------- a reply with every time off by hours is never used ----------
{ const h = 3600e3, F = Date.parse('2027-01-08T05:00:00Z'), kinds = ['slack', 'flood', 'slack', 'ebb'], list = (a, b, off = 0) => { const o = []; for (let k = -40; k < 60; k++) { const t = F + k * 3.1 * h + off; if (t >= a && t < b) o.push({ t, v: [0, 1.2, 0, -1.1][(k + 40) % 4], ty: kinds[(k + 40) % 4], fd: 0, ed: 180 }); } return o; };
  const S = { id: 'ACT3491', type: 'S' }, day = list(F - 29 * h, F + 163 * h), late = list(F - 29 * h, F + 163 * h, 3 * h), two = list(F - 5 * h, F + 55 * h), lateTwo = list(F - 5 * h, F + 55 * h, 3 * h);
  let asked = 0; const good = async (s, a, n) => { asked++; return list(a, a + n * h); }, bad = async (s, a, n) => { asked++; return list(a, a + n * h, 5 * h); };
  ok('two replies with the same Slack and Max times agree, three hours apart they do not', () => { assert.equal(sameTimes(day, two), true); assert.equal(sameTimes(late, two), false); assert.equal(sameTimes(day, []), null); });
  const a = await agreedEvents(S, F, [], [day], two, good); ok('when both agree NOAA is not asked again', () => { assert.equal(asked, 0); assert.deepEqual(a.events, day); });
  const b = await agreedEvents(S, F, [], [late], two, good); ok('a list three hours off is thrown away after a third look', () => { assert.equal(asked, 1); assert.equal(sameTimes(b.events, two), true); assert.equal(sameTimes(b.events, late), false); assert.equal(b.dropped, false); });
  const c = await agreedEvents(S, F, [], [day], lateTwo, good); ok('when the second reply is the wrong one the first is kept', () => { assert.equal(sameTimes(c.events, day), true); assert.equal(c.changed, true); });
  const d = await agreedEvents(S, F, late, [day], two, good); ok('a wrong list loaded earlier is dropped, so its other days load again', () => { assert.equal(d.dropped, true); assert.equal(sameTimes(d.events, day), true); });
  await assert.rejects(agreedEvents(S, F, [], [late], two, bad)); ok('three replies that all differ show nothing', () => {});
  const none = async () => { throw new Error('no reply'); };
  await assert.rejects(agreedEvents(S, F, [], [day], [], none)); ok('one reply alone, with no second to compare it with, is not shown', () => {});
  const k = await agreedEvents(S, F, day, [], [], none); ok('a day already loaded and checked stays when a later question gets no reply', () => assert.equal(sameTimes(k.events, day), true));
}

// ---------- which day a station has been loaded for ----------
{ const D0 = Date.parse('2026-12-27T05:00:00Z'), H6 = 6.2 * 3600e3, ev = (a, b) => { const o = []; for (let t = a, k = 0; t < b; t += H6 / 2, k++) o.push({ t, v: 0, ty: ['slack', 'flood', 'slack', 'ebb'][k % 4] }); return o; }, ser = (a, b) => { const o = []; for (let t = a; t < b; t += M6) o.push({ t, v: 1 }); return o; }, day = (d) => [D0 + d * 864e5, D0 + (d + 1) * 864e5];
  const evs = ev(D0 - 29 * 3600e3, D0 + 163 * 3600e3), p = { events: evs, series: ser(D0 - 5 * 3600e3, D0 + 55 * 3600e3) }, S = { type: 'S' };
  ok('a main station loaded for today also covers tomorrow, and not the day after', () => { assert.ok(coversDay(H, p, ...day(0))); assert.ok(coversDay(H, p, ...day(1))); assert.ok(!coversDay(H, p, ...day(2))); assert.ok(!coversDay(H, p, ...day(4))); });
  ok('a station with only Slack and Max is covered for every date in the row', () => { for (let d = 0; d < 5; d++) assert.ok(coversDay(S, p, ...day(d)), 'day ' + d); assert.ok(!coversDay(S, p, ...day(7))); });
  ok('two loaded days with a hole between them do not cover the hole', () => { const q = { events: [...ev(D0 - 864e5, D0 + 1.3 * 864e5), ...ev(D0 + 3.8 * 864e5, D0 + 6 * 864e5)], series: [] }; assert.ok(coversDay(S, q, ...day(0))); assert.ok(!coversDay(S, q, ...day(2))); assert.ok(coversDay(S, q, ...day(4))); });
  ok('nothing loaded covers nothing', () => assert.ok(!coversDay(H, null, ...day(0)))); }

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

// ---------- an empty reply is not an answer ----------
{ const f = globalThis.fetch; let n = 0; globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ current_predictions: { cp: n++ ? [{ Time: '2026-12-28 03:00', Type: 'slack', Velocity_Major: 0 }] : [] } }) });
  await assert.rejects(currentEvents({ id: 'E', bin: 1 }, T0, 96)); const l = await currentEvents({ id: 'E', bin: 1 }, T0, 96); globalThis.fetch = f;
  ok('an empty reply from NOAA counts as a failure, is not kept, and the next one is used', () => { assert.equal(n, 2); assert.equal(l.length, 1); }); }

// ---------- arrows never stand on land ----------
{ const g = { nx: 160, ny: 138, ox: -74.34327697753906, oy: 40.41712951660156, dx: 0.00354766845703125, dy: 0.003543853759765625 }, land = cellsOnLand(g);
  ok('the harbor model point on the Hoboken shore is never drawn', () => assert.ok(land.has(95 * 160 + 89)));
  ok('the points in the middle of the Hudson still are', () => assert.ok(!land.has(95 * 160 + 91) && !land.has(95 * 160 + 92)));
  ok('the list has all 235 points that are on land, and says nothing about another grid', () => { assert.equal(land.size, 235); assert.equal(cellsOnLand({ ...g, nx: 161 }).size, 0); assert.equal(cellsOnLand({ ...g, ox: -74.3 }).size, 0); });
  ok('a station on land is drawn at its checked spot, one on the water at NOAA\'s position', () => { assert.deepEqual(spotOf({ id: 'ACT3656', lon: -73.971, lat: 40.808 }), [-73.96954, 40.80866]); assert.deepEqual(spotOf({ id: 'NYH1920', lon: -73.99, lat: 40.7 }), [-73.99, 40.7]); }); }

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
ok('the selected arrow finds a seat for its speed when all four sides are taken', () => { const dot = (x, y) => ({ l: x - 1, r: x + 1, t: y - 1, b: y + 1 }), blocked = [dot(224, 232), dot(224, 168), dot(256, 200), dot(144, 200)], one = (top) => planSpeeds({ items: [item('sel', 200, 200, { top })], view, blocked }).get('sel'); assert.equal(one(false).full, false); assert.ok(one(true).full); assert.match(one(true).side, /^at/); });
ok('with every seat taken the selected speed is put away, never laid over something', () => { const p = planSpeeds({ items: [item('sel', 100, 100, { top: true })], view, blocked: [{ l: 40, r: 160, t: 40, b: 160 }] }); assert.equal(p.get('sel').full, false); assert.equal(p.get('sel').off, false); });
ok('in 600 tight views, at each sheet size, still or while scrubbing, no speed covers an arrow, speed, pin, button or the sheet', () => {
  let seed = 11, shown = 0, all = 0; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let k = 0; k < 600; k++) {
    const v = { l: 4, t: 4, r: 389, b: [700, 430, 330][k % 3] }, blocked = [...Array.from({ length: 4 }, (_, i) => ({ l: 340, r: 384, t: 60 + i * 52, b: 104 + i * 52 })), ...Array.from({ length: 6 }, () => { const x = rnd() * 393, y = rnd() * v.b; return { l: x - 11, r: x + 11, t: y - 11, b: y + 11 }; })];
    const make = (turn, had) => base.map((o) => item(o.id, o.x, o.y, { model: o.model, top: o.top, ext: reach(ARROW_PTS, 34 + turn * 4, o.r + turn * 40), had: had && had.get(o.id).full && had.get(o.id).seen ? had.get(o.id).side : null }));
    const base = Array.from({ length: 24 }, (_, i) => ({ id: 's' + i, x: 20 + rnd() * 340, y: 20 + rnd() * (v.b - 40), r: rnd() * 360, model: i > 15, top: i < 2 }));
    let p = null;
    for (const turn of [0, 1, 2]) {
      const items = make(turn, p); p = planSpeeds({ items, view: v, blocked, hold: turn > 0 });
      const vis = items.filter((o) => !p.get(o.id).off).map((o) => { const q = p.get(o.id), c = q.full ? o.full : o.small, b = q.full && q.seen ? badgeAt(o.ext, o.w, o.h, q.side) : null; return { o, arrow: q.full ? { l: c.x + o.ext.l, r: c.x + o.ext.r, t: c.y + o.ext.t, b: c.y + o.ext.b } : { l: c.x - 8, r: c.x + 8, t: c.y - 8, b: c.y + 8 }, badge: b && { l: c.x + b.x, r: c.x + b.x + o.w, t: c.y + b.y, b: c.y + b.y + o.h } }; });
      for (const a of vis) if (a.badge) {
        assert.ok(a.badge.l >= v.l && a.badge.r <= v.r && a.badge.t >= v.t && a.badge.b <= v.b, `view ${k}: cut off or under the sheet`);
        for (const q of blocked) assert.ok(!over(a.badge, q), `view ${k}: over a pin or button`);
        for (const z of vis) if (z !== a) { assert.ok(!z.badge || !over(a.badge, z.badge), `view ${k}: two speeds`); if (!z.o.model) assert.ok(!over(a.badge, z.arrow), `view ${k} ${turn}: ${a.o.id} over ${z.o.id}`); }
      }
      for (const o of items) if (o.top) { all++; shown += p.get(o.id).full; }
    }
  }
  console.log(`     the two first arrows show their speed in ${Math.round((100 * shown) / all)}% of these crowded views`); assert.ok(shown / all > 0.8);
});
ok('zoomed far out a speed may lie over a small launch pin; the selected one looks for a clear seat first', () => { const at = (blocked, top) => planSpeeds({ items: [item('s', 100, 100, { top })], view, blocked }).get('s'), all = { l: 60, r: 140, t: 60, b: 140, soft: true }, low = { l: 80, r: 120, t: 116, b: 140, soft: true }; assert.ok(at([all], false).full); assert.ok(at([all], true).full); assert.equal(at([low], false).side, 'below'); assert.notEqual(at([low], true).side, 'below'); });
ok('while scrubbing no new speed appears, and one that fits keeps its side', () => { const a = planSpeeds({ items: [item('x', 100, 100, { had: 'left' }), item('y', 300, 300)], view, hold: true }); assert.equal(a.get('x').side, 'left'); assert.equal(a.get('y').full, false); });
ok('nothing is placed under the sheet or a button', () => { const p = planSpeeds({ items: [item('a', 100, 590), item('b', 100, 300), item('c', 300, 100)], view, blocked: [{ l: 280, r: 320, t: 80, b: 120 }] }); assert.equal(p.get('a').full, false); assert.equal(p.get('c').full, false); assert.ok(p.get('b').full); });
ok('a harbor model arrow gives way to a station', () => { const p = planSpeeds({ items: [item('st', 100, 100), item('m1', 112, 108, { model: true }), item('m2', 300, 300, { model: true })], view }); assert.ok(p.get('st').full); assert.ok(p.get('m1').off); assert.ok(p.get('m2').full && !p.get('m2').off); });
ok('of the sides that fit, the speed goes where there is most water', () => { const p = planSpeeds({ items: [item('a', 100, 100)], view, dry: (r) => (r.t > 100 ? 1 : 0) }); assert.equal(p.get('a').side, 'above'); });
console.log(`\n${n} passed`);
