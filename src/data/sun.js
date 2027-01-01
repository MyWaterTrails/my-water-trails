// Sunrise, sunset and civil dusk (Predicted, computed): the equations of NOAA's Solar Calculator (Meeus, Astronomical Algorithms),
// worked out for the moment itself, not for noon, and rounded to the minute. Checked against the U.S. Naval Observatory
// in tests/sun_test.mjs. Civil dusk is when the sun's centre is 6 degrees below the horizon; at sunset its top edge touches it.
import { localMidnight } from '../util.js';
const rad = Math.PI / 180, MIN = 6e4, DAY = 864e5;
/** The sun's declination (degrees) and the equation of time (minutes) at time t (ms). */
function sunAt(t) {
  const T = (t / DAY + 2440587.5 - 2451545) / 36525;
  const L = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360, M = (357.52911 + T * (35999.05029 - 0.0001537 * T)) * rad;
  const e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T), om = (125.04 - 1934.136 * T) * rad;
  const C = Math.sin(M) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * M) * (0.019993 - 0.000101 * T) + Math.sin(3 * M) * 0.000289;
  const lam = (L + C - 0.00569 - 0.00478 * Math.sin(om)) * rad;
  const tilt = (23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * Math.cos(om)) * rad;
  const y = Math.tan(tilt / 2) ** 2, L2 = 2 * L * rad;
  const eot = 4 / rad * (y * Math.sin(L2) - 2 * e * Math.sin(M) + 4 * e * y * Math.sin(M) * Math.cos(L2) - 0.5 * y * y * Math.sin(2 * L2) - 1.25 * e * e * Math.sin(2 * M));
  return { dec: Math.asin(Math.sin(tilt) * Math.sin(lam)) / rad, eot };
}
/** day: any time near the middle of that day at the place (ms). Times are ms; NaN where the sun does not get that low, far north in summer. */
export function sunTimes(day, lat, lon) {
  const d0 = Math.floor((day + lon / 15 * 36e5) / DAY) * DAY;
  // side: -1 before noon, 1 after it; alt: the height of the sun's centre, in degrees
  const when = (alt, side) => {
    let t = day;
    for (let i = 0; i < 4; i++) {
      const { dec, eot } = sunAt(t);
      const h = Math.acos((Math.sin(alt * rad) - Math.sin(lat * rad) * Math.sin(dec * rad)) / (Math.cos(lat * rad) * Math.cos(dec * rad))) / rad;
      t = d0 + (720 - 4 * lon - eot + side * 4 * h) * MIN;
    }
    return Math.round(t / MIN) * MIN;
  };
  return { rise: when(-0.833, -1), set: when(-0.833, 1), dusk: when(-6, 1) };
}
/** Whether the sun is up at time t, by the same sunrise and sunset as the Sunset tile. */
export function isDay(t, lat, lon) { const s = sunTimes(localMidnight(t) + 12 * 36e5, lat, lon); return t >= s.rise && t < s.set; }
