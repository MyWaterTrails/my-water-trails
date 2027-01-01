/** How often the app asks again for NWS alerts and measured wind, and what stays on screen when a check fails.
 *  The app's own data code runs here against made-up NOAA and NWS answers, with a clock the test moves. No network, no
 *  browser and nothing to install. Usage: node tests/live_refresh_test.mjs */
import { registerHooks } from 'node:module';
import { mock } from 'node:test';
// the page's bundler reads .json files as data; do the same here
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });

let fails = 0;
const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const MIN = 60e3, T0 = Date.parse('2026-12-28T18:00:00Z');
mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'], now: T0 });

// ---------- a page ----------
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), clear: () => m.clear() }; };
const heard = {}, listen = (n, f) => (heard[n] ||= []).push(f), tell = (n, e = {}) => (heard[n] || []).forEach((f) => f(e));
Object.assign(globalThis, { innerWidth: 390, addEventListener: listen, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f) });
globalThis.__mwtPlace = 'pier-4-beach'; // a place picked
globalThis.document = { visibilityState: 'visible', addEventListener: listen, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });

// ---------- made-up NOAA and NWS ----------
const iso = (t) => new Date(t).toISOString(), gmt = (t) => iso(t).slice(0, 16).replace('T', ' ');
const alert = (id, event, mins = 600) => ({ properties: { id, event, headline: event, description: '', ends: iso(T0 + mins * MIN) } });
const net = { calls: [], shore: [], marine: [], down: () => false, windAt: null };
globalThis.fetch = async (url) => {
  net.calls.push(url);
  if (net.down(url)) return { ok: false, status: 404 };
  const json = (b) => ({ ok: true, status: 200, json: async () => b });
  if (url.includes('/alerts/active')) return json({ features: url.includes('zone=ANZ') ? net.marine : net.shore });
  if (url.includes('product=wind') && net.windAt) return json({ metadata: { name: 'Test' }, data: [{ t: gmt(net.windAt), s: '12', d: '200', g: '18' }] });
  return { ok: false, status: 404 };
};
const asked = (what) => net.calls.filter((u) => u.includes(what)).length;
const settle = async () => { for (let i = 0; i < 400; i++) await Promise.resolve(); await new Promise((r) => setImmediate(r)); for (let i = 0; i < 400; i++) await Promise.resolve(); };
const pass = async (ms) => { for (let d = 0; d < ms; d += 30e3) { mock.timers.tick(30e3); await settle(); } };
const events = () => (S.alerts || []).map((a) => a.event).sort().join(', ');

const { S, loadAlerts, loadMeasured, windFor, alertsNow, alertsGap, marineAlertsNow, PLACES } = await import('../src/store.js');

// ---------- 1. alerts every 2 minutes, wind every 6 ----------
net.marine = [alert('g1', 'Gale Warning')]; net.windAt = T0 - 6 * MIN;
await Promise.all([loadAlerts(), loadMeasured()]); await settle();
check('alerts load for the place chosen', events() === 'Gale Warning', events());
check('the time of the last full check is kept', S.alertsAt === T0, S.alertsAt);
const list0 = S.alerts;
net.calls = []; await pass(12 * MIN);
const rounds = asked('active?point=');
check('12 minutes: alerts asked for 6 times', rounds === 6, rounds);
check('12 minutes: wind asked for twice', asked('product=wind') === 2, asked('product=wind'));
check('nothing new: the list is not redrawn', S.alerts === list0);
check('nothing new: the check time still moves', S.alertsAt === Date.now(), [S.alertsAt, Date.now()]);
net.shore = [alert('s1', 'Special Marine Warning')]; net.windAt = Date.now() - 2 * MIN; await pass(2 * MIN);
check('a new warning shows within 2 minutes', events() === 'Gale Warning, Special Marine Warning', events());
await pass(4 * MIN);
check('a new wind reading shows within 6 minutes', windFor(S.ref).latest.t === Math.floor(net.windAt / MIN) * MIN, windFor(S.ref));

// ---------- 2. part of a check fails ----------
net.down = (u) => u.includes('zone=ANZ'); const at = S.alertsAt; net.shore = []; await pass(2 * MIN);
check('marine lookup fails: the Gale Warning stays', events().includes('Gale Warning'), events());
check('marine lookup fails: the check time does not move', S.alertsAt === at, [S.alertsAt, at]);
net.shore = [alert('g2', 'Gale Warning', 700)]; await pass(2 * MIN);
check('partial lookup keeps both distinct Gale Warning IDs', S.alerts.filter((a) => a.event === 'Gale Warning').map((a) => a.id).sort().join() === 'g1,g2', S.alerts);
net.shore = []; net.marine = []; net.down = () => false; await pass(2 * MIN);
check('every lookup answers: a lifted warning goes', events() === '' && Array.isArray(S.alerts), events());
net.shore = [alert('f1', 'Special Marine Warning', (Date.now() - T0) / MIN + 5)]; await pass(2 * MIN);
net.shore = []; net.down = (u) => u.includes('zone=ANZ'); await pass(8 * MIN);
check('a kept alert still goes when it ends', events() === '', events());

