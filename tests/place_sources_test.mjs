// Sources named on a place card. Only a source the owner has approved may be named or linked, so a name that was
// taken out cannot come back with the next update of the data. To add a source, get the owner's yes, then add it here.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const V = JSON.parse(read('../src/data/verify.json')), page = read('../index.html');
let n = 0; const ok = (what, fn) => { fn(); n++; console.log('PASS', what); };

const NAMES = ['Bronx River Alliance', 'Brooklyn Bridge Park', 'Gowanus Dredgers', 'Hudson River Park', 'Hunters Point Parks Conservancy', 'NYC Ferry', 'NYC Ferry for ferry context',
  'National Park Service', 'New York State', 'local operator + NYC Parks context', 'park partner citing current park access', 'statewide water-trail directory'];
const HOSTS = ['apps.cio.ny.gov', 'bronxriver.org', 'brooklynbridgepark.org', 'empirestatewatertrail.org', 'gowanusdredgers.org', 'home.nps.gov', 'hudsonriverpark.org', 'www.ferry.nyc',
  'www.hunterspointparks.org', 'www.nps.gov', 'www.pelhambaypark.org', 'www.redhookboaters.org'];
const rows = Object.entries(V), host = (u) => new URL(u).hostname;

ok('every source named on a place card is on the approved list', () => { const bad = rows.filter(([, v]) => v.by && !NAMES.includes(v.by)).map(([id, v]) => `${id}: ${v.by}`); assert.deepEqual(bad, []); });
ok('every source link on a place card goes to an approved site', () => { const bad = rows.filter(([, v]) => v.url && !HOSTS.includes(host(v.url))).map(([id, v]) => `${id}: ${host(v.url)}`); assert.deepEqual(bad, []); });
ok('a place with no named source has no link either', () => { assert.deepEqual(rows.filter(([, v]) => !v.by && v.url).map(([id]) => id), []); });
ok('a verified place keeps its status and the date it was checked', () => { const v = V['pier-4-beach']; assert.equal(v.status, 'Verified current'); assert.match(v.asOf, /^\d{4}-\d\d-\d\d$/); assert.equal(v.by, ''); assert.equal(v.url, ''); });
ok('the built page carries the same sources, and no others', () => {
  const built = [...page.matchAll(/status:"([^"]*)",asOf:"([^"]*)",by:"([^"]*)",url:"([^"]*)"/g)].map((m) => m.slice(1).join('|')).sort();
  assert.deepEqual(built, rows.map(([, v]) => [v.status, v.asOf, v.by, v.url].join('|')).sort());
});
console.log(`${n} passed`);
