/** What an NWS alert card says: the time, the place line and the full text. The alert text is as NWS issued it on
 *  Dec 27, 2026 (New York, NY office). No network, no browser. Usage: node tests/alert_card_test.mjs */
import { registerHooks } from 'node:module';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
const { alerts, alertPart, alertParagraphs, alertPlace, alertWhen } = await import('../src/data/nws.js');
let bad = 0; const ok = (name, pass, got = '') => { if (!pass) bad++; console.log(pass ? 'PASS' : 'FAIL', name, pass ? '' : JSON.stringify(got)); };
const is = (name, got, want) => ok(name, got === want, { got, want });

const STORM = `* WHAT...East winds 35 to 45 kt with gusts up to 50 kt and seas
13 to 18 feet expected.

* WHERE...Waters from Sandy Hook NJ to Montauk Point NY from 20
to 60 nm, Long Island Sound East of New Haven CT/Port
Jefferson NY to the Mouth of the Connecticut River, Long
Island Sound East of the Mouth of the Connecticut River, Long
Island Sound West of New Haven CT/Port Jefferson NY, New York
Harbor, Peconic and Gardiners Bays, South Shore Bays from
Jones Inlet through Shinnecock Bay, and Sandy Hook NJ to Fire
Island Inlet NY out 20 NM.

* WHEN...From 1 AM to 7 PM EST Monday.

* IMPACTS...Storm force winds and hazardous seas will capsize or
damage vessels and reduce visibility.`;
const ADVICE = `Mariners should remain in port, alter course, and/or secure the
vessel for severe conditions.`;
const FLOOD = `* WHAT...Flooding caused by excessive rainfall continues to be
possible.

* WHERE...Portions of southern Connecticut, including the following
areas, Northern Fairfield, Northern Middlesex, Northern New Haven,
Northern New London, Southern Fairfield, Southern Middlesex,
Southern New Haven and Southern New London, northeast New Jersey,
including the following areas, Eastern Bergen, Eastern Essex,
Eastern Passaic, Eastern Union, Hudson, Western Bergen, Western
Essex, Western Passaic and Western Union, and southeast New York,
including the following areas, Bronx, Kings (Brooklyn), New York
(Manhattan), Northeast Suffolk, Northern Nassau, Northern Queens,
Northern Westchester, Northwest Suffolk, Orange, Putnam, Richmond
(Staten Island), Rockland, Southeast Suffolk, Southern Nassau,
Southern Queens, Southern Westchester and Southwest Suffolk.

* WHEN...From late tonight through Tuesday morning.

* IMPACTS...Excessive runoff may result in flooding of rivers,
creeks, streams, and other low-lying and flood-prone locations.
Creeks and streams may rise out of their banks. Flooding may occur
in poor drainage and urban areas. Area creeks and streams are
running high and could flood with more heavy rain.

* ADDITIONAL DETAILS...
- A strong coastal storm will bring between 1.5 and 3 inches of
rain from late Sunday night through late Monday night. Locally
higher amounts of up to 3.5 inches are possible. With antecedent
wet conditions, and some rivers still flooding, flash flood
guidance is low across much of the forecast area, meaning it will
not take much rain to cause additional flooding, especially
across northeast NJ, the Lower Hudson Valley, and southern CT.
- http://www.weather.gov/safety/flood`;
const TIDES = `* WHAT...1 to 2 ft of inundation above ground level possible in
vulnerable areas near the waterfront and shoreline.

NEW YORK HARBOR AT THE BATTERY NY
 DAY/TIME        TIDE          TIDE
--------      ---------     ---------
 28/11 AM      7.7/ 8.2      2.6/ 3.1`;
const words = (s) => s.split(/\s+/).filter(Boolean).join(' ');

