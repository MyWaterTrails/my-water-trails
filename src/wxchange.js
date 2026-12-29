// The line under the hourly strip (Copy Matrix wx.summary and the Summary standard; decision, Dec 28): the reading, the
// condition and the high and low are in the header above it, so this says only what is about to change, with its time:
// "{change} {timePhrase}." At most two short sentences; nothing when nothing changes.
import { hourLabel } from './util.js';
const KINDS = [[/thunder|t-storm/, 'thunder', 'Thunderstorms'], [/freezing|sleet|ice pellet|wintry mix/, 'ice', 'Freezing rain or sleet'], [/snow|flurr|blizzard/, 'snow', 'Snow'],
  [/rain|shower|drizzle/, 'rain', 'Rain'], [/fog|mist/, 'fog', 'Fog'], [/haze|smoke/, 'haze', 'Haze']];
const kindOf = (t) => { const k = KINDS.find(([re]) => re.test(t)); return k ? k[1] : 'dry'; };
const nameOf = (k) => KINDS.find((x) => x[1] === k)[2];
const skyRank = (t) => (/^(sunny|clear)$/.test(t) ? 0 : /^mostly (sunny|clear)$/.test(t) ? 1 : /^partly/.test(t) ? 2 : /^mostly cloudy$/.test(t) ? 3 : /^cloudy$/.test(t) ? 4 : null);
const maybe = (t) => /chance|slight|isolated|scattered/.test(t);
const plural = (k) => k === 'thunder';

/** hours: [{h, text, temp}] in time order, from this hour today or from midnight on another day. A missing text is unknown,
 *  never dry, so no change is claimed next to it. */
export function changeLine(hours, today = true) {
  const all = hours.map((x) => ({ ...x, t: x.text ? String(x.text).trim().toLowerCase() : null })).map((x) => ({ ...x, k: x.t ? kindOf(x.t) : null }));
  const gap = all.findIndex((x) => !x.k), at = gap < 0 ? all : all.slice(0, gap); // only up to the first unknown hour
  const out = [];
  if (at.length > 1) {
    const k0 = at[0].k;
    const thunder = k0 !== 'thunder' && at.findIndex((x) => x.k === 'thunder');
    // a change counts when it holds for the next hour too, or runs to the end of the hours
    const i = at.findIndex((x, n) => n > 0 && x.k !== k0 && (n + 1 < at.length ? at[n + 1].k === x.k : gap < 0));
    if (thunder > 0) out.push(`Thunderstorms ${maybe(at[thunder].t) ? 'possible' : 'expected'} around ${hourLabel(at[thunder].h)}.`);
    else if (i > 0) {
      const to = at[i], when = `around ${hourLabel(to.h)}`;
      if (to.k === 'dry') {
        const back = at.slice(i).find((x) => x.k === k0); // it comes back: both times, so the gap does not read as the end
        out.push(back ? `${nameOf(k0)} ${plural(k0) ? 'pause' : 'pauses'} ${when}, back around ${hourLabel(back.h)}.` : `${nameOf(k0)} ${plural(k0) ? 'end' : 'ends'} ${when}.`);
      } else if (k0 === 'dry' || k0 === 'fog' || k0 === 'haze') out.push(`${nameOf(to.k)} ${maybe(to.t) ? 'possible' : plural(to.k) ? 'begin' : 'begins'} ${when}.`);
      else out.push(`${nameOf(k0)} ${plural(k0) ? 'turn' : 'turns'} to ${nameOf(to.k).toLowerCase()} ${when}.`);
    } else if (at.every((x) => x.k === 'dry')) {
      const r = at.map((x) => skyRank(x.t)), a = r[0], b = r[r.length - 1];
      if (a != null && b != null && Math.abs(a - b) >= 2) { const n = r.findIndex((v) => v != null && Math.abs(v - a) >= 2); out.push(`${b > a ? 'Clouds increase' : 'Skies clear'} by ${hourLabel(at[n].h)}.`); }
    }
  }
  // a clear drop, 10°F or more: from now today; on another day only when the day's high comes before noon, which is not the usual daily curve
  const T = all.filter((x) => x.temp != null);
  if (T.length > 1) {
    const hi = today ? T[0] : T.reduce((m, x) => (x.temp > m.temp ? x : m)), after = T.slice(T.indexOf(hi)), lo = after.reduce((m, x) => (x.temp < m.temp ? x : m));
    if (Math.round(hi.temp) - Math.round(lo.temp) >= 10 && (today || T.indexOf(hi) < 12)) out.push(`Temperature falls to ${Math.round(lo.temp)}°F by ${hourLabel(lo.h)}.`);
  }
  return out.slice(0, 2).join(' ');
}
