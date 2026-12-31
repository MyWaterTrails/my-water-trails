/** The review list for Coast Guard notices (tools/notice_review.mjs): which notices need a person, and which cards a change to the rules
 *  touches. No network. Usage: node tests/notice_review_test.mjs */
import { readFileSync } from 'node:fs';
import { RULES_READ, reasons, review, compare } from '../tools/notice_review.mjs';
const rules = await import('../src/data/uscg.js');
let fails = 0;
const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) fails++; };
const N = (o) => ({ id: 'bnm:0001-27', number: 'BNM 0001-27', kind: 'zone', title: 'Safety Zone', type: 'Safety zone', place: 'Hudson River', area: 'Sector New York', text: 'FIREWORKS SAFETY ZONE IN THE VICINITY OF LIBERTY ISLAND.', aids: [], checks: [], points: [[40.69, -74.05]], no_entry: true, time_confirmed: true,
  issued: '2027-01-10T15:00:00Z', starts: '2027-01-12T00:00:00Z', ends: '2027-01-12T01:00:00Z', message_ends: null, first_seen: '2027-01-10', last_seen: '2027-01-10', url: null, ...o });
const why = (o) => { const n = N(o); return reasons(n, rules.readNotice(n)).join(' '); };
check('a notice whose card says everything is not listed', why({}) === '', why({}));
check('hours that could not be read', why({ starts: null, ends: null, time_confirmed: false, checks: ['time_not_read'] }) === 'The hours could not be read.');
check('no position', /exactly where it is/.test(why({ points: [] })), why({ points: [] }));
check('a position far from the place named, said once', why({ points: [], checks: ['position_not_at_place'] }) === 'Its printed position is far from the place it names.', why({ points: [], checks: ['position_not_at_place'] }));
check('a bridge notice the rules do not know', /can't say what changed/.test(why({ kind: 'bridge', title: 'Bridge', text: 'PULASKI BRIDGE WORK THIS WEEK', place: 'Newtown Creek' })), why({ kind: 'bridge', text: 'PULASKI BRIDGE WORK THIS WEEK', place: 'Newtown Creek' }));
check('a buoy with nothing said about it', /can't say what changed/.test(why({ kind: 'aid-to-navigation', title: 'Aid', aids: ['Romer Shoal Light'], text: 'ROMER SHOAL LIGHT LLNR 35070. NARRATIVE: Reported.' })) && !/what changed/.test(why({ kind: 'aid-to-navigation', aids: ['Romer Shoal Light'], text: 'ROMER SHOAL LIGHT IS EXTINGUISHED' })));
check('a new federal rule, until a person has read it', /exception for paddlers/.test(why({ id: 'fr:2027-00001' })) && !/exception/.test(why({ id: Object.keys(RULES_READ)[1] })));
check('words left out are said', /contact detail/.test(why({ left_out: true, text: '' })));
const past = { notices: [N({}), N({ id: 'bnm:0002-27', number: 'BNM 0002-27', time_confirmed: false, starts: null, ends: null }), N({ id: 'bnm:0003-27', number: 'BNM 0003-27', time_confirmed: false, starts: null, ends: null, first_seen: '2027-01-01' })] };
const l = review(past, '2027-01-05', rules); check('only this week, and only those that need a person', l.length === 1 && l[0].number === 'BNM 0002-27' && /^No entry: fireworks near Liberty Island$/.test(l[0].title), l);
check('the same rules change no card', compare(past, rules, rules).length === 0);
const other = { ...rules, readNotice: (n) => ({ ...rules.readNotice(n), title: 'Safety zone' }) }; check('other rules: every card that changes, before and after', compare(past, other, rules).length === 3 && /Liberty Island/.test(compare(past, other, rules)[0].now), compare(past, other, rules));
const read = Object.keys(RULES_READ), file = JSON.parse(readFileSync(new URL('./fixtures/coast-guard-notices.json', import.meta.url), 'utf8')).notices.filter((n) => n.id.startsWith('fr:')).map((n) => n.id);
check('every federal rule in the test file has been read', file.every((x) => read.includes(x)), file);
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);
