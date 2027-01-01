/** Measured wind and air temperature belong to their station, and count only within 15 nautical miles of the water in view (owner, Dec 31). The
 *  app's own data code runs here against made-up NOAA and NWS answers: fast, slow and failed ones, while the place in view changes. No network
 *  and no browser. Usage: node tests/measured_nearby_test.mjs */
import { registerHooks } from 'node:module';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
let fails = 0; const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), clear: () => m.clear() }; };
Object.assign(globalThis, { innerWidth: 390, addEventListener() {}, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f), __mwtPlace: 'pier-4-beach' });
globalThis.document = { visibilityState: 'hidden', addEventListener() {}, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });

const SPEED = { 8518750: 11, 8530973: 12, 8531680: 13, 8516945: 14, KLGA: 15, KJFK: 16 }, gmt = (t) => new Date(t).toISOString().slice(0, 16).replace('T', ' ');
const held = new Map(), down = new Set(); let calls = []; // held: a station whose answer waits until it is let go
globalThis.fetch = async (url) => {
  const id = (/station=(\d+)/.exec(url) || /stations\/(K\w+)\//.exec(url) || [])[1]; if (!id || !(id in SPEED)) return { ok: false, status: 404 };
  calls.push(id); if (held.has(id)) await held.get(id).wait; if (down.has(id)) return { ok: false, status: 404 };
  const t = Date.now() - 6 * 60e3, body = /^K/.test(id) ? { features: [{ properties: { timestamp: new Date(t).toISOString(), windSpeed: { value: SPEED[id] / 0.539957 }, temperature: { value: SPEED[id] } } }] } : { data: [{ t: gmt(t), s: String(SPEED[id]), d: '200', g: '20' }] };
  return { ok: true, status: 200, json: async () => body };
};
const hold = (id) => { let go; const wait = new Promise((r) => { go = r; }); held.set(id, { wait, go }); }, letGo = async (id) => { held.get(id).go(); held.delete(id); await settle(); };
const settle = async () => { for (let i = 0; i < 8; i++) { await new Promise((r) => setImmediate(r)); } };
const { S, loc, loadMeasured, windFor, airTempFor } = await import('../src/store.js');
const forget = () => { S.measured.wind = {}; S.measured.temp = {}; sessionStorage.clear(); calls = []; down.clear(); };
const PLACE = { brooklyn: ['Brooklyn Bridge', 40.706, -73.9977], haverstraw: ['Haverstraw', 41.19, -73.95], tarrytown: ['Tarrytown', 41.07, -73.88], jamaica: ['Jamaica Bay', 40.617, -73.835], montauk: ['Montauk', 41.07, -71.96], bear: ['Bear Mountain', 41.32, -73.98], stamford: ['Stamford', 41.02, -73.54] };
const go = (k) => { const [name, lat, lon] = PLACE[k]; S.focus = { kind: 'water', id: k, name, lat, lon }; return loadMeasured(loc()); };
const wind = () => { const m = windFor(loc()); return m && m.rows ? `${m.name} ${Math.round(m.latest.kt)}` : m; }, air = () => { const m = airTempFor(loc()); return m && m.rows ? m.name : m; };

// ---------- the trip, every station answering ----------
const TRIP = [['brooklyn', 'The Battery 11', 'LaGuardia Airport'], ['haverstraw', 'none', 'none'], ['tarrytown', 'none', 'none'], ['jamaica', 'The Battery 11', 'JFK Airport'], ['montauk', 'none', 'none'], ['bear', 'none', 'none'], ['stamford', 'none', 'none'], ['brooklyn', 'The Battery 11', 'LaGuardia Airport']];
for (const [k, w, a] of TRIP) { await go(k); await settle(); check(`${PLACE[k][0]}: wind ${w}, air temperature ${a}`, wind() === w && air() === a, [wind(), air()]); }
forget(); for (const k of ['haverstraw', 'tarrytown', 'montauk', 'bear', 'stamford']) await go(k); await settle(); check('a place with no station near enough asks none', calls.length === 0, calls);
for (const k in PLACE) for (const f of [windFor, airTempFor]) { S.focus = { lat: PLACE[k][1], lon: PLACE[k][2] }; const m = f(loc()); check(`${PLACE[k][0]}: nothing from over 15 nautical miles`, !m || !m.rows || m.dist <= 15, m); }

// ---------- slow answers ----------
forget(); hold('8518750'); hold('KLGA'); const first = go('brooklyn'); await settle();
check('still waiting: no measurement, and not "none"', wind() === undefined && air() === undefined, [wind(), air()]);
go('haverstraw'); await settle(); await letGo('8518750'); await letGo('KLGA'); await first;
check('a late answer for Brooklyn Bridge is not shown at Haverstraw', wind() === 'none' && air() === 'none', [wind(), air()]);
const n = calls.length; await go('brooklyn'); await settle(); check('back at Brooklyn Bridge it is there, and is not asked for again', wind() === 'The Battery 11' && calls.length === n, [wind(), calls]);
forget(); hold('8518750'); go('jamaica'); await settle(); S.measured.wind.KJFK = { tried: Date.now(), ok: true, rec: { id: 'KJFK', rows: [], latest: { kt: 1 } } };
check('a farther choice is not shown before the first one has answered', wind() === undefined, wind()); await letGo('8518750'); check('then the first one shows', wind() === 'The Battery 11', wind());

// ---------- failed answers ----------
forget(); down.add('8518750'); await go('brooklyn'); await settle(); check('the nearest is silent: the next one, and it says who is silent', wind() === 'Robbins Reef 12' && windFor(loc()).notReporting.join() === 'The Battery', windFor(loc()));
forget(); for (const id in SPEED) down.add(id); await go('brooklyn'); await settle(); check('none answers: unavailable, not "none" and not zero', wind() === false && air() === false, [wind(), air()]);
await go('montauk'); await settle(); check('at Montauk it is "none", whatever failed elsewhere', wind() === 'none', wind());
down.clear(); sessionStorage.clear(); await go('brooklyn'); await loadMeasured(loc(), true); await settle(); check('asked again after a failure: it comes back', wind() === 'The Battery 11' && air() === 'LaGuardia Airport', [wind(), air()]);
for (const id in SPEED) down.add(id); for (const k of ['wind', 'temp']) for (const m of Object.values(S.measured[k])) m.tried = 0; sessionStorage.clear(); await loadMeasured(loc()); await settle();
check('a station that falls silent keeps what it measured today', wind() === 'The Battery 11', wind());
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);
