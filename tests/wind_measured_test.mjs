/** Today's Wind chart: a measured hour shows only what was measured (Jan 1, 2027). Calm has no direction, a variable wind has none either, and a gust
 *  that the station did not report is never the forecast's. Gusts are never drawn below the wind. And the day or night icon follows this place's own
 *  sunrise and sunset. Made-up numbers; no network and no browser. Usage: node tests/wind_measured_test.mjs */
import { registerHooks } from 'node:module';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${next(url, { ...ctx, format: 'json', importAttributes: { type: 'json' } }).source}` }; } });
const box = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), clear: () => m.clear() }; };
Object.assign(globalThis, { localStorage: box(), sessionStorage: box() });
const { windSplit, windHour, windWords, windLines, dayGusts } = await import('../src/wind.js');
const { stationWind } = await import('../src/data/nws.js');
const { isDay, sunTimes } = await import('../src/data/sun.js');
const { localMidnight, timeLabel, HOUR } = await import('../src/util.js');
let bad = 0; const check = (name, ok, got) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok ? '' : `  (got ${JSON.stringify(got)})`}`); if (!ok) bad++; };

const D0 = localMidnight(Date.parse('2027-01-01T17:00:00Z')), D1 = localMidnight(D0, 1), hrs = Array.from({ length: 24 }, (_, i) => D0 + i * HOUR), NOW = D0 + 18.3 * HOUR, K = 1.150779;
const map = (f, from = 0) => new Map(hrs.slice(from).map((t, i) => [t, f(i + from)]).filter((x) => x[1] != null));
const grid = (from = 0) => ({ wind: map(() => 9 * K, from), gust: map(() => 14 * K, from), dir: map(() => 315, from) }); // the forecast: 9 kt from the NW, gusts to 14
const row = (h, kt, gust, dir) => ({ t: D0 + h * HOUR, kt, gust, dir });
const words = (sp, g, h) => { const x = windHour(sp, g, D0 + h * HOUR); return windWords({ v: x.w / K, gu: x.gu == null ? null : x.gu / K, dir: x.dir, measured: x.measured }, 'kt'); };

{ // one hour of each kind, with a forecast for the same hours that says something else
  const g = grid(), rows = [row(0, 6, 9, 200), row(1, 0, null, null), row(2, 8, null, 200), row(3, 3, null, null), row(5, 7, 8, 180)], sp = windSplit(g, hrs, rows, D0, NOW), at = (h) => words(sp, g, h);
  check('measured with a gust: as measured', at(0).sub === 'Gusts 9 kt · Measured' && at(0).unit === 'kt SSW 200°' && at(0).big === 6, at(0));
  check('calm: 0 kt, Calm, no direction, and not the forecast\'s gust', at(1).big === 0 && at(1).unit === 'kt' && at(1).dir === null && at(1).sub === 'Calm · Measured' && at(1).say === 'Calm', at(1));
  check('no gust reported: only Measured, and not the forecast\'s gust', at(2).sub === 'Measured' && at(2).unit === 'kt SSW 200°' && !/G\d/.test(at(2).say), at(2));
  check('variable: its speed, and not the forecast\'s direction', at(3).big === 3 && at(3).unit === 'kt' && at(3).dir === null && at(3).say === '3 kt', at(3));
  check('an hour with no reading is the forecast, and says Forecast', at(4).big === 9 && at(4).unit === 'kt NW 315°' && at(4).sub === 'Gusts 14 kt · Forecast', at(4));
  check('after the last reading: the forecast', at(9).sub === 'Gusts 14 kt · Forecast' && sp.cut === D0 + 6 * HOUR, [at(9), sp.cut - D0]);
  check('"Measured" only on hours with a reading', hrs.every((t, h) => at(h).sub.endsWith('Measured') === rows.some((r) => r.t === t)), hrs.map((_, h) => at(h).sub));
  const L = windLines(sp, g, hrs, D0, D1), on = (h) => L.gusts.some((l) => l[0].t <= D0 + (h + 0.5) * HOUR && l[l.length - 1].t >= D0 + (h + 0.5) * HOUR);
  check('the gust line has a gap where no gust was reported, and only there', String(hrs.map((_, h) => h).filter((h) => !on(h))) === '1,2,3', hrs.map((_, h) => on(h)));
  check('the wind line has none: midnight to midnight', L.wind[0].t === D0 && L.wind[L.wind.length - 1].t === D1, L.wind.length);
}
{ const g = grid(); g.gust = new Map(); const sp = windSplit(g, hrs, [row(0, 6, 9, 200)], D0, NOW);
  check('a forecast without gusts says so', words(sp, g, 4).sub === 'Gusts unavailable · Forecast', words(sp, g, 4)); }
{ const w = windWords({ v: 0.2, gu: 0.4, dir: 90, measured: true }, 'kt'); check('a reading that rounds to 0 is calm too, with no gust of 0', w.sub === 'Calm · Measured' && w.dir === null, w); }
{ const g = grid(), sp = windSplit(g, hrs, null, D0, NOW); check('no station: every hour is the forecast', sp.obs.length === 0 && hrs.every((_, h) => words(sp, g, h).sub === 'Gusts 14 kt · Forecast'), sp); }

