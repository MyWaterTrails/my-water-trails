// The date and time a paddler picked, kept while the clock moves on (owner, Dec 28). The app counts dates from today, so at midnight
// every count is one too many: a page left open showed the next date over the picked day's readings. No page code here, so
// tests/day_test.mjs can read it.
import { DAY, localMidnight } from './util.js';

export const STEP = 15 * 60e3; // the slider's steps
const firstStep = (now) => Math.floor(now / STEP) * STEP; // where today's slider starts

/** What is picked: {today: midnight of the date the app counts from, day: dates from it, t: time or null for Now, exact, ahead: t was
 *  still to come when it was picked}. Gives the same pick as it stands at `now`, or null when nothing changes:
 *  - a picked date stays that date, and becomes today when it comes;
 *  - a picked time that has passed gives way to Now. One picked after it had passed, such as this morning's Slack, stays until midnight. */
export function keepUp(p, now) {
  const today = localMidnight(now), turned = today !== p.today;
  const left = turned && p.day > 0 ? Math.round((localMidnight(p.today, p.day) - today) / DAY) : p.day; // rounded: a day is 23 or 25 hours when the clocks change
  const day = Math.max(0, left), gone = p.t != null && p.t < firstStep(now) && (turned || p.ahead) || left < 0;
  if (!turned && !gone) return null;
  return gone ? { today, day: 0, t: null, exact: false, ahead: false } : { ...p, today, day };
}
/** True when a time is still to come, to the slider's step. */
export const toCome = (t, now) => t != null && t >= firstStep(now);
/** Where today's List of current and tide events ends: with the day, or later when the second next current event or the second next tide falls on
 *  tomorrow. One end for both, so no Slack, Max, High or Low between two rows is ever left out (owner, Dec 31; the next two of each, Dec 28).
 *  `lists` are NOAA's events for the place, each {t}; one that is missing counts for nothing. */
export function listEnd(now, tomorrow, ...lists) {
  const second = (all) => { const up = (all || []).map((e) => e.t).filter((t) => t > now).sort((a, b) => a - b); return up.length ? up[Math.min(1, up.length - 1)] : 0; };
  return Math.max(tomorrow, ...lists.map((l) => second(l) + 1)); // up to, not including
}
