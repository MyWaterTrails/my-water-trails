/** Coast Guard notices for water outside the harbor: a notice is near wherever it is, one whose distance is not known says so, and "no
 *  notices" is never said about water the notices are not about (review of Dec 29, 2026: New Haven read "No active Coast Guard notices"
 *  with one there). The app's own code with notices worded like the real ones of that day. Usage: node tests/notices_outside_test.mjs */
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${readFileSync(new URL(url), 'utf8')}` }; } });
let fails = 0;
const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
Object.assign(globalThis, { innerWidth: 390, addEventListener() {}, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f) });
globalThis.document = { visibilityState: 'visible', addEventListener() {}, querySelector: () => null };
globalThis.fetch = async () => ({ ok: false, status: 404 });
const { readNotice, sortNotices, covered, locate } = await import('../src/data/uscg.js');
const { AID_AT, AID_FAR } = await import('../src/data/aidPlaces.js');
const { S, PLACES, noticesNearby } = await import('../src/store.js');

const T = Date.parse('2026-12-29T21:30:00Z'), NY = 'Sector New York', LIS = 'Sector Long Island Sound';
const aid = (number, area, place, aids, llnr, more = '') => ({ id: `bnm:${number}`, kind: 'aid-to-navigation', number: `BNM ${number}`, area, place, title: aids.length > 1 ? `${aids.length} aids to navigation` : aids[0], aids, issued: '2026-12-28T15:00:00Z',
  text: `AID NAME: ${aids.join(', ').toUpperCase()} LLNR: ${llnr} NARRATIVE: REPORT NOT VERIFIED. OFF STATION. ${more}` });
const bridge = (number, place, text) => ({ id: `bnm:${number}`, kind: 'bridge', number: `BNM ${number}`, area: NY, place, title: 'Bridge', aids: [], issued: '2026-12-28T15:00:00Z', text });
const RAW = [aid('0318-26', LIS, 'Long Island Sound - New Haven Harbor - West Haven Channel', ['West Haven Channel Buoy 7'], '24255'),
  aid('0293-26', LIS, 'Long Island Sound - Port Jefferson And Mount Sinai Harbors', ['Port Jefferson Harbor Entrance Lighted Buoy 1'], '26130'),
  aid('0282-26', LIS, 'New York - Block Island Sound To Gardiners Bay - Race Rock Light', ['Race Rock Light'], '19815'),
  aid('0593-26', NY, 'Shrewsbury River - New Jersey', ['Shrewsbury River Channel Lighted Buoy 18'], '35830'),
  aid('0556-26', NY, 'Peekskill Bay', ['Peekskill Bay South Channel Buoy 2'], '37950'),
  aid('0574-26', NY, 'Hudson River', ['Hudson River Lighted Buoy 158'], '38690'),
  aid('0596-26', NY, 'Hudson River - New York', ['Hudson River Lighted Buoy 87'], '35855'), // the real notice printed another district's number
  bridge('0581-26', 'Ny - Hudson River', "Newburgh-Beacon Bridge's navigation lights on the north side are out of service."),
  bridge('0700-26', 'Hudson River', 'The Tappan Zee Bridge navigation lights are out of service.')];
const items = RAW.map(readNotice), ids = (l) => l.map((x) => x.id.slice(4, 8)).sort().join(' '), at = (lat, lon) => { const g = sortNotices(items, { lat, lon }, T); return { near: ids(g.near), unplaced: ids(g.unplaced), afar: ids(g.afar), rest: ids(g.rest), side: g.side }; };
const is = (name, lat, lon, near, afar = '') => { const g = at(lat, lon); check(name, g.near === near && g.afar === afar && !g.unplaced, g); };

is('New Haven: its buoy is near', 41.27, -72.92, '0318');
is('Port Jefferson: its buoy is near', 40.965, -73.09, '0293');
is('Race Rock: its light is near', 41.243, -72.047, '0282');
is('Montauk Harbor: none near, and the app can say so', 41.07, -71.935, '');
is('Stamford: none near, and the app can say so', 41.01, -73.54, '');
is('Sandy Hook, Highlands: the Shrewsbury River buoy is near', 40.396, -73.98, '0593');
is('Peekskill Bay: its buoy is near; the bridges up and down the river have a position, and are too far', 41.283, -73.945, '0556');
is('Dobbs Ferry: the Tappan Zee Bridge is near, and nothing from far up the river is shown', 41.015, -73.885, '0700');
is('Beacon: the Newburgh-Beacon Bridge is near', 41.505, -73.99, '0581');
is('Kingston: what is up the river is shown, distance not known', 41.92, -73.96, '', '0574 0596');
is('Troy: the same, on the Hudson side and not the Sound side', 42.73, -73.69, '', '0574 0596');
check('a number that belongs to other water places nothing', !locate(RAW[6]).pts && locate(RAW[6]).sure === false, locate(RAW[6]));
check('the same number under the right name does', locate({ ...RAW[3], text: 'LLNR: 35845', aids: ['Shrewsbury River Channel Buoy 22'] }).pts?.[0]?.join() === '40.368,-73.976', locate({ ...RAW[3], text: 'LLNR: 35845' }));
const by = (place, name, llnr = '') => locate({ kind: 'aid-to-navigation', area: NY, place, title: name, aids: [name], text: `AID NAME: ${name.toUpperCase()} ${llnr && `LLNR: ${llnr}`} OFF STATION.` });
check('a new number between two neighbors in the list is placed between them, and says it is rough', by('Peekskill Bay', 'New Light', '37952').rough === true && Math.abs(by('Peekskill Bay', 'New Light', '37952').pts[0][0] - 41.283) < 0.02, by('Peekskill Bay', 'New Light', '37952'));
check('one past the end of the list is not', by('Hudson River', 'New Light', '39000').outside === true, by('Hudson River', 'New Light', '39000'));
check('the last numbered buoy with a position, and the first without', by('Hudson River', 'Hudson River Buoy 58').pts?.[0]?.[0] === 41.594 && by('Hudson River', 'Hudson River Buoy 60').outside === true, by('Hudson River', 'Hudson River Buoy 60'));
const harbor = PLACES.map((p) => ({ p: p.name, g: sortNotices(items, p, T) })).filter(({ g }) => g.near.length || g.unplaced.length || g.afar.length || g.rest.length !== items.length);
check(`all ${PLACES.length} launches and landings read as before: these are in the rest of the region`, !harbor.length, harbor.map((x) => x.p));

for (const [name, lat, lon, yes] of [['New York Harbor', 40.7, -73.965, true], ['Sandy Hook Bay', 40.445, -74.05, true], ['Troy', 42.73, -73.69, true], ['New Haven', 41.27, -72.92, true], ['Montauk Point', 41.07, -71.84, true], ['Fire Island Inlet', 40.62, -73.3, true],
  ['Barnegat Bay', 39.9, -74.12, false], ['Long Branch, where the sector ends within 5 miles', 40.305, -73.97, false], ['Newport, RI', 41.48, -71.33, false], ['Boston', 42.35, -71.03, false], ['Lake Champlain', 44.5, -73.3, false]]) check(`${name}: ${yes ? 'covered' : 'not covered'}`, covered({ lat, lon }) === yes);

// ---------- the count ----------
const count = (lat, lon, zone = null) => { const p = { kind: 'water', id: 'w', lat, lon }, k = lat.toFixed(3) + ',' + lon.toFixed(3); S.mzone[k] = zone && { id: zone }; S.mz[k] = null; S.cg = { items, checked: T, bySource: [T, T], missing: false };
  S.near[`w`] = { list: [], at: Date.now(), missed: false }; return noticesNearby(p); };
S.alerts = []; S.alertsAt = Date.now();
check('New Haven counts its notice', count(41.27, -72.92, 'ANZ335') === 1, count(41.27, -72.92, 'ANZ335')); check('and with its zone not known, a dash', count(41.27, -72.92) === 'unknown', count(41.27, -72.92));
check('Kingston: a dash, not zero', count(41.92, -73.96) === 'unknown', count(41.92, -73.96));
check('Barnegat Bay: a dash, not zero', count(39.9, -74.12) === 'unknown', count(39.9, -74.12));
check('Stamford: zero, since it is known', count(41.01, -73.54) === 0, count(41.01, -73.54));

// ---------- the tables ----------
const nums = (t) => t.split('|').map((x) => x.split(' ')[0]), a = nums(AID_AT), f = nums(AID_FAR);
check('no number is in both tables or twice in one', new Set([...a, ...f]).size === a.length + f.length, [a.length, f.length]);
check('every position is in the water of the notices', AID_FAR.split('|').every((x) => { const [, la, lo] = x.split(' ').map(Number); return la >= 300 && la <= 1760 && lo >= 1770 && lo <= 4520; }));
console.log(fails ? `${fails} FAILED` : 'ALL PASS'); process.exit(fails ? 1 : 0);
