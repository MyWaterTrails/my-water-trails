/** Measured wind and air temperature come from the nearest station that is reporting, on water or on land (owner, Jan 1), belong to that station,
 *  and count only within 15 nautical miles of the water in view (owner, Dec 31). The
 *  app's own data code runs here against made-up NOAA and NWS answers: fast, slow and failed ones, while the place in view changes. No network
 *  and no browser. Usage: node tests/measured_nearby_test.mjs */
import { registerHooks } from 'node:module';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
let fails = 0; const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), clear: () => m.clear() }; };
Object.assign(globalThis, { innerWidth: 390, addEventListener() {}, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f), __mwtPlace: 'pier-4-beach' });
globalThis.document = { visibilityState: 'hidden', addEventListener() {}, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });

const SPEED = { 8518750: 11, 8530973: 12, 8531680: 13, 8516945: 14, KLGA: 15, KJFK: 16, KHPN: 17, KSWF: 18, KMTP: 19, KNYC: 20, 8510560: 21 }, gmt = (t) => new Date(t).toISOString().slice(0, 16).replace('T', ' ');
const held = new Map(), down = new Set(), quiet = new Set(); let calls = []; // held: a station whose answer waits until it is let go
globalThis.fetch = async (url) => {
  const id = (/station=(\d+)/.exec(url) || /stations\/(K\w+)\//.exec(url) || [])[1]; if (!id) return { ok: false, status: 404 };
  calls.push(id); if (!(id in SPEED)) return { ok: false, status: 404 }; if (held.has(id)) await held.get(id).wait; if (down.has(id)) return { ok: false, status: 404 };
  const t = Date.now() - (quiet.has(id) ? 300 : 6) * 60e3, body = /^K/.test(id) ? { features: [{ properties: { timestamp: new Date(t).toISOString(), windSpeed: { value: SPEED[id] / 0.539957 }, windDirection: { value: SPEED[id] ? 200 : 0 }, temperature: { value: SPEED[id] } } }] } : { data: [{ t: gmt(t), s: String(SPEED[id]), d: '200', g: '20' }] };
  return { ok: true, status: 200, json: async () => body };
};
const hold = (id) => { let go; const wait = new Promise((r) => { go = r; }); held.set(id, { wait, go }); }, letGo = async (id) => { held.get(id).go(); held.delete(id); await settle(); };
const settle = async () => { for (let i = 0; i < 8; i++) { await new Promise((r) => setImmediate(r)); } };
const { S, loc, loadMeasured, windFor, airTempFor } = await import('../src/store.js');
const forget = () => { S.measured.wind = {}; S.measured.temp = {}; sessionStorage.clear(); calls = []; down.clear(); quiet.clear(); };
const PLACE = { brooklyn: ['Brooklyn Bridge', 40.706, -73.9977], haverstraw: ['Haverstraw', 41.19, -73.95], tarrytown: ['Tarrytown', 41.07, -73.88], jamaica: ['Jamaica Bay', 40.617, -73.835], montauk: ['Montauk', 41.07, -71.96], bear: ['Bear Mountain', 41.32, -73.98], stamford: ['Stamford', 41.02, -73.54], offshore: ['Offshore', 40.2, -72.6] };
const go = (k) => { const [name, lat, lon] = PLACE[k]; S.focus = { kind: 'water', id: k, name, lat, lon }; return loadMeasured(loc()); };
const wind = () => { const m = windFor(loc()); return m && m.rows ? `${m.name} ${Math.round(m.latest.kt)}` : m; }, air = () => { const m = airTempFor(loc()); return m && m.rows ? m.name : m; };

// ---------- the trip, every station answering ----------
const W = 'Westchester County Airport', HOME = ['brooklyn', 'The Battery 11', 'Central Park'];
const TRIP = [HOME, ['haverstraw', W + ' 17', W], ['tarrytown', W + ' 17', W], ['jamaica', 'JFK Airport 16', 'JFK Airport'], ['montauk', 'Montauk 21', 'Montauk Airport'], ['bear', 'Stewart Airport 18', 'Stewart Airport'], ['stamford', W + ' 17', W], ['offshore', 'none', 'none'], HOME];
for (const [k, w, a] of TRIP) { await go(k); await settle(); check(`${PLACE[k][0]}: wind ${w}, air temperature ${a}`, wind() === w && air() === a, [wind(), air()]); }
forget(); await go('offshore'); await settle(); check('a place with no station near enough asks none', calls.length === 0, calls);
for (const k in PLACE) for (const f of [windFor, airTempFor]) { S.focus = { lat: PLACE[k][1], lon: PLACE[k][2] }; const m = f(loc()); check(`${PLACE[k][0]}: nothing from over 15 nautical miles`, !m || !m.rows || m.dist <= 15, m); }

// ---------- slow answers ----------
forget(); hold('8518750'); hold('KNYC'); const first = go('brooklyn'); await settle();
check('still waiting: no measurement, and not "none"', wind() === undefined && air() === undefined, [wind(), air()]);
go('haverstraw'); await settle(); await letGo('8518750'); await letGo('KNYC'); await first;
check('a late answer for Brooklyn Bridge is not shown at Haverstraw', wind() === W + ' 17' && air() === W, [wind(), air()]);
const n = calls.length; await go('brooklyn'); await settle(); check('back at Brooklyn Bridge it is there, and is not asked for again', wind() === 'The Battery 11' && calls.length === n, [wind(), calls]);
forget(); hold('KJFK'); go('jamaica'); await settle(); S.measured.wind['8530973'] = { tried: Date.now(), ok: true, rec: { id: '8530973', rows: [], latest: { kt: 1 } } };
check('a farther choice is not shown before the first one has answered', wind() === undefined, wind()); await letGo('KJFK'); check('then the first one shows', wind() === 'JFK Airport 16', wind());

// ---------- a station that stopped hours ago ----------
forget(); quiet.add('KHPN'); await go('tarrytown'); await settle(); check('the nearest has been silent for 5 hours: the next one is asked, and this one is not shown', calls.includes('KTEB') && wind() === false, [wind(), calls]);
forget(); await go('brooklyn'); await settle(); check('Central Park is never used for wind', !('KNYC' in S.measured.wind) && 'KNYC' in S.measured.temp, Object.keys(S.measured.wind));

forget(); SPEED.KSWF = 0; await go('bear'); await settle(); { const m = windFor(loc()); check('calm has no direction', m.latest.kt === 0 && m.latest.dir === null && m.rows.every((r) => r.dir === null), m); } SPEED.KSWF = 18;

// ---------- failed answers ----------
forget(); down.add('8518750'); await go('brooklyn'); await settle(); check('the nearest is silent: the next one, and it says who is silent', wind() === 'Robbins Reef 12' && windFor(loc()).notReporting.join() === 'The Battery', windFor(loc()));
forget(); for (const id in SPEED) down.add(id); await go('brooklyn'); await settle(); check('none answers: unavailable, not "none" and not zero', wind() === false && air() === false, [wind(), air()]);
await go('offshore'); await settle(); check('offshore it is "none", whatever failed elsewhere', wind() === 'none', wind());
down.clear(); sessionStorage.clear(); await go('brooklyn'); await loadMeasured(loc(), true); await settle(); check('asked again after a failure: it comes back', wind() === 'The Battery 11' && air() === 'Central Park', [wind(), air()]);
for (const id in SPEED) down.add(id); for (const k of ['wind', 'temp']) for (const m of Object.values(S.measured[k])) m.tried = 0; sessionStorage.clear(); await loadMeasured(loc()); await settle();
check('a station that falls silent keeps what it measured today', wind() === 'The Battery 11', wind());
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);
