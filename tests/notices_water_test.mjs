/** Which NWS marine alerts are counted for the water in view, and what the count says when a check fails. The bell keeps to the place picked.
 *  From the review of Dec 29: that day a Small Craft Advisory was in force on the ocean side (ANZ355) and none in New York Harbor (ANZ338).
 *  The app's own data code against made-up NWS answers, with a clock the test moves. Usage: node tests/notices_water_test.mjs */
import { registerHooks } from 'node:module';
import { mock } from 'node:test';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });

let fails = 0;
const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const MIN = 60e3, T0 = Date.parse('2026-12-29T18:30:00Z');
mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'], now: T0 });
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
const heard = {}, listen = (n, f) => (heard[n] ||= []).push(f), tell = (n) => (heard[n] || []).forEach((f) => f({}));
Object.assign(globalThis, { innerWidth: 390, addEventListener: listen, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f) });
localStorage.setItem('mwt14-intro', '1'); // the intro screen has had its answer
globalThis.document = { visibilityState: 'visible', addEventListener: listen, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });

// ---------- made-up NWS: answers a zone or point question the way NWS does, by the alert's own zones ----------
const iso = (t) => new Date(t).toISOString();
const alert = (id, event, zones, mins = 5000) => ({ properties: { id, event, headline: event, description: '', ends: iso(T0 + mins * MIN), geocode: zones && { UGC: zones } } });
const net = { alerts: [], calls: [], down: () => false, zoneAt: () => null, pointZone: null, hold: null };
globalThis.fetch = async (url) => {
  url = decodeURIComponent(String(url)); net.calls.push(url);
  if (net.down(url)) return { ok: false, status: 404 };
  const json = (b) => ({ ok: true, status: 200, json: async () => structuredClone(b) });
  if (url.includes('/alerts/active')) {
    const zones = (/zone=([^&]+)/.exec(url) || [, net.pointZone || ''])[1].split(','), features = net.alerts.filter((a) => !a.properties.geocode || a.properties.geocode.UGC.some((z) => zones.includes(z)));
    if (net.hold && url.includes('zone=')) await net.hold;
    return json({ features });
  }
  if (url.includes('/zones?type=coastal')) { const [lat, lon] = /point=([-\d.]+),([-\d.]+)/.exec(url).slice(1).map(Number), z = net.zoneAt(lat, lon); return json({ features: z ? [{ properties: { id: z, name: z } }] : [] }); }
  return { ok: false, status: 404 };
};
const settle = async () => { for (let k = 0; k < 3; k++) { for (let i = 0; i < 400; i++) await Promise.resolve(); await new Promise((r) => setImmediate(r)); } };
const pass = async (ms) => { for (let d = 0; d < ms; d += 30e3) { mock.timers.tick(30e3); await settle(); } };

const { S, set, setRef, waterAlerts, noticesNearby, alertsNow, bellPlace, loadAlerts, retryNws, placeById, loc } = await import('../src/store.js');
const { SKIPPED, HARBOR } = await import('../src/places.js');
S.cg = { items: [], checked: T0, bySource: [1, 1], missing: false }; // no Coast Guard notices: the count is the marine alerts alone
const at = (id) => ({ ...placeById[id], kind: 'place' }), RIIS = at('riis-landing-beach'), count = () => { S.cg = { ...S.cg, checked: Date.now(), missing: false }; return noticesNearby(loc()); };
const look = async (p) => { set({ focus: p, view: null }); await settle(); }, shown = () => (waterAlerts(loc()).list || []).map((a) => a.id).join(), bell = () => alertsNow().map((a) => a.id).join();
const inHarbor = (lat, lon) => (lat < 40.6 && lon > -74 ? 'ANZ355' : lat < 40.8 && lon > -74.1 ? 'ANZ338' : null); net.zoneAt = inHarbor;