for (const [name, text] of Object.entries({ STORM, ADVICE, FLOOD, TIDES })) is(`${name}: every word is kept, in order`, words(alertParagraphs(text).join(' ')), words(text));
is('storm: four sections, no other line breaks', alertParagraphs(STORM).map((p) => p.split('\n').length).join(), '1,1,1,1');
is('flood: the list stays a list', alertParagraphs(FLOOD).at(-1).split('\n').map((l) => l.slice(0, 5)).join('|'), '* ADD|- A s|- htt');
ok('tide table: its lines are not joined', alertParagraphs(TIDES)[1].split('\n').length === 4, alertParagraphs(TIDES));
is('a word split at a hyphen is joined without a space', alertParagraphs('low-lying and flood-\nprone locations')[0], 'low-lying and flood-prone locations');
is('no text: nothing', alertParagraphs(undefined).length, 0);
is('WHAT on one line', alertPart(STORM, 'WHAT'), 'East winds 35 to 45 kt with gusts up to 50 kt and seas 13 to 18 feet expected.');

const s = { starts: '2026-12-28T01:00:00-05:00', ends: '2026-12-28T19:00:00-05:00' }, at = (x) => Date.parse(x);
is('before it starts: start and end', alertWhen(s, at('2026-12-27T05:00:00-05:00')), 'Mon 1:00 AM to 7:00 PM');
is('once it has started: only the end', alertWhen(s, at('2026-12-28T01:00:00-05:00')), 'Until Mon 7:00 PM');
is('ends on another day: both days', alertWhen({ ...s, ends: '2026-12-29T07:00:00-05:00' }, at('2026-12-27T05:00:00-05:00')), 'Mon 1:00 AM to Tue 7:00 AM');
is('no start given', alertWhen({ ends: s.ends }, at('2026-12-27T05:00:00-05:00')), 'Until Mon 7:00 PM');
is('no end given', alertWhen({ starts: s.starts }, at('2026-12-27T05:00:00-05:00')), 'From Mon 1:00 AM until further notice');
is('neither given', alertWhen({}, 0), 'Until further notice');
const sun = at('2026-12-27T12:00:00-05:00');
is('ends within the week: the weekday is enough', alertWhen({ ends: '2027-01-02T23:59:00-05:00' }, sun), 'Until Sat 11:59 PM');
is('ends a week from today: the date too', alertWhen({ ends: '2027-01-03T00:00:00-05:00' }, sun), 'Until Sun, Jan 3, 12:00 AM');
is('ends more than a week away: the date too', alertWhen({ starts: '2026-12-27T10:00:00-05:00', ends: '2027-01-05T19:00:00-05:00' }, sun), 'Until Tue, Jan 5, 7:00 PM');
is('one day more than a week away: the date once', alertWhen({ starts: '2027-01-04T13:00:00-05:00', ends: '2027-01-04T19:00:00-05:00' }, sun), 'Mon, Jan 4, 1:00 PM to 7:00 PM');
is('starts soon, ends more than a week away', alertWhen({ starts: '2026-12-28T13:00:00-05:00', ends: '2027-01-05T19:00:00-05:00' }, sun), 'Mon 1:00 PM to Tue, Jan 5, 7:00 PM');

is('harbor zone among others', alertPlace({ desc: STORM, codes: ['ANZ331', 'ANZ338'] }), 'Includes NYC area');
is('a borough\'s shore zone', alertPlace({ desc: FLOOD, codes: ['CTZ005', 'NYZ075'] }), 'Includes NYC area');
is('a county code, as flood warnings use', alertPlace({ codes: ['NYC081'] }), 'Includes NYC area');
is('no NYC code: the places NWS names, never NYC', alertPlace({ desc: '* WHERE...Moriches Inlet NY to Montauk Point NY out 20 NM.\n\n* WHEN...Now.', codes: ['ANZ350'] }), 'Moriches Inlet NY to Montauk Point NY out 20 NM.');
is('no codes and no WHERE: the area NWS gives', alertPlace({ desc: 'Text.', codes: [], area: 'Suffolk' }), 'Suffolk');

globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ features: [{ properties: { id: 'x', event: 'Storm Warning', description: STORM, instruction: ADVICE, onset: s.starts, effective: '2026-12-27T01:41:00-05:00', ends: s.ends, geocode: { UGC: ['ANZ338'] } } }] }) });
const [a] = (await alerts(40.7, -74)).list;
ok('the start, the codes and the NWS advice are read', a.starts === s.starts && a.codes.join() === 'ANZ338' && a.advice === ADVICE, a);
console.log(bad ? `\n${bad} failed` : '\nall checks passed'); process.exit(bad ? 1 : 0);