{ // a known direction always has its degrees, in the title and for a screen reader (owner, Dec 30, 2026 and Jan 1, 2027)
  const w = (v, dir, unit = 'kt') => windWords({ v, gu: null, dir, measured: true }, unit), BARE = /(^| )[NESW]{1,3}(?! \d{3}°)( |$)/;
  check('letters, then three digits', w(3, 45).unit === 'kt NE 045°' && w(3, 45).say === '3 kt NE 045°' && w(12, 5, 'mph').unit === 'mph N 005°', [w(3, 45), w(12, 5, 'mph')]);
  const all = []; for (let d = 0; d <= 360; d++) for (const u of ['kt', 'mph']) for (const v of [0, 4, 25]) all.push(w(v, d, u), w(v, null, u));
  check('never letters alone, from 0 to 360', !all.some((x) => BARE.test(x.unit) || BARE.test(x.say)), all.find((x) => BARE.test(x.unit) || BARE.test(x.say)));
  check('calm and variable: neither letters nor degrees', all.every((x) => x.dir != null || (/^(kt|mph)$/.test(x.unit) && !/°/.test(x.say))), all.find((x) => x.dir == null && /°/.test(x.unit + x.say)));
}
{ // the day's title. Each hour is one after the other from the hour given
  const M = (v, gu = null) => ({ v, gu, measured: true }), A = (v, gu = null) => ({ v, gu, measured: false });
  const title = (from, unit, ...xs) => dayGusts(xs.map((x, i) => ({ ...x, t: D0 + (from + i) * HOUR })), unit).replace(/\s/g, ' ');
  const is = (name, got, want) => check(name, got === want, got);
  is('the strongest gust, and its hour', title(13, 'kt', M(4, 9), A(6, 12.4), A(6, 11)), 'Gusts up to 12 kt at 2 PM');
  is('a gust measured earlier today counts as well', title(3, 'kt', M(8, 20), M(5), A(6, 12)), 'Gusts up to 20 kt at 3 AM');
  is('a later gust below the day\'s strongest wind, as the dashed line shows it', title(20, 'kt', M(3), M(7), A(3, 3), A(3, 5)), 'Gusts up to 5 kt at 11 PM');
  is('several hours with the same gust: the first', title(9, 'kt', A(6, 11), A(6, 15), A(6, 12), A(6, 15)), 'Gusts up to 15 kt at 10 AM');
  const near = [A(6, 10.5), A(6, 10.7)], mph = near.map((x) => ({ ...x, v: x.v * K, gu: x.gu * K })), kt = [A(6, 9.6), A(6, 10.3)], up = kt.map((x) => ({ ...x, v: x.v * K, gu: x.gu * K }));
  is('two gusts that read the same in mph: the first', title(15, 'mph', ...mph), 'Gusts up to 12 mph at 3 PM');
  is('two gusts that read the same in kt: the first', title(15, 'kt', ...kt), 'Gusts up to 10 kt at 3 PM');
  is('the same two read apart in mph: the stronger', title(15, 'mph', ...up), 'Gusts up to 12 mph at 4 PM');
  is('a later date', title(5 * 24 + 12, 'kt', A(9, 14), A(9, 13)), 'Gusts up to 14 kt at 12 PM');
  is('midnight is 12 AM', title(0, 'kt', A(9, 14), A(9, 13)), 'Gusts up to 14 kt at 12 AM');
  is('none in any hour: none reported', title(5, 'kt', M(3), M(7), A(3, 3)), 'No gusts reported'); is('calm and none', title(5, 'kt', M(0), M(7)), 'No gusts reported');
  is('a forecast day with none: none forecast', title(5, 'kt', A(5, 5), A(7, 7.4)), 'No gusts forecast');
  is('a forecast without gusts is unavailable, never none', title(5, 'kt', M(3), A(5)), 'Gusts unavailable');
  let empty = 0; for (const a of [null, 0, 3, 8]) for (const b of [null, 0, 3, 8]) for (const m of [true, false]) for (const n of [true, false]) if (!title(5, 'kt', { v: 3, gu: a, measured: m }, { v: 7, gu: b, measured: n }).trim()) empty++;
  check('the gusts line is never empty', !empty, empty);
}
{ // the evening of Jan 1: 6 kt G7 at 6 PM, then a flat 3 kt with gusts of 3 that rise to 5. The smoothed wind crossed above the gusts
  const g = { wind: map(() => 3 * K, 18), gust: map((h) => (h < 20 ? 3 : h < 22 ? 4 : 5) * K, 18), dir: map(() => 90, 18) };
  const sp = windSplit(g, hrs, Array.from({ length: 18 }, (_, h) => row(h, 4 + 3 * Math.sin(h), 7 + 3 * Math.sin(h), 180)), D0, NOW);
  const L = windLines(sp, g, hrs, D0, D1), low = L.gusts.flat().filter((p) => p.v < L.at(p.t) - 1e-9);
  check('the gust line is never below the wind line', L.gusts.length === 1 && !low.length, [L.gusts.length, low.slice(0, 3)]);
  check('the forecast is reached within its first hour', Math.abs(L.at(D0 + 19 * HOUR) / K - 3) < 0.01, L.at(D0 + 19 * HOUR) / K);
}
{ // NWS gives a calm report 0 degrees: in an hour with other reports, that is not north
  const at = (m, kt, dir) => ({ properties: { timestamp: new Date(D0 + 9 * HOUR + m * 6e4).toISOString(), windSpeed: { value: kt / 0.539957 }, windDirection: { value: dir }, windGust: { value: null } } });
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ features: [at(51, 4, 200), at(20, 0, 0)] }), text: async () => '' });
  const r = (await stationWind('KTST', D0)).rows[0]; check('a calm report gives its hour no direction', Math.abs(r.kt - 2) < 0.01 && r.dir === 200 && r.gust === null, r);
}
{ // day and night at the Brooklyn Bridge, by the Naval Observatory's times (tests/sun_test.mjs)
  const P = [40.706, -73.997], MIN = 6e4;
  for (const [day, set] of [['2027-01-02', '4:40 PM'], ['2027-06-21', '8:31 PM']]) {
    const s = sunTimes(localMidnight(Date.parse(day + 'T17:00:00Z')) + 12 * HOUR, ...P);
    check(`${day}: sun until ${set}, moon from then`, timeLabel(s.set).replace(/\s/g, ' ') === set && isDay(s.set - MIN, ...P) && !isDay(s.set, ...P) && !isDay(s.set + HOUR, ...P), timeLabel(s.set));
    check(`${day}: moon before sunrise, sun from then`, !isDay(s.rise - MIN, ...P) && isDay(s.rise, ...P) && !isDay(localMidnight(s.rise) + MIN, ...P), timeLabel(s.rise));
  }
}
if (bad) { console.error(`${bad} failed`); process.exit(1); }
console.log('All measured wind checks passed.');