set({ sheet: 'expanded' }); // the count is on screen
// ---------- 1. the app opens at the Brooklyn Bridge, nothing picked ----------
net.alerts = [alert('ocean', 'Small Craft Advisory', ['ANZ350', 'ANZ353', 'ANZ355'])];
await loadAlerts(); await settle(); set({}); await settle();
check('nothing picked: the app is at the Brooklyn Bridge', loc() === SKIPPED && bellPlace() === HARBOR, loc());
check('Brooklyn Bridge: an advisory for the ocean side alone is not counted', count() === 0 && shown() === '', [count(), shown()]);
check('and the bell still has it, for all New York City waters', bell() === 'ocean', bell());
check('one list serves both: NWS is asked once', net.calls.filter((u) => u.includes('/alerts/active')).length === 1, net.calls.filter((u) => u.includes('/alerts/active')));
await look(RIIS);
check('Riis Landing: the same advisory is counted', count() === 1 && shown() === 'ocean', [count(), shown()]);
net.alerts.push(alert('harbor', 'Gale Warning', ['ANZ338'])); await pass(2 * MIN); await look(null);
check('Brooklyn Bridge: a harbor warning is counted', count() === 1 && shown() === 'harbor', shown());

// ---------- 2. Pier 4 Beach picked, looking elsewhere ----------
net.alerts = [alert('ocean', 'Small Craft Advisory', ['ANZ355'])]; await pass(2 * MIN);
setRef(at('pier-4-beach')); await settle();
check('Pier 4 Beach picked: the harbor has none', count() === 0 && bell() === '', [count(), bell()]);
await look(RIIS);
check('Pier 4 Beach picked, Riis Landing in view: the ocean advisory is counted', count() === 1 && shown() === 'ocean', [count(), shown()]);
check('and the bell stays with Pier 4 Beach', bell() === '' && bellPlace().id === 'pier-4-beach', bell());
const same = S.near.app.list; await pass(4 * MIN);
check('it is asked for again every 2 minutes, and an unchanged list is not redrawn', S.near.app.list === same && S.near.app.at === Date.now(), [S.near.app.at, Date.now()]);
net.alerts.push(alert('smw', 'Special Marine Warning', ['ANZ355'], (Date.now() - T0) / MIN + 6)); await pass(2 * MIN);
check('a new warning is counted within 2 minutes', count() === 2, shown());
net.alerts.push(alert('heat', 'Heat Advisory', ['NYZ178']), alert('bare', 'Marine Weather Statement', null)); await pass(2 * MIN);
check('a land alert stays out; a marine alert that names no zones is never left out', shown() === 'ocean,smw,bare', shown());

// ---------- 3. checks fail ----------
net.down = (u) => u.includes('/alerts/active'); await pass(4 * MIN);
check('a failed check keeps the list, and an alert that ends still goes', shown() === 'ocean,bare', shown());
await pass(8 * MIN);
check('over 10 minutes without an answer: the list says it is late', waterAlerts(loc()).gap === 'late' && count() === 2, [waterAlerts(loc()).gap, count()]);
check('late and every alert has ended: a dash, not "none"', (() => { const keep = S.near.app.list; S.near.app.list = []; const n = count(); S.near.app.list = keep; return n === false; })());
delete S.near.app; set({}); await settle();
check('never loaded: a dash, never a number', count() === false && waterAlerts(loc()).list === false, [count(), waterAlerts(loc())]);
net.down = () => false; await pass(MIN);
check('and it is asked for again within a minute', count() === 2 && waterAlerts(loc()).gap === null, count());
net.down = (u) => u.includes('/alerts/active'); delete S.near.app; set({}); await settle(); net.down = () => false; retryNws();
check('Try again shows loading', count() === null, count()); await settle();
check('and then the answer', count() === 2, count());
tell('offline'); net.down = () => true; await pass(12 * MIN);
check('offline for over 10 minutes: the list is late', waterAlerts(loc()).gap === 'late', waterAlerts(loc()));
net.down = () => false; tell('online'); await settle();
check('online again: asked for at once', waterAlerts(loc()).gap === null && S.near.app.at === Date.now(), waterAlerts(loc()));

// ---------- 4. no marine zone within 5 miles ----------
net.alerts = [alert('ocean', 'Small Craft Advisory', ['ANZ355']), alert('sound', 'Gale Warning', ['ANZ335']), alert('harbor', 'Gale Warning', ['ANZ338'])]; await pass(2 * MIN);
await look(at('dyckman-street-beach'));
check('Dyckman Street: the nearest zone and New York Harbor are counted, and named', shown() === 'sound,harbor' && waterAlerts(loc()).far.join() === 'ANZ338,ANZ335', [shown(), waterAlerts(loc()).far]);
await look(at('old-place-creek-kayak-launch'));
check('Old Place Creek: the nearest zone is New York Harbor', shown() === 'harbor' && waterAlerts(loc()).far.join() === 'ANZ338', [shown(), waterAlerts(loc()).far]);

