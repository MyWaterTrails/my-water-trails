// Rain now (MWT-045, MWT-052): the NOAA MRMS radar rain rate at each launch, every 2 minutes, written by the radar job
// (my-water-trails-data, aws/mrms-rain) to the My Water Trails live bucket on Cloudflare R2. Conditions change
// quickly, and station rain reports are hourly and late, so for rain Now the radar leads. Radar estimate · Point.
import { getJSON, cached } from '../util.js';

export const RAIN_NOW_URL = 'https://pub-6f43b74bab06453dac8b12bed9f8915d.r2.dev/rain-now.json';
// MWT-046 (Proposed values): a rain reading older than 30 minutes moves down to the next source
export const RAIN_MAX_AGE = 30 * 60e3;

export function loadRainNow() {
  return cached('mwt14-rainnow', 60e3, () => getJSON(RAIN_NOW_URL, { retries: 1, timeout: 10e3 }));
}

/** The radar reading at a launch, or null when the launch is not in the file, the value is missing, or the radar time
 *  is older than the limit. {t, rate (in/h), flag, rqi} */
export function radarAt(j, id, now = Date.now()) {
  const pt = j && j.points && id ? j.points[id] : null, t = j ? Date.parse(j.valid) : NaN;
  // a missing, negative or non-number rate is unknown, never dry (MWT-032; the radar job already writes NOAA's missing codes as null)
  if (!pt || !Number.isFinite(pt.rate_in_hr) || pt.rate_in_hr < 0 || !Number.isFinite(t)) return null;
  if (now - t > RAIN_MAX_AGE || t - now > 5 * 60e3) return null;
  return { t, rate: pt.rate_in_hr, flag: pt.flag ?? null, rqi: pt.rqi ?? null };
}
