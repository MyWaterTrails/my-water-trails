// The picked date and time while the clock moves on: past midnight, days later, and across the days the clocks change. No network, no browser.
import assert from 'node:assert/strict';
import { keepUp, toCome, listEnd, STEP } from '../src/day.js';
import { localMidnight, dateLabel, timeLabel, HOUR } from '../src/util.js';
import { registerHooks } from 'node:module';
import { mock } from 'node:test';
// the page's bundler reads .json files as data; do the same here
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
const { periodDay } = await import('../src/data/marine.js');
let n = 0; const is = (what, a, b) => { assert.deepEqual(a, b, what); n++; console.log('PASS', what); };
const at = (s) => Date.parse(s), DEC28 = localMidnight(at('2026-12-28T17:00:00Z'));
const pick = (o) => ({ today: DEC28, day: 0, t: null, exact: false, ahead: o.t != null, ...o });
/** What the screen shows for a pick: its date, and its time or Now. */
const shown = (p) => [dateLabel(localMidnight(p.today, p.day) + 12 * HOUR), p.t == null ? (p.day ? 'the day' : 'Now') : timeLabel(p.t)];
const after = (p, now) => shown(keepUp(p, at(now)) || p);
is('before midnight nothing changes', keepUp(pick({ day: 2 }), at('2026-12-29T04:59:59Z')), null);
is('a picked date stays that date after midnight', after(pick({ day: 2 }), '2026-12-29T05:00:00Z'), ['Wed, Dec 30', 'the day']);
is('a picked time stays on its date', after(pick({ day: 2, t: at('2026-12-30T19:45:00Z') }), '2026-12-29T05:00:20Z'), ['Wed, Dec 30', '2:45 PM']);
is('a picked date becomes today when it comes', after(pick({ day: 1 }), '2026-12-29T05:00:20Z'), ['Tue, Dec 29', 'Now']);
is('with the picked time still to come', after(pick({ day: 1, t: at('2026-12-29T19:45:00Z') }), '2026-12-29T05:00:20Z'), ['Tue, Dec 29', '2:45 PM']);
is('opened again two days later, a date still ahead is kept', after(pick({ day: 5, t: at('2027-01-02T15:00:00Z') }), '2026-12-30T14:00:00Z'), ['Sat, Jan 2', '10:00 AM']);
is('a picked date that is over gives way to Now', after(pick({ day: 1, t: at('2026-12-29T19:45:00Z') }), '2026-12-31T14:00:00Z'), ['Thu, Dec 31', 'Now']);
is('a picked date that is today with its time passed gives way to Now', after(pick({ day: 1, t: at('2026-12-29T14:00:00Z') }), '2026-12-29T22:00:00Z'), ['Tue, Dec 29', 'Now']);
is('tomorrow morning on today\'s slider becomes this morning', after(pick({ t: at('2026-12-29T12:00:00Z') }), '2026-12-29T05:00:20Z'), ['Tue, Dec 29', '7:00 AM']);
is('Now stays Now', after(pick({}), '2026-12-29T05:00:20Z'), ['Tue, Dec 29', 'Now']);
const late = pick({ t: at('2026-12-28T20:00:00Z'), exact: 'slack' });
is('a time still to come is kept', keepUp(late, at('2026-12-28T19:58:00Z')), null);
is('and through its own quarter of an hour', keepUp(late, at('2026-12-28T20:14:59Z')), null);
is('then it gives way to Now', keepUp(late, at('2026-12-28T20:15:00Z')), pick({ ahead: false }));
const past = pick({ t: at('2026-12-28T13:07:00Z'), exact: 'slack', ahead: toCome(at('2026-12-28T13:07:00Z'), at('2026-12-28T18:00:00Z')) });
is('an event already over when it was tapped stays', keepUp(past, at('2026-12-28T23:00:00Z')), null);
is('until midnight', after(past, '2026-12-29T05:00:20Z'), ['Tue, Dec 29', 'Now']);
for (const [name, from, picked, turn] of [['spring', '2027-03-12T17:00:00Z', 'Mon, Mar 15', '2027-03-13T05:00:20Z'], ['spring, over the change', '2027-03-13T17:00:00Z', 'Tue, Mar 16', '2027-03-15T04:00:20Z'], ['fall', '2027-11-05T16:00:00Z', 'Mon, Nov 8', '2027-11-06T04:00:20Z'], ['fall, over the change', '2027-11-06T16:00:00Z', 'Tue, Nov 9', '2027-11-08T05:00:20Z']]) {
  is(`clocks change in ${name}: the picked date stays`, after(pick({ today: localMidnight(at(from)), day: 3 }), turn)[0], picked);
}
let p = pick({ day: 365 }); const end = shown(p)[0]; let days = 0;
for (let now = DEC28; p.day > 1; now += STEP * 2) { const k = keepUp(p, now); if (k) { p = k; days++; assert.equal(shown(p)[0], end); } }
is('a date a year ahead stays put on every one of the days before it', [days, shown(p)[0]], [364, end]);
// The NWS marine forecast names its periods by weekday: New York's, whatever zone the phone is in
const issued = at('2026-12-29T02:30:00Z'); // Monday 9:30 PM in New York, already Tuesday in UTC
is('"Tue" in a forecast from Monday evening is one day on', periodDay('Tue', issued), { day: 1, night: false });