// ---------- 4b. far from every known zone, and NWS names none for the water itself (Ace's review, Dec 30: Montauk had New York Harbor's and the Sound's) ----------
const mtk = (n, lat = 41.085) => ({ kind: 'water', id: n, name: 'Off Montauk', lat, lon: -71.905 }); net.zoneAt = () => null; net.pointZone = 'NYZ081'; net.calls = [];
await look(mtk('M1'));
check('Montauk without a zone: never another water\'s alerts, never "none"', shown() === '' && !waterAlerts(loc()).far.length && waterAlerts(loc()).gap === 'part' && count() === 'unknown', [shown(), waterAlerts(loc()), count()]);
check('and NWS is not asked about New York Harbor for it', !net.calls.some((u) => u.includes('alerts') && /ANZ33[58]/.test(u)), net.calls);
net.alerts.push(alert('shore', 'Coastal Flood Warning', ['NYZ081'])); await pass(2 * MIN); await settle();
check('an alert NWS has for that very point still shows', shown() === 'shore' && waterAlerts(loc()).gap === 'part', [shown(), waterAlerts(loc())]);
let odd = 0; net.down = (u) => u.includes('/zones?type=coastal') && odd++ > 0; await look(mtk('M2', 41.087));
check('NWS answers for the point but not for the water around it: that is not "no zone", and it is asked again', S.mzone['41.087,-71.905'] === undefined && count() === false, [S.mzone['41.087,-71.905'], count()]);
net.down = () => false; net.zoneAt = () => 'ANZ332'; net.pointZone = 'ANZ332'; net.alerts.push(alert('east', 'Gale Warning', ['ANZ332'])); await look(mtk('M3', 41.09)); await settle();
check('with its own zone, its own alert is counted', shown() === 'east' && count() === 1 && waterAlerts(loc()).gap === null, [shown(), count()]);
net.alerts = net.alerts.filter((a) => !['shore', 'east'].includes(a.properties.id));

// ---------- 5. water outside the app's own zones ----------
const jones = (n, lat = 40.58) => ({ kind: 'station', id: n, name: 'Jones Inlet', lat, lon: -73.57 }); net.zoneAt = () => 'ANZ345'; net.pointZone = 'ANZ345';
net.alerts.push(alert('bays', 'Gale Warning', ['ANZ345'])); net.calls = [];
await look(jones('T1'));
check('Jones Inlet: NWS is asked for its own water, and only that is counted', shown() === 'bays' && waterAlerts(loc()).spot && net.calls.some((u) => u.includes('point=40.5800,-73.5700&status')) && net.calls.some((u) => u.includes('zone=ANZ345')), [shown(), net.calls]);
net.down = (u) => u.includes('zone=ANZ345') && u.includes('alerts'); await look(jones('T2', 40.581));
check('one of its two lookups fails on the first try: a dash', waterAlerts(loc()).gap === 'part' && count() === false, [waterAlerts(loc()), count()]);
net.down = (u) => u.includes('/zones?type=coastal'); await look(jones('T3', 40.6));
check('which water it is could not be asked: a dash, never none', count() === false, count());
net.down = () => false; await pass(MIN); await settle();
check('and that is asked again within a minute', count() === 1 && shown() === 'bays', [count(), shown()]);

// ---------- 6. a slow answer for the place before ----------
let free; net.hold = new Promise((r) => { free = r; }); await look(jones('T4', 40.59)); net.hold = null; net.zoneAt = inHarbor; await look(RIIS); free(); await settle();
check('a slow answer for other water never lands on this one', shown() === 'ocean', shown());

// ---------- 7. the count is not on screen ----------
set({ sheet: 'partial' }); net.calls = []; await look(jones('T5', 40.57)); await pass(3 * MIN);
check('sheet down: moving the map asks NWS nothing for the count', !net.calls.some((u) => u.includes('40.57') && u.includes('alerts')) && !net.calls.some((u) => u.includes('NYC005')), net.calls.filter((u) => u.includes('alerts')));
net.zoneAt = () => 'ANZ345'; set({ sheet: 'expanded' }); await settle(); await settle();
check('sheet up: asked for at once', shown() === 'bays', shown());

console.log(fails ? `\n${fails} failed` : '\nall checks passed');
process.exit(fails ? 1 : 0);
