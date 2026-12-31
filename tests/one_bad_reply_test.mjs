// Now and then every time in one of NOAA's replies is about three hours off (Macombs Dam Bridge, Dec 27; Rockaway Inlet Entrance, Dec 30).
// No single reply may turn an arrow or a tide. Made-up data in NOAA's shape. Usage: node tests/one_bad_reply_test.mjs
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { runsWith, ownFits, mainStation, tidePair, currentAt } = await import('../src/data/noaa.js');
let n = 0; const ok = (what, good, d = '') => { assert.ok(good, what + ' ' + JSON.stringify(d)); n++; console.log('PASS', what); };
const h = 3600e3, F = Date.parse('2027-01-11T05:00:00Z'), P = 12.42 * h, W = (2 * Math.PI) / P, S = { id: 'NYH1905', type: 'H' };
// flood toward 74, ebb toward 242, as at Rockaway Inlet Entrance; off: every time in the reply that many hours late
const v = (t, k) => k * Math.sin(W * (t - F)), row = (t, k, sp) => ({ v: v(t, k), ty: '', fd: 74, ed: 242, ...(sp ? { sp: Math.abs(v(t, k)) + 0.02, dir: v(t, k) > 0 ? 74 : 242 } : {}) });
const series = (off = 0, offOwn = off, k = 1.5) => Array.from({ length: 600 }, (_, i) => { const t = F + i * 6 * 60e3, own = row(t - offOwn * h, k, true); return { t, ...row(t - off * h, k), sp: own.sp, dir: own.dir }; });
const events = (off = 0, k = 1.5) => Array.from({ length: 24 }, (_, i) => ({ t: Math.round((F - 24 * h + (i * P) / 4 - (((F - 24 * h - F) % (P / 4)) + P / 4) % (P / 4)) / 60e3) * 60e3 })).map(({ t }) => { const x = v(t, k), ty = Math.abs(x) < k * 0.1 ? 'slack' : x > 0 ? 'flood' : 'ebb'; return { t: t + off * h, v: ty === 'slack' ? 0 : x, ty, fd: 74, ed: 242 }; });
const maxes = (l) => l.filter((e) => e.ty !== 'slack'), off = () => 0.3, at = (r, t) => currentAt(S, r, t), T = F + 3.1 * h; // Max Flood
ok('a series runs with its own Max times, and not with times three hours off', runsWith(series(), maxes(events()), off) === true && runsWith(series(3), maxes(events()), off) === false);
ok('nor when they are six hours off, flood for ebb', runsWith(series(6), maxes(events()), off) === false);
ok('nothing to compare is not a disagreement', runsWith([], maxes(events()), off) === null && runsWith(series(), [], off) === null);
ok('speed and direction belong to their series, and not three or six hours off', ownFits(series()) === true && ownFits(series(0, 3)) === false && ownFits(series(0, 6)) === false);
let asked; const good2 = async () => { asked++; return series(); }, goodEv = async () => { asked++; return events(); }, none = async () => { asked++; throw new Error('no reply'); };
const run = (ev, ser, a = good2, b = goodEv) => { asked = 0; return mainStation(S, F, [], [ev], ser, a, b); };
let r = await run(events(), series()); ok('two good replies: NOAA is not asked again', asked === 0 && !r.changed && at(r, T).type === 'flood', at(r, T));
for (const o of [3, -3, 6]) { r = await run(events(), series(o)); ok(`speeds ${o} hours off are replaced, and the arrow points with the flood`, r.changed && !r.dropped && at(r, T).type === 'flood' && Math.abs(at(r, T).kt - 1.52) < 0.05 && Math.abs(at(r, T).dir - 74) < 1, at(r, T)); }
r = await run(events(3), series()); ok('Slack and Max times three hours off are replaced', r.dropped && r.events.every((e) => events().some((x) => x.t === e.t && x.ty === e.ty)));
r = await run(events(3), series(3)); ok('both off by the same: they agree, which is not seen here', r.changed === false); // two bad replies in a row have never been seen
r = await run(events(), series(0, 3)); ok('a direction three hours off is replaced', r.changed && Math.abs(at(r, T).dir - 74) < 1 && at(r, T).kt > 1.4, at(r, T));
r = await run(events(), series(0, 6), none, none); ok('and left out when NOAA sends no other: the average direction shows', at(r, T).dir === 74 && at(r, T).kt > 1.4, at(r, T));
await assert.rejects(run(events(), series(3), none, none)); ok('with no reply that agrees, nothing is shown', true);
await assert.rejects(run(events(), series(3), async () => series(3), none)); ok('nor when the second reply is as wrong as the first', true);
r = await run(events(0, 0.2), series(3, 3, 0.2)); ok('water too weak to compare is left as it is', !r.changed && asked === 0);
// tides
const tide = (t) => 2.4 + 2.3 * Math.cos(W * (t - F)), ts = (o = 0) => Array.from({ length: 600 }, (_, i) => ({ t: F + i * 6 * 60e3, v: tide(F + i * 6 * 60e3 - o * h) })), hl = (o = 0) => Array.from({ length: 12 }, (_, i) => ({ t: Math.round((F + ((i - 3) * P) / 2 + o * h) / 60e3) * 60e3, v: i % 2 ? 4.7 : 0.1, type: i % 2 ? 'H' : 'L' }));
r = await tidePair('8518750', F, hl(), ts(), none, none); ok('tides: two good replies stay as they are', !r.dropped && r.hilo.length === 12);
r = await tidePair('8518750', F, hl(), ts(3), async () => ts(), none); ok('tide heights three hours off are replaced', Math.abs(r.series[0].v - 4.7) < 0.01);
r = await tidePair('8518750', F, hl(-3), ts(), none, async () => hl()); ok('high and low tides three hours off are replaced', r.dropped && r.hilo[3].t === hl()[3].t);
await assert.rejects(tidePair('8518750', F, hl(3), ts(), none, none)); ok('tides: with no pair that agrees, nothing is shown', true);
console.log(`${n} passed`);