// ---------- 3. the whole check fails ----------
net.down = () => false; net.marine = [alert('g3', 'Gale Warning')]; await pass(2 * MIN);
const at3 = S.alertsAt, wind3 = windFor(S.ref).latest.t; net.down = () => true; await pass(12 * MIN);
check('NWS cannot be reached: the last list stays', events() === 'Gale Warning', events());
check('NWS cannot be reached: the check time shows how old it is', S.alertsAt === at3);
check('NWS cannot be reached for over 10 minutes: the list counts as late', alertsGap() === 'late' && marineAlertsNow().length === 1, [alertsGap(), marineAlertsNow()]);
check('late starts after 10 minutes, not before', alertsGap(at3 + 9 * MIN) === null && alertsGap(at3 + 11 * MIN) === 'late');
const over = Date.parse(S.alerts[0].ends) + 1;
check('NWS cannot be reached: an alert that has ended is not shown', alertsNow(over).length === 0 && alertsNow(over - 2).length === 1);
check('late, and every alert has ended: that is not "no marine alerts"', marineAlertsNow(over) === false, marineAlertsNow(over));
check('no wind station answers: today\'s measured wind stays', windFor(S.ref).latest.t === wind3 && !!wind3, windFor(S.ref));

// ---------- 4. in the background, back in front, offline ----------
net.down = () => false; document.visibilityState = 'hidden'; await pass(2 * MIN); net.calls = []; await pass(10 * MIN);
check('in the background: nothing is asked for', asked('/alerts/') === 0 && asked('product=wind') === 0, net.calls.length);
document.visibilityState = 'visible'; tell('visibilitychange'); await settle();
check('back in front: alerts and wind are asked for at once', asked('active?point=') === 1 && asked('product=wind') >= 1, [asked('active?point='), asked('product=wind')]);
check('NWS answers again: no longer late', alertsGap() === null, alertsGap());
const open = alert('o1', 'Gale Warning', 5); Object.assign(open.properties, { expires: open.properties.ends, ends: null, parameters: { VTEC: ['/O.NEW.KOKX.GL.W.0099.261228T1800Z-000000T0000Z/'] } });
const plain = alert('p1', 'Marine Weather Statement', 5); Object.assign(plain.properties, { expires: plain.properties.ends, ends: null });
net.marine = [open, plain]; await loadAlerts(); await settle();
check('an alert with no end keeps none; a statement ends when its message does', S.alerts.find((a) => a.id === 'o1').ends === null && !!S.alerts.find((a) => a.id === 'p1').ends, S.alerts);
net.marine = []; await loadAlerts(); await settle();
const home = S.ref; S.ref = { kind: 'place', ...PLACES.find((p) => p.nwsMarineZone && p.id !== home.id) };
net.down = (u) => u.includes('zone=ANZ'); net.shore = [alert('w1', 'Winter Weather Advisory', 5000)]; await loadAlerts(); await settle();
check('first check of a launch, marine lookup fails: it is not "no marine alerts"', alertsGap() === 'part' && marineAlertsNow() === false, [alertsGap(), marineAlertsNow()]);
check('first check of a launch, marine lookup fails: what did load still shows', events() === 'Winter Weather Advisory', events());
net.down = () => false; net.shore = []; await pass(MIN);
check('a minute later every lookup answers: now it can say there are none', alertsGap() === null && marineAlertsNow().length === 0, [alertsGap(), marineAlertsNow()]);
tell('offline'); net.calls = []; await pass(6 * MIN);
check('offline: no alert requests', asked('/alerts/') === 0, asked('/alerts/'));
await pass(6 * MIN);
check('offline for over 10 minutes: late', alertsGap() === 'late' && marineAlertsNow() === false, [alertsGap(), marineAlertsNow()]);

// ---------- no place chosen: all New York City waters ----------
{
  const { HARBOR } = await import('../src/places.js'); net.down = () => false; net.shore = []; net.marine = [alert('n1', 'Gale Warning', 9000)];
  S.ref = HARBOR; net.calls = []; await loadAlerts(); await settle();
  const ask = net.calls.filter((u) => u.includes('/alerts/active')), zones = new Set((/zone=([^&]+)/.exec(ask[0] || '') || [, ''])[1].split(','));
  const need = [...new Set(PLACES.flatMap((p) => [p.nwsZone, p.nwsMarineZone]).filter(Boolean)), 'NYC005', 'NYC047', 'NYC061', 'NYC081', 'NYC085'];
  check('no place chosen: one request, for every zone of every launch and the five counties', ask.length === 1 && !ask[0].includes('point=') && need.every((z) => zones.has(z)) && zones.size === need.length, ask);
  check('no place chosen: its alerts show', events() === 'Gale Warning', events());
  net.down = () => true; await loadAlerts(); await settle(); check('no place chosen: a failed check keeps them', events() === 'Gale Warning', events());
}
console.log(fails ? `\n${fails} failed` : '\nall checks passed');
process.exit(fails ? 1 : 0);