// ---------- the app's own state, with the clock moved on ----------
mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'], now: at('2026-12-29T04:58:00Z') }); // Monday, 11:58 PM
const heard = {}, listen = (what, f) => (heard[what] ||= []).push(f), kept = { getItem: () => null, setItem() {}, removeItem() {}, clear() {} };
Object.assign(globalThis, { innerWidth: 390, addEventListener: listen, location: { search: '', hash: '' }, localStorage: kept, sessionStorage: kept, requestAnimationFrame: (f) => queueMicrotask(f), fetch: () => Promise.reject(new Error('no network')) });
globalThis.document = { visibilityState: 'visible', addEventListener: listen, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });
const { S, set, emit, dayStart, viewT } = await import('../src/store.js');
const screen = () => [dateLabel(dayStart() + 12 * HOUR), dateLabel(viewT()), timeLabel(viewT())], draw = () => { emit(); return Promise.resolve(); };
set({ day: 2, t: at('2026-12-30T19:45:00Z'), exact: false }); const before = screen();
is('Monday night, Wednesday 2:45 PM is picked', before, ['Wed, Dec 30', 'Wed, Dec 30', '2:45 PM']);
mock.timers.setTime(at('2026-12-29T05:00:10Z')); await draw();
is('10 seconds past midnight: the same date and time', [screen(), S.day], [before, 1]);
set({ day: 2, t: null, exact: false }); is('a tap on the third date of the row is Thursday now', screen()[0], 'Thu, Dec 31');
mock.timers.setTime(at('2026-12-30T05:00:05Z')); set({ day: 1, t: null, exact: false });
is('a tap just after midnight, before the row is drawn again, means the date it showed', screen()[0], 'Wed, Dec 30');
set({ day: 3, t: null }); mock.timers.setTime(at('2027-01-01T14:00:00Z')); heard.visibilitychange.forEach((f) => f());
is('back from the background two days later: the picked date, now tomorrow', [screen()[0], S.day], ['Sat, Jan 2', 1]);
mock.timers.setTime(at('2027-01-04T14:00:00Z')); heard.visibilitychange.forEach((f) => f());
is('back after the picked date: Now', [S.day, S.t, screen()[0]], [0, null, 'Mon, Jan 4']);
// where today's List ends: one end for currents and tides, so nothing between two rows is left out (owner, Dec 31)
const DEC31 = localMidnight(at('2026-12-31T17:00:00Z')), NOW = at('2026-12-30T21:40:00Z'), ev = (...l) => l.map((t) => ({ t: at(t) }));
const ends = (...l) => { const e = listEnd(NOW, DEC31, ...l); return e === DEC31 ? 'midnight' : new Date(e - 1).toISOString().slice(0, 16); };
const cur = ev('2026-12-30T20:13:00Z', '2026-12-30T23:38:00Z', '2026-12-31T02:40:00Z', '2026-12-31T06:18:00Z'), tide = ev('2026-12-30T18:43:00Z', '2026-12-31T00:59:00Z', '2026-12-31T07:25:00Z', '2026-12-31T13:34:00Z');
is('the List ends at the later of the second next current event and the second next tide', ends(cur, tide), '2026-12-31T07:25');
is('whichever of the two comes first in the call, and in any order', ends([...tide].reverse(), cur), '2026-12-31T07:25');
is('with today enough for both, at midnight', ends(cur), 'midnight');
is('one next event loaded: at that one, when it falls on tomorrow', ends(cur, tide.slice(0, 3).filter((e) => e.t > DEC31)), '2026-12-31T07:25');
is('nothing loaded, or a reply missing', [ends(), ends(undefined, null, []), ends(null, tide)], ['midnight', 'midnight', '2026-12-31T07:25']);
console.log(`${n} checks passed (phone zone ${Intl.DateTimeFormat().resolvedOptions().timeZone})`);
