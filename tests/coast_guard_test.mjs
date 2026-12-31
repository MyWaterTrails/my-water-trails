/** Coast Guard notices: how each is read, worded, placed and timed, and what is shown when a check is late or fails.
 *  Uses 20 real notices from the file of Dec 27, 2026 with every reporter replaced by a made-up name and number, and the app's
 *  own code with a clock the test moves. No network, no browser and nothing to install. Usage: node tests/coast_guard_test.mjs */
import { registerHooks } from 'node:module';
import { mock } from 'node:test';
import { readFileSync } from 'node:fs';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${readFileSync(new URL(url), 'utf8')}` }; } });

let fails = 0;
const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const FILE = JSON.parse(readFileSync(new URL('./fixtures/coast-guard-notices.json', import.meta.url), 'utf8'));
const MIN = 60e3, MADE = Date.parse(FILE.generated), T0 = MADE + 20 * MIN;
mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'], now: T0 });
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
const listen = () => {};
Object.assign(globalThis, { innerWidth: 390, addEventListener: listen, location: { search: '', hash: '' }, localStorage: box(), sessionStorage: box(), requestAnimationFrame: (f) => queueMicrotask(f) });
globalThis.document = { visibilityState: 'visible', addEventListener: listen, querySelector: () => null };
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });
const net = { file: FILE, calls: 0, alerts: [] };
globalThis.fetch = async (url) => {
  const json = (b) => ({ ok: true, status: 200, json: async () => structuredClone(b) });
  if (url.includes('notices-data')) { net.calls++; return net.file ? json(net.file) : { ok: false, status: 404 }; }
  if (url.includes('r2.dev/notices.json')) { net.liveCalls = (net.liveCalls || 0) + 1; return net.live ? json(net.live) : { ok: false, status: 404 }; }
  if (url.includes('/alerts/active')) return json({ features: net.alerts });
  return { ok: false, status: 404 };
};
const settle = async () => { for (let i = 0; i < 400; i++) await Promise.resolve(); await new Promise((r) => setImmediate(r)); for (let i = 0; i < 400; i++) await Promise.resolve(); };
const pass = async (ms) => { for (let d = 0; d < ms; d += 30e3) { mock.timers.tick(30e3); await settle(); } };

const { HARBOR } = await import('../src/places.js');
const { S, PLACES, loadCoastGuard, loadAlerts, noticesNearby, cgNear, placeById } = await import('../src/store.js');
const { readFile, readNotice, noticeNow, sortNotices, checkedAt, locate } = await import('../src/data/uscg.js');
const items = readFile(FILE).items, at = (s) => Date.parse(s), one = (id) => items.find((x) => x.id === id), raw = (id) => FILE.notices.find((x) => x.id === id);
const ids = (l) => l.map((x) => x.id.replace(/^\w+:/, '')).sort().join(' '), PIER4 = placeById['pier-4-beach'];

// ---------- 1. Pier 66 ----------
const p66 = one('fr:2026-09145'), n66 = noticeNow(p66, T0);
check('Pier 66: red, in effect, through Jan 20, 2029', n66.level === 'warn' && n66.when[0] === 'In effect now · through Sat, Jan 20, 2029', n66);
check('Pier 66: the exception for human-powered vessels is on the card', /human-powered vessels going directly to or from the Pier 66 area/.test(p66.exception), p66.exception);
check('Pier 66: gone after Jan 20, 2029', noticeNow(p66, at('2029-01-21T05:00:00Z')).gone && !noticeNow(p66, at('2029-01-21T04:58:00Z')).gone);

// ---------- 2. New Year's fireworks ----------
const fw = one('bnm:0609-26'), before = noticeNow(fw, T0), during = noticeNow(fw, at('2027-01-01T05:00:00Z'));
check('fireworks before: amber, both dates in full', before.level === 'adv' && before.when.join(' / ') === 'Starts Thu, Dec 31, 11:59 PM / Ends Fri, Jan 1, 12:30 AM', before);
check('fireworks before: 720 yards of the barge', /within 720 yards of the fireworks barge/.test(fw.sum), fw.sum);
check('fireworks during: red, No entry', during.level === 'warn' && during.title === 'No entry: fireworks near Chelsea Piers' && /^In effect now · ends Fri, Jan 1, 12:30 AM$/.test(during.when[0]), during);
check('fireworks one second before the start: still amber', noticeNow(fw, at(fw.starts) - 1000).level === 'adv');
check('fireworks after: gone at 12:30 AM', noticeNow(fw, at(fw.ends)).gone && !noticeNow(fw, at(fw.ends) - 1000).gone);
const vague = readNotice({ ...raw('bnm:0609-26'), starts: null, ends: null, message_ends: null, time_confirmed: false, text: 'CALL PAT EXAMPLE 212-555-0100. SAFETY ZONE ON DECEMBER 31, 2026, FROM 11:59 PM UNTIL 12:30 AM. PAT EXAMPLE AT 212-555-0100' }), vn = noticeNow(vague, T0);
check('hours not read: said, never guessed, and quoted', vn.unsure && !vn.when.length && vn.level === 'adv' && vn.title === 'No entry: fireworks safety zone, Hudson River' && vn.sum === 'No entry while the zone is in effect. We could not confirm the hours, so read the notice before you go.' && vague.quote === 'on December 31, 2026, from 11:59 pm until 12:30 am', [vn, vague.quote]);

// a zone that has started and gives no end, one with neither, and one that is only sometimes enforced
const zone = (o) => readNotice({ id: 'bnm:0700-26', kind: 'zone', title: 'Safety Zone', place: 'East River', area: '', issued: '2026-12-26T15:00:00Z', text: 'SAFETY ZONE. ENTRY IS PROHIBITED.', no_entry: true, time_confirmed: true, starts: null, ends: null, message_ends: null, ...o });
const open1 = noticeNow(zone({ starts: '2026-12-26T15:00:00Z' }), T0);
check('started, no end given: red, No entry, and says there is no end', open1.level === 'warn' && open1.title === 'No entry: safety zone, East River' && open1.sum === 'Stay out unless the Coast Guard authorizes entry.' && open1.when.join(' / ') === 'In effect since Sat, Dec 26, 10:00 AM / No end time given', open1);
const open2 = noticeNow(zone({ starts: '2026-12-31T15:00:00Z' }), T0);
check('not started, no end given: amber, with its start', open2.level === 'adv' && open2.when.join(' / ') === 'Starts Thu, Dec 31, 10:00 AM / No end time given', open2);
check('no start and no end: never called in effect', noticeNow(zone({}), T0).level === 'adv' && !/in effect/i.test(noticeNow(zone({}), T0).when.join()), noticeNow(zone({}), T0));
const some = noticeNow(zone({ starts: '2026-12-01T15:00:00Z', checks: ['enforced_part_time'] }), T0);
check('part-time zone with no end: amber, no made-up date', some.level === 'adv' && some.when[0] === 'Since Tue, Dec 1 · enforced only during the work', some);
check('a distance is kept while it is red', during.sum === 'No entry within 720 yards of the fireworks barge unless the Coast Guard authorizes it.', during.sum);
check('dates that cannot be read are not dates', !/Invalid|NaN|1969|1970/.test(JSON.stringify(noticeNow(zone({ starts: 'soon', ends: 'later', issued: null }), T0))), noticeNow(zone({ starts: 'soon', ends: 'later', issued: null }), T0));

// a date with no hour is that day in New York, summer and winter
for (const [name, d, first, last] of [['winter', '2027-01-15', '2027-01-15T05:00:00Z', '2027-01-16T04:59:00Z'], ['summer', '2027-07-04', '2027-07-04T04:00:00Z', '2027-07-05T03:59:00Z'], ['the day clocks change', '2027-03-14', '2027-03-14T05:00:00Z', '2027-03-15T03:59:00Z']]) {
  const z = zone({ starts: d, ends: d });
  check(`a date only, ${name}: from midnight through 11:59 PM New York time`, noticeNow(z, at(first)).level === 'warn' && noticeNow(z, at(first) - 1000).level === 'adv' && !noticeNow(z, at(last) - 1000).gone && noticeNow(z, at(last)).gone, [noticeNow(z, at(first)), noticeNow(z, at(last) - 1000)]);
}
check('a date only: the card names that day, not the one before or after', noticeNow(zone({ starts: '2027-07-04', ends: '2027-07-05' }), T0).when.join(' / ') === 'Starts Sun, Jul 4, 12:00 AM / Ends Mon, Jul 5, 11:59 PM', noticeNow(zone({ starts: '2027-07-04', ends: '2027-07-05' }), T0).when);

// ---------- 3. other cards ----------
const T = (id) => one(id).title, U = (id) => one(id).sum;
check('light out', T('bnm:0614-26') === 'Poorhouse Flats Range Rear Light out', T('bnm:0614-26'));
check('not verified is said', /not yet verified/.test(U('bnm:0573-26')) && /^Confirmed off station/.test(U('bnm:0557-26')), [U('bnm:0573-26'), U('bnm:0557-26')]);
check('LB reads Lighted Buoy, RC stays RC', T('bnm:0586-26') === 'Ambrose Channel Lighted Buoy 10 off station' && T('bnm:0548-26') === 'Runway Channel Junction Lighted Buoy RC out', [T('bnm:0586-26'), T('bnm:0548-26')]);
check('winter removals are not faults', T('bnm:0569-26') === '6 buoys and lights, Hudson River: removed for the winter', one('bnm:0569-26'));
check('bridges: blue, named, no claim about passage', noticeNow(one('bnm:0566-26'), T0).level === 'inf' && T('bnm:0566-26') === 'Pulaski Bridge out of service' && !/kayak|pass/i.test(U('bnm:0566-26')), one('bnm:0566-26'));
check('bridge lights', T('bnm:0581-26') === 'Newburgh-Beacon Bridge lights out' && T('bnm:0604-26') === 'Raritan River Draw Bridge out of service', [T('bnm:0581-26'), T('bnm:0604-26')]);
const bridge = (text, place = '') => readNotice({ id: 'bnm:1', kind: 'bridge', place, text }), dead = bridge('1. The Greenpoint Ave Bridge is currently stuck in the down position. No ETR at this time.', 'Newtown Creek');
check('a stuck bridge is not called out of service', dead.title === 'Greenpoint Avenue Bridge stuck in the down position' && !/out of service/.test(dead.sum) && dead.sure, dead);
const two = bridge('Due to forecasted high winds the Spuyten Duyvil Railroad Bridge, over the Harlem River in Manhattan, NY and the Pelham Bay Railroad Bridge, over the Hutchinson River in Bronx, NY will remain in the closed position from 1:00 a.m. to 8:00 p.m.', 'New York City');
check('two bridges in one notice: both named and placed', two.title === 'Spuyten Duyvil Railroad Bridge and Pelham Bay Railroad Bridge stay closed' && two.pts.length === 2, two);
check('a bridge notice the app cannot read says only that there is one', bridge('ACME BRIDGE WORK', 'Harlem River').title === 'Bridge: new notice, Harlem River', bridge('ACME BRIDGE WORK', 'Harlem River'));
check('a radius in feet keeps its unit', /within 1,000 feet of the fireworks barge/.test(readNotice({ ...raw('bnm:0609-26'), text: 'BARGE-BASED FIREWORKS DISPLAY. ALL WATERS WITHIN A 1,000-FOOT RADIUS OF THE BARGE' }).sum));
check('part-time zone: amber, says so', noticeNow(one('fr:2026-23567'), T0).level === 'adv' && /enforced only during the work/.test(noticeNow(one('fr:2026-23567'), T0).when[0]), noticeNow(one('fr:2026-23567'), T0));
check('a notice with its own end time leaves the list then', noticeNow(one('bnm:0316-26'), at('2026-12-29T00:42:00Z')).gone && !noticeNow(one('bnm:0316-26'), T0).gone);
check('no reporter, phone number or email anywhere', !/example|\d{3}[-. )]+\d{3}[-. ]\d{4}|@/i.test(JSON.stringify(items)));
check('View notice links go only to the official sites', items.every((x) => !x.url || /^https:\/\/(content\.govdelivery\.com|public\.govdelivery\.com|www\.federalregister\.gov)\//.test(x.url)) && readNotice({ ...raw('bnm:0614-26'), url: 'https://example.com/x' }).url === null);

// ---------- the notice's own words ----------
const { noticeLines, LEFT_OUT } = await import('../src/data/noticeText.js');
const flat = (t) => t.replace(/\s+/g, ' ').trim(), bnm = FILE.notices.filter((n) => n.id.startsWith('bnm:'));
check('every Coast Guard notice can be read in its card', items.every((x) => x.text.length > 0));
check('every line is the notice\'s own words in order, apart from what was left out', bnm.every((n) => {
  const full = flat(n.text); let from = 0;
  return one(n.id).text.every((l) => l.split(LEFT_OUT).every((x) => { const w = x.trim().replace(/^POC:$/, 'POC'), i = full.indexOf(w, from); if (i < 0) return false; from = i + w.length; return true; }));
}), bnm.filter((n) => !one(n.id).text.every((l) => l.split(LEFT_OUT).every((x) => flat(n.text).includes(x.trim())))).map((n) => one(n.id).text));
check('a notice with no reporter is not changed at all', bnm.filter((n) => !/narrative|poc|example/i.test(n.text)).every((n) => one(n.id).text.join(' ') === flat(n.text)));
check('numbered lines stand apart', one('bnm:0557-26').text.length === 6 && one('bnm:0557-26').text.every((l, i) => l.startsWith(`${i + 1}.`)), one('bnm:0557-26').text);
for (const [name, line, want] of [
  ['a name with an initial', '5. NARRATIVE: REPORTED BY PAT A. ROCK. BUOY IS OFF STATION / NOT VERIFIED', '5. NARRATIVE: REPORTED BY [contact left out]. BUOY IS OFF STATION / NOT VERIFIED'],
  ['a name before "reported"', '4. NARRATIVE: PAT EXAMPLE REPORTED THE LIGHT IS OUT (UNVERIFIED).', '4. NARRATIVE: [contact left out] REPORTED THE LIGHT IS OUT (UNVERIFIED).'],
  ['a first name only', '4. Narrative: Reported by Pat Not Verified.', '4. Narrative: Reported by [contact left out] Not Verified.'],
  ['a title and a surname that is also a word', '4. NARRATIVE: MR. GREEN REPORTS THE BUOY MISSING', '4. NARRATIVE: [contact left out] REPORTS THE BUOY MISSING'],
  ['a vessel and its phone', '5. NARRATIVE: REPORT NOT VERIFIED R/S TUG PAT EXAMPLE 212-555-0100', '5. NARRATIVE: REPORT NOT VERIFIED [contact left out]'],
  ['a phone with no marks', '4. NARRATIVE: 2125550100 PAT EXAMPLE REPORTS LIGHT OUT', '4. NARRATIVE: [contact left out] REPORTS LIGHT OUT'],
  ['a point of contact', '8. POC: BM1 PAT EXAMPLE (212) 555-0100', '8. POC: [contact left out]'],
  ['an office is not a person', '5. NARRATIVE: REPORT NOT VERIFIED (REPORTED BY CG STA NY)', '5. NARRATIVE: REPORT NOT VERIFIED (REPORTED BY CG STA NY)'],
  ['the Captain of the Port is not a person', 'VESSELS MAY NOT ENTER UNLESS AUTHORIZED BY THE CAPTAIN OF THE PORT', 'VESSELS MAY NOT ENTER UNLESS AUTHORIZED BY THE CAPTAIN OF THE PORT']]) {
  check(`left out: ${name}`, noticeLines(line).join(' ') === want, noticeLines(line));
}
const mail = noticeLines('CONTACT PAT EXAMPLE AT 212-555-0100 OR PAT@EXAMPLE.COM BEFORE ENTERING THE SAFETY ZONE').join(' ');
check('left out: a name, phone and email in the middle of a notice', !/pat|example|555|@/i.test(mail) && /BEFORE ENTERING THE SAFETY ZONE$/.test(mail), mail);
check('no text: nothing to open, and no error', noticeLines(null).length === 0 && noticeLines('  ').length === 0);

// ---------- the closed card: what, when and where in the notice's own words (owner, Dec 30) ----------
const { namedPlace } = await import('../src/data/named.js');
check('what and where in the title', noticeNow(fw, T0).title === 'Fireworks near Chelsea Piers', fw.title);
check('one line says stay out and when, overnight on its first day', before.brief === 'No entry Thu, Dec 31, 11:59 PM to 12:30 AM' && during.brief === 'In effect now · ends Fri, Jan 1, 12:30 AM', [before.brief, during.brief]);
const nye = readNotice({ id: 'bnm:0619-26', kind: 'zone', title: 'Safety Zone', place: 'New York, Ny - Hudson River', area: 'Sector New York', number: 'BNM 0619-26', no_entry: true, time_confirmed: true, points: [], starts: '2027-01-01T04:15:00Z', ends: '2027-01-01T04:45:00Z', checks: [],
  text: 'DRONE DISPLAY SAFETY ZONE. THE DRONE DISPLY WILL BE IN APPROXIMATE POSITION 40° 76’ 84” N, 74° 18’ 72” W AND THE SAFETY ZONE ENCOMPASS ALL WATERS WITHIN A 200 YARD RADIUS FROM THE SHORELINE, IN THE VICINITY OF WEEHAWKEN STATE PARK. VESSELS MAY NOT ENTER.' }), nn = noticeNow(nye, T0);
check('a position that cannot be: the named place is in the title, and the position is still said to be unknown', nn.title === 'Drone display near Weehawken State Park' && nn.brief === 'No entry Thu, Dec 31, 11:15 to 11:45 PM' && /200 yards of the shoreline/.test(nn.sum) && !nye.sure && sortNotices([nye], PIER4, T0).unplaced.length === 1, [nn, nye.sure]);
const far = { ...raw('bnm:0609-26'), points: [[41.69, -74.045]], checks: ['position_not_at_place'], text: `${raw('bnm:0609-26').text} 41-41.4N 074-02.7W` };
check('a printed position the collector turned down is not read again', !locate({ ...far, points: [] }).pts?.some(([a]) => a > 41.6) && !readNotice({ ...far, points: [] }).sure, locate({ ...far, points: [] }));
check('hours not read: the closed card says so', vn.brief === 'Hours not confirmed. Read the notice.', vn.brief);
check('a day after a day: both dates', noticeNow(zone({ starts: '2027-01-05T13:00:00Z', ends: '2027-01-06T22:00:00Z' }), T0).brief === 'No entry Tue, Jan 5, 8:00 AM to Wed, Jan 6, 5:00 PM', noticeNow(zone({ starts: '2027-01-05T13:00:00Z', ends: '2027-01-06T22:00:00Z' }), T0).brief);
for (const [name, text, want] of [['with "the" and a direction', 'WATERS IN THE VICINITY OF THE NORTHERN LIBERTY ISLAND, NEW YORK', 'Liberty Island'], ['a pier with its number', 'IN THE VICINITY OF PIER 40 ON DECEMBER 31', 'Pier 40'], ['said twice', 'NEAR CHELSEA PIERS. IN THE VICINITY OF CHELSEA PIERS.', 'Chelsea Piers'],
  ['two places: neither', 'NEAR LIBERTY ISLAND. IN THE VICINITY OF CHELSEA PIERS.', null], ['a person', 'IN THE VICINITY OF CAPTAIN PAT ROCK', null], ['a name that is no place', 'NEAR PAT EXAMPLE', null], ['a run of words', 'NEAR WHERE THE OLD FERRY USED TO LAND AT THE PIER', null], ['a vessel', 'NEAR YOUR VESSEL ISLAND QUEEN', null], ['no place', 'SAFETY ZONE IN EFFECT', null]])
  check(`the place a notice names: ${name}`, namedPlace(text) === want, namedPlace(text));
check('a zone that names no place keeps its general title', zone({}).title === 'Safety zone, East River' && readNotice({ ...raw('bnm:0609-26'), text: 'BARGE-BASED FIREWORKS DISPLAY.' }).title === 'Fireworks safety zone, Hudson River', zone({}).title);
check('the office is on the source line, never where the place goes', nye.src === 'US Coast Guard Sector New York · BNM 0619-26' && items.every((x) => !/^sector /i.test(x.where)), nye.src);
check('an exception only where a person read the full rule', items.filter((x) => x.exception).map((x) => x.id).join() === 'fr:2026-09145');

// ---------- 4. where ----------
const near = (id) => ids(sortNotices(items, placeById[id], T0).near);
check('Pier 4 Beach: five, and which', near('pier-4-beach') === '0566-26 0573-26 0609-26 0614-26 2026-09145', near('pier-4-beach'));
check('Pier 4 Beach: the no-entry zone is first, bridges last', sortNotices(items, PIER4, T0).near.map((x) => x.kind).join() === 'zone,zone,aid-to-navigation,aid-to-navigation,bridge', sortNotices(items, PIER4, T0).near.map((x) => x.kind));
check('Kaiser Park: the buoy that drifted into Gravesend Bay', near('kaiser-park').includes('0583-26') && near('kaiser-park').includes('0550-26'), near('kaiser-park'));
check('Sebago Canoe Club: Jamaica Bay buoys, nothing on the Hudson', near('sebago-canoe-club').includes('0557-26') && !/0609|09145/.test(near('sebago-canoe-club')), near('sebago-canoe-club'));
check('just inside 5 miles, by each aid\'s own position', near('kaiser-park').includes('0586-26') && near('bushwick-inlet').includes('0573-26') && near('stuyvesant-cove-beach').includes('0573-26'), [near('kaiser-park'), near('bushwick-inlet'), near('stuyvesant-cove-beach')]);
const all = sortNotices(items, PIER4, T0);
check('the three groups together hold every notice once', all.near.length + all.unplaced.length + all.rest.length === items.length, [all.near.length, all.unplaced.length, all.rest.length, items.length]);
check('name and number disagree: Location not confirmed', one('bnm:0596-26').sure === false && all.rest.some((x) => x.id === 'bnm:0596-26'));
const lost = readNotice({ ...raw('bnm:0614-26'), id: 'bnm:9999-26', place: '', area: '', title: 'Test Light', aids: ['Test Light'], points: [], text: 'TEST LIGHT IS REPORTED EXTINGUISHED.' });
const g = (n, id = 'pier-4-beach') => { const r = sortNotices([n], placeById[id], T0); return ['near', 'unplaced', 'rest'].find((k) => r[k].length); };
check('no location: always shown in its own group, never called nearby', g(lost) === 'unplaced' && !lost.sure, g(lost));
const river = readNotice({ ...raw('bnm:0614-26'), id: 'bnm:9998-26', place: 'East River', title: 'Test Light', aids: ['Test Light'], points: [], text: 'TEST LIGHT IS REPORTED EXTINGUISHED.' });
// up the Hudson, as far as the chart goes (Dec 28)
const spot = (n, lat, lon) => { const r = sortNotices([n], { lat, lon }, T0); return ['near', 'unplaced', 'rest'].find((k) => r[k].length); }, hud = (id) => items.find((x) => x.id === id);
check('up the Hudson: Newburgh-Beacon Bridge lights are near Newburgh, not near West Point or the city', spot(hud('bnm:0581-26'), 41.51, -73.995) === 'near' && spot(hud('bnm:0581-26'), 41.395, -73.95) === 'rest' && g(hud('bnm:0581-26')) === 'rest');
const named = (n) => locate({ kind: 'aid-to-navigation', place: 'Hudson River', aids: [n], text: '' });
check('a numbered Hudson buoy without a list number is placed by its number, one past Newburgh is outside', Math.abs(named('Hudson River Lighted Buoy 25').pts?.[0]?.[0] - 41.221) < 1e-6 && named('Hudson River Lighted Buoy 87').outside, [named('Hudson River Lighted Buoy 25'), named('Hudson River Lighted Buoy 87')]);
// western Long Island Sound, as far as the chart goes (Dec 29)
const beside = (x, lat, lon) => (x.pts || []).some(([a, b]) => Math.hypot((a - lat) * 69, (b - lon) * 52.3) < 1.2), aid = (n, place = 'Long Island Sound') => locate({ kind: 'aid-to-navigation', place, aids: [], text: `LLNR: ${n}` }), at0 = (place, area = 'Sector Long Island Sound') => locate({ kind: 'aid-to-navigation', place, area, aids: [], text: '' });
check('in the Sound: buoys off Stamford, Greenwich, Oyster Bay and Huntington are placed by their numbers', beside(aid(25200), 41.012, -73.54) && beside(aid(25480), 40.998, -73.621) && beside(aid(26885), 40.897, -73.51) && beside(aid(26530), 40.911, -73.431) && beside(aid(21365), 41.004, -73.524), [aid(25200), aid(26885)]);
check('in the Sound: a notice with only a harbor\'s name is placed there', beside(at0('Connecticut - Stamford Harbor'), 41.02, -73.538) && beside(at0('Long Island Sound - Oyster Bay'), 40.91, -73.505) && beside(at0('Long Island Sound - Hempstead Harbor'), 40.85, -73.665), at0('Connecticut - Stamford Harbor'));
check('in the Sound: New Haven, the Housatonic and the Connecticut River stay outside by name, and a buoy there is placed by its number', ['Long Island Sound - New Haven Harbor', 'Long Island Sound - Housatonic River', 'Connecticut River'].every((x) => at0(x).outside) && beside(aid(24255), 41.281, -72.925));
check('in the Sound: "Captain of the Port" never places a notice off Greenwich', !beside(locate({ kind: 'zone', place: '', area: 'Sector New York', aids: [], text: 'NO VESSEL MAY ENTER WITHOUT THE PERMISSION OF THE CAPTAIN OF THE PORT.' }), 41, -73.61));
check('only a large water is named: own group when it passes nearby, the rest when it does not', g(river) === 'unplaced' && g(river, 'sebago-canoe-club') === 'rest', [g(river), g(river, 'sebago-canoe-club')]);
check('a new number is placed by its neighbours, and says so when that is too rough to tell', locate({ id: 'x', kind: 'aid-to-navigation', text: 'LLNR 27331' }).rough === true && !locate({ id: 'x', kind: 'aid-to-navigation', text: 'LLNR 27330' }).rough
  && g(readNotice({ id: 'bnm:9997-26', kind: 'aid-to-navigation', title: 'New Light', aids: ['New Light'], place: 'Hudson River', text: 'NEW LIGHT LLNR 27331 IS EXTINGUISHED.' })) === 'near'
  && g(readNotice({ id: 'bnm:9996-26', kind: 'aid-to-navigation', title: 'New Light', aids: ['New Light'], place: 'Upper Bay', text: 'NEW LIGHT LLNR 36871 IS EXTINGUISHED.' })) === 'unplaced', locate({ id: 'x', kind: 'aid-to-navigation', text: 'LLNR 27331' }));
check('Light List numbers place an aid within about 100 yards', Object.entries({ 27330: [40.7233, -73.9623], 36895: [40.6717, -74.0192], 34680: [40.6003, -73.88], 34445: [40.6008, -73.8044], 35330: [40.5693, -74.0105], 34835: [40.5132, -73.9714], 37325: [40.6428, -74.1448], 25605: [40.9373, -73.717] })
  .every(([n, [a, b]]) => { const p = locate({ id: 'x', kind: 'aid-to-navigation', text: `LLNR ${n}` }).pts[0]; return Math.hypot((p[0] - a) * 69, (p[1] - b) * 52.4) < 0.08; }));

// ---------- 5. the live list in the app ----------
net.alerts = [{ properties: { id: 'g', event: 'Gale Warning', description: '', ends: new Date(T0 + 1e9).toISOString() } }, { properties: { id: 'f', event: 'Flood Watch', description: '', ends: new Date(T0 + 1e9).toISOString() } }];
{ // no place chosen yet (owner, Dec 28): near any of the app's places, each notice once, and nothing near a place is left out
  S.cg = readFile(FILE); const all = cgNear(HARBOR, T0), want = new Set(PLACES.flatMap((p) => sortNotices(items, p, T0).near.map((x) => x.id)));
  check('no place chosen: every notice within 5 miles of any launch or landing, once', all.near.length === want.size && all.near.every((x) => want.has(x.id)) && want.size > 5, [all.near.length, want.size]);
  check('no place chosen: the rest of the region is still listed', all.near.length + all.unplaced.length + all.rest.length === items.filter((x) => !noticeNow(x, T0).gone).length, [all.near.length, all.unplaced.length, all.rest.length]); S.cg = null;
}
S.focus = { ...PIER4, kind: 'place' }; S.sheet = 'expanded'; // the water in view, and its count on screen
check('before anything loads: loading, not zero', noticesNearby(PIER4) === null, noticesNearby(PIER4));
await Promise.all([loadAlerts(), loadCoastGuard()]); await settle();
check('tile: marine NWS alerts and nearby Coast Guard notices', noticesNearby(PIER4) === 6, noticesNearby(PIER4));
check('the check time is the file\'s, not the phone\'s', S.cg.checked === MADE && !checkedAt(S.cg.checked).late, S.cg.checked);
net.calls = 0; const list0 = S.cg; await pass(15 * MIN);
check('asked for again every 5 minutes; no change, no redraw', net.calls === 3 && S.cg === list0, net.calls);
net.file = null; await pass(40 * MIN);
check('checks fail: the list stays and is called late', S.cg === list0 && checkedAt(S.cg.checked).late && checkedAt(S.cg.checked).ago === '1 hr 15 min' && noticesNearby(PIER4) === 6, [checkedAt(S.cg.checked), noticesNearby(PIER4)]);
check('the list is saved on the device without a reporter', !/example|555-0100/i.test(localStorage.getItem('mwt14-cg4')) && JSON.parse(localStorage.getItem('mwt14-cg4')).items.length === items.length);
const failed = structuredClone(FILE); failed.generated = new Date(Date.now()).toISOString(); failed.sources[1].ok = false; failed.notices = failed.notices.filter((n) => n.id.startsWith('fr:'));
net.file = failed; await pass(5 * MIN);
check('one source fails in a new file: its notices and its old time stay', S.cg.items.length === items.length && S.cg.checked === MADE && noticesNearby(PIER4) === 6, [S.cg.items.length, S.cg.checked]);
check('the same failure with nothing saved: a dash, never a number', readFile(failed).missing === true && (() => { const keep = S.cg; S.cg = readFile(failed); const n = noticesNearby(PIER4); S.cg = keep; return n === false; })());
const fresh = structuredClone(FILE); fresh.generated = new Date(Date.now()).toISOString(); fresh.notices = fresh.notices.filter((n) => n.id !== 'bnm:0614-26'); net.file = fresh; await pass(5 * MIN);
check('a cancelled notice leaves at the next good check', noticesNearby(PIER4) === 5 && !cgNear(PIER4).near.some((x) => x.id === 'bnm:0614-26') && !checkedAt(S.cg.checked).late, noticesNearby(PIER4));
net.file = FILE; await pass(5 * MIN);
check('an older copy of the file never replaces a newer one', noticesNearby(PIER4) === 5, noticesNearby(PIER4));
net.file = null; S.cg = null; await loadCoastGuard(); await settle();
check('first visit and the check fails: not loaded, never zero', S.cg === false && noticesNearby(PIER4) === false, S.cg);
net.file = fresh; await pass(1 * MIN);
check('and it is tried again within a minute', noticesNearby(PIER4) === 5, noticesNearby(PIER4));
// the 10-minute file, once its job is on
net.live = structuredClone(FILE); net.live.generated = new Date(Date.now() - 4 * MIN).toISOString(); net.live.sources.forEach((s) => { s.checked = net.live.generated; }); net.calls = 0; await pass(5 * MIN);
check('the 10-minute file is used as soon as it exists, and the GitHub copy is left alone', net.calls === 0 && S.cg.checked === at(net.live.generated) && noticesNearby(PIER4) === 6, [net.calls, noticesNearby(PIER4)]);
net.live.generated = new Date(Date.now()).toISOString(); net.live.sources[1].ok = false; net.live.sources[1].checked = new Date(Date.now() - 90 * MIN).toISOString(); const was = S.cg.checked; S.cg = null; await loadCoastGuard(); await settle();
check('a source the 10-minute job could not read: its list is kept and called late', was && S.cg.items.length === items.length && checkedAt(S.cg.checked).late && !S.cg.missing, S.cg && S.cg.checked);
net.live.generated = new Date(Date.now() - 1e8).toISOString(); net.file = structuredClone(fresh); net.file.generated = new Date(Date.now() - 6 * 60 * MIN).toISOString(); S.cg = null; await loadCoastGuard(); await settle();
check('the 10-minute job has stopped: the newer GitHub copy is used', S.cg.checked === at(net.file.generated), S.cg.checked);
check('a broken file is refused', (() => { try { readFile({ notices: [] }); return false; } catch { return true; } })());

console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);
