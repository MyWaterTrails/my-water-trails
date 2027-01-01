// Sunrise, sunset and civil dusk against the U.S. Naval Observatory (aa.usno.navy.mil, "one day" data, read Jan 1, 2027), to the minute.
import { sunTimes } from '../src/data/sun.js';
import { localMidnight, timeLabel, HOUR } from '../src/util.js';
let bad = 0; const ok = (name, pass, got = '') => { if (!pass) bad++; console.log(`${pass ? 'PASS' : 'FAIL'} ${name}${pass ? '' : ' | ' + got}`); };
const BRIDGE = [40.706, -73.997], MONTAUK = [41.048, -71.96], BEAR = [41.32, -73.983];
const USNO = [ // place, day, sunrise, sunset, end of civil twilight. Mar 14 and Nov 7 are the clock changes of 2027
  ['Brooklyn Bridge', BRIDGE, '2027-01-02', '7:20 AM', '4:40 PM', '5:11 PM'], ['Brooklyn Bridge', BRIDGE, '2027-03-14', '7:10 AM', '7:01 PM', '7:29 PM'],
  ['Brooklyn Bridge', BRIDGE, '2027-06-21', '5:25 AM', '8:31 PM', '9:04 PM'], ['Brooklyn Bridge', BRIDGE, '2027-08-19', '6:10 AM', '7:48 PM', '8:17 PM'],
  ['Brooklyn Bridge', BRIDGE, '2027-11-07', '6:33 AM', '4:46 PM', '5:14 PM'], ['Montauk', MONTAUK, '2027-01-02', '7:13 AM', '4:31 PM', '5:02 PM'],
  ['Montauk', MONTAUK, '2027-06-21', '5:16 AM', '8:24 PM', '8:57 PM'], ['Bear Mountain', BEAR, '2027-03-14', '7:10 AM', '7:01 PM', '7:29 PM'],
  ['Bear Mountain', BEAR, '2027-09-23', '6:44 AM', '6:52 PM', '7:19 PM'],
];
const clean = (t) => timeLabel(t).replace(/\s/g, ' ');
for (const [name, at, day, ...want] of USNO) {
  const s = sunTimes(localMidnight(Date.parse(day + 'T17:00:00Z')) + 12 * HOUR, ...at), got = [s.rise, s.set, s.dusk].map(clean);
  ok(`${name} ${day}: sunrise, sunset and civil dusk as the Naval Observatory gives them`, String(got) === String(want), `${got} vs ${want}`);
}
// Every day of a year, as the app asks: the right day, in order, and dusk 27 to 34 minutes after sunset in these waters
const wrong = [];
for (const at of [BRIDGE, MONTAUK, BEAR]) for (let d = 0, a = localMidnight(Date.parse('2027-01-01T17:00:00Z')); d < 366; d++) {
  const m = localMidnight(a, d), s = sunTimes(m + 12 * HOUR, ...at), gap = (s.dusk - s.set) / 6e4;
  if (!(m < s.rise && s.rise < s.set && s.dusk < localMidnight(a, d + 1) && gap >= 27 && gap <= 34)) wrong.push(new Date(m).toISOString().slice(0, 10) + ' ' + gap);
}
ok('a whole year at three places: sunrise, sunset and dusk in order on the same day, dusk 27 to 34 minutes after sunset', !wrong.length, wrong.slice(0, 5).join(', '));
// Where the summer sun never gets 6 degrees down there is no dusk time, and the tile leaves the line out
ok('no civil dusk in Anchorage at the summer solstice, sunset still given', Number.isNaN(sunTimes(Date.parse('2027-06-21T22:00:00Z'), 61.2, -149.9).dusk) && sunTimes(Date.parse('2027-06-21T22:00:00Z'), 61.2, -149.9).set > 0);
if (bad) { console.error(`${bad} failed`); process.exit(1); }
console.log('All sun checks passed.');
