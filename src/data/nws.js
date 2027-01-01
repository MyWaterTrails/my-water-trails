// NWS (api.weather.gov). The raw grid forecast (forecastGridData, about 2.5 km cells) is the main source: it carries
// gusts, rain amount, visibility and, over water, wave and swell fields that the hourly text forecast does not.
// The hourly forecast adds the short text and icon. Every value is a Forecast for an Area (the grid cell).
import { getJSON, cached, HOUR, timeLabel, weekday, dateLabel, localMidnight } from '../util.js';
import PLACES from './places.json';
import ZONE_NAMES from './zone_names.json'; // NWS's own names, as its alerts write them, for the app's shore zones and the marine zones from Sandy Hook to Montauk

const H = { Accept: 'application/geo+json' };
// NWS requests try again twice before they count as failed (see getJSON).
const NWS = { headers: H, retries: 2 };
const ISO_DUR = /P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?/;
const durMs = (s) => { const m = ISO_DUR.exec(s) || []; return ((+m[1] || 0) * 24 + (+m[2] || 0)) * HOUR + (+m[3] || 0) * 60e3; };

/** Expand a grid layer {values:[{validTime:'start/PTnH', value}]} into hourly entries {t: value}. */
function hourly(layer, conv = (v) => v) {
  const out = new Map();
  for (const v of layer?.values || []) {
    if (v.value == null) continue;
    const [start, dur] = v.validTime.split('/'), t0 = Date.parse(start), n = Math.max(1, Math.round(durMs(dur) / HOUR));
    for (let i = 0; i < n; i++) out.set(t0 + i * HOUR, conv(v.value, n));
  }
  return out;
}
const kmh2mph = (v) => v / 1.609344, c2f = (v) => (v * 9) / 5 + 32, m2ft = (v) => v * 3.28084, m2mi = (v) => v / 1609.344;

export async function point(lat, lon) {
  const k = `mwt14-pt-${lat.toFixed(3)},${lon.toFixed(3)}`;
  return cached(k, 24 * HOUR, async () => {
    const p = (await getJSON(`https://api.weather.gov/points/${lat.toFixed(4)},${lon.toFixed(4)}`, NWS)).properties;
    return { office: p.gridId, x: p.gridX, y: p.gridY, grid: p.forecastGridData, hourly: p.forecastHourly, zone: p.forecastZone };
  });
}

/** Parsed grid forecast for a point: hourly Maps keyed by UTC ms. Units converted to mph, °F, in, ft, mi. */
export async function grid(pt) {
  return cached('mwt14-grid3-' + pt.office + pt.x + ',' + pt.y, 20 * 60e3, async () => {
    const j = await getJSON(pt.grid, NWS), p = j.properties;
    const ring = (j.geometry && j.geometry.coordinates && j.geometry.coordinates[0]) || [];
    const ctr = ring.length > 1 ? ring.slice(0, -1).reduce((a, c, i, r) => [a[0] + c[0] / r.length, a[1] + c[1] / r.length], [0, 0]) : null;
    const wv = (p.waveHeight && p.waveHeight.values) || [];
    const g = {
      updated: p.updateTime, cell: `${pt.office} ${pt.x},${pt.y}`, lat: ctr && ctr[1], lon: ctr && ctr[0],
      // A shoreline or land cell carries one flat 0 for the whole forecast; real water cells vary by the hour.
      waveFlat: !wv.some((x) => x.value > 0) && wv.length <= 1,
      temp: hourly(p.temperature, c2f), feels: hourly(p.apparentTemperature, c2f), wind: hourly(p.windSpeed, kmh2mph), gust: hourly(p.windGust, kmh2mph), dir: hourly(p.windDirection),
      pop: hourly(p.probabilityOfPrecipitation), qpf: hourly(p.quantitativePrecipitation, (v, n) => v / 25.4 / n), sky: hourly(p.skyCover),
      vis: hourly(p.visibility, m2mi),
      waveH: hourly(p.waveHeight, m2ft), waveP: hourly(p.wavePeriod), waveD: hourly(p.waveDirection),
      swellH: hourly(p.primarySwellHeight, m2ft), swellD: hourly(p.primarySwellDirection), swell2H: hourly(p.secondarySwellHeight, m2ft), swell2D: hourly(p.secondarySwellDirection),
      windWaveH: hourly(p.windWaveHeight, m2ft), waveP2: hourly(p.wavePeriod2),
    };
    // Maps do not survive JSON caching; store as entry arrays
    return Object.fromEntries(Object.entries(g).map(([k, v]) => [k, v instanceof Map ? [...v] : v]));
  }).then((g) => Object.fromEntries(Object.entries(g).map(([k, v]) => [k, Array.isArray(v) ? new Map(v) : v])));
}

export async function hourlyText(pt) {
  return cached('mwt14-hr-' + pt.office + pt.x + ',' + pt.y, 20 * 60e3, async () => {
    const p = (await getJSON(pt.hourly, NWS)).properties;
    return (p.periods || []).map((x) => ({ t: Date.parse(x.startTime), text: x.shortForecast, day: x.isDaytime, icon: x.icon }));
  });
}

/** Marine-relevant NWS alerts: one filter for the Marine Activity count and the Marine notices view it opens.
 *  Exact NWS event names with Marine, Shore, Coast or Storm scope in the MWT Notification Mapping (v1.1, accepted rules;
 *  plus the v1.2 marine gap rows). Land products (Flood Warning, Winter Storm Warning, Heat Advisory) stay out. */
export const MARINE_EVENTS = new Set([
  'Special Marine Warning', 'Gale Warning', 'Gale Watch', 'Storm Warning', 'Storm Watch', 'Hurricane Force Wind Warning', 'Hurricane Force Wind Watch',
  'Heavy Freezing Spray Warning', 'Heavy Freezing Spray Watch', 'Small Craft Advisory', 'Dense Fog Advisory', 'Freezing Spray Advisory', 'Low Water Advisory',
  'Marine Weather Statement', 'Hazardous Seas Warning', 'Hazardous Seas Watch', 'Brisk Wind Advisory',
  'Coastal Flood Warning', 'Coastal Flood Watch', 'Coastal Flood Advisory', 'Coastal Flood Statement',
  'High Surf Warning', 'High Surf Advisory', 'Rip Current Statement', 'Beach Hazards Statement',
  'Hurricane Warning', 'Hurricane Watch', 'Tropical Storm Warning', 'Tropical Storm Watch', 'Storm Surge Warning', 'Storm Surge Watch', 'Hurricane Local Statement', 'Extreme Wind Warning',
  'Tsunami Warning', 'Tsunami Watch', 'Tsunami Advisory', 'Tsunami Information Statement',
].map((x) => x.toLowerCase()));
export const isMarineAlert = (a) => MARINE_EVENTS.has(String(a.event || '').trim().toLowerCase());
/** Official NWS alert type from the event name (NWS terms, not ours), most serious first. */
export const NWS_LEVELS = ['Warning', 'Watch', 'Advisory', 'Statement', 'Information'];
export const nwsLevel = (ev = '') => /warning/i.test(ev) ? 'Warning' : /watch/i.test(ev) ? 'Watch' : /advisory/i.test(ev) ? 'Advisory' : /statement/i.test(ev) ? 'Statement' : 'Information';

/** One section of an NWS alert, such as WHAT or WHERE, on one line; empty when the alert has none. */
export const alertPart = (desc, key) => { const m = (desc || '').match(new RegExp('\\*\\s*' + key + '\\.\\.\\.([\\s\\S]*?)(?=\\n\\s*\\n\\s*\\*|$)')); return m ? m[1].replace(/\s+/g, ' ').trim() : ''; };
/** NWS wraps its text at a fixed width. This joins those lines and keeps what is meant to stand apart: the blank line
 *  between sections, each list item, and tables. The words are never changed. */
export const alertParagraphs = (text) => String(text || '').replace(/\r/g, '').split(/\n[ \t]*\n/).map((p) => {
  if (/\S {3,}\S|-{4,}/.test(p)) return p.replace(/^\n+|\s+$/g, ''); // a table
  return p.split('\n').map((l) => l.trim()).filter(Boolean).reduce((o, l) => !o ? l : /^[*•-]\s/.test(l) ? `${o}\n${l}` : /\w-$/.test(o) ? o + l : `${o} ${l}`, '');
}).filter(Boolean);
/** NYC in NWS area codes: the forecast and marine zones of the launches in places.json, and the five counties, which
 *  flood warnings use. */
export const NYC_CODES = new Set(['NYC005', 'NYC047', 'NYC061', 'NYC081', 'NYC085', ...PLACES.filter((p) => ['Manhattan', 'Brooklyn', 'Queens', 'Bronx', 'Staten Island'].includes(p.borough))
  .flatMap((p) => [p.nwsZone, p.nwsMarineZone]).filter(Boolean)]);
/** The short card's place line: the alert's own words, never a label of ours (owner, Dec 30). Its WHERE line, or without one the areas it
 *  lists. More than about three lines on a phone is shortened to the NWS names of the areas in view, all of them, and a count of the others;
 *  Each area in view is found by its NWS name, never by its position in the list. When one can't be found, or none is in view, the whole line stays.
 *  inView: the zone codes the screen is about. */
const PLACE_MAX = 120;
export function alertPlace(a, inView) {
  const names = String(a.area || '').split(';').map((x) => x.trim()).filter(Boolean), codes = a.codes || [];
  const whole = alertPart(a.desc, 'WHERE').replace(/\.$/, '') || names.join(', ');
  if (!whole) return 'Area not given by NWS';
  if (whole.length <= PLACE_MAX || names.length !== codes.length) return whole;
  const near = codes.filter((c) => inView?.has(c)).map((c) => names.find((n) => n.toLowerCase() === ZONE_NAMES[c]?.toLowerCase())), others = names.length - near.length;
  if (!near.length || !others || near.includes(undefined)) return whole;
  return `${near.join(', ')} and ${others} other area${others > 1 ? 's' : ''}`;
}
/** When an alert applies: start and end until it begins, then only the end. A day a week or more away gets its date, since a
 *  weekday alone would read as this week. */
export function alertWhen(a, now = Date.now()) {
  const clock = (t) => timeLabel(new Date(t)), week = localMidnight(now, 7);
  const f = (t) => `${Date.parse(t) >= week ? `${dateLabel(new Date(t))},` : weekday(new Date(t))} ${clock(t)}`, end = a.ends ? f(a.ends) : '';
  if (!(Date.parse(a.starts) > now)) return `Until ${end || 'further notice'}`;
  return !end ? `From ${f(a.starts)} until further notice` : `${f(a.starts)} to ${dateLabel(new Date(a.starts)) === dateLabel(new Date(a.ends)) ? clock(a.ends) : end}`;
}
/** An alert NWS leaves open ("until further notice") has no end, and its code says so. When its message expires it is still in
 *  force until NWS says otherwise, so that time is not shown or used as an end. */
const OPEN_ENDED = /-0{6}T0{4}Z\//;
/** Whether an alert has ended, by its own end time. An ended one never stays on screen, also when NWS cannot be reached. */
export const alertEnded = (a, now = Date.now()) => Date.parse(a.ends) <= now;

/** Active alerts for a launch: by its point, and by its NWS zones. A point query returns only the zones the point
 *  falls in, so a launch on land misses the marine zone (Dec 24: Pier 4 Beach returned the Coastal Flood Warning but
 *  not the Gale Warning for New York Harbor) and a point on the water misses the shore zone (the Battery returned only
 *  the Gale Warning). zones: the launch's shore and marine zones from places.json (nwsZone, nwsMarineZone: the NWS
 *  forecast zone containing or nearest the launch, and the marine zone within 1 nmi; none past that, as on the Hudson
 *  above the Battery). Without zones, only the point. Merged by alert ID; fails only if every lookup fails. complete is
 *  false when any lookup failed: an alert missing from that answer may still be in force. Returns {list, complete}. */
export async function alerts(lat, lon, zones = []) {
  const at = `${lat.toFixed(4)},${lon.toFixed(4)}`;
  return activeAlerts([`point=${at}`, ...zones.filter((z) => /^[A-Z]{2}Z\d{3}$/.test(z)).map((z) => `zone=${z}`)]);
}
/** Active alerts for all New York City waters: every shore and marine zone the app's launches are in, and the five counties. Used until a
 *  place is chosen, and for the water in view. NWS takes the whole list in one request. */
export const alertsNYC = () => activeAlerts([`zone=${[...NYC_CODES].sort().join(',')}`]);
async function activeAlerts(asks) {
  const got = await Promise.allSettled(asks.map((q) => getJSON(`https://api.weather.gov/alerts/active?${q}&status=actual`, NWS)));
  const ok = got.filter((x) => x.status === 'fulfilled' && Array.isArray(x.value?.features)).map((x) => x.value.features);
  if (!ok.length) throw new Error('Missing NWS alert collection');
  const complete = ok.length === asks.length;
  const seen = new Set(), features = ok.flat().filter((f) => { const id = f?.properties?.id; if (!id || seen.has(id)) return false; seen.add(id); return true; });
  const list = features.map((f) => f.properties).map((p) => ({ id: p.id, event: p.event, headline: p.headline, desc: p.description, severity: p.severity, urgency: p.urgency, starts: p.onset || null, ends: p.ends || (OPEN_ENDED.test([].concat(p.parameters?.VTEC || []).join()) ? null : p.expires), sent: p.sent, area: p.areaDesc, codes: p.geocode?.UGC || [], advice: p.instruction || '', sender: p.senderName }));
  return { list, complete };
}

/** Official NWS marine zone forecast text (ANZ338 New York Harbor). Waves in sheltered water are stated here. */
export async function marineZone(zone = 'ANZ338') {
  return cached('mwt14-mz-' + zone, 25 * 60e3, async () => {
    const j = await getJSON(`https://api.weather.gov/zones/forecast/${zone}/forecast`, NWS);
    const p = j.properties || {};
    return { zone, updated: p.updated, periods: (p.periods || []).map((x) => ({ name: x.name, text: x.detailedForecast })) };
  });
}

/** The NWS coastal marine zone that covers a point, or null where none does (the Hudson above the Battery, the upper
 *  East River). Zones change rarely, so the answer is kept for a week. */
const zoneAtPoint = async (lat, lon) => {
  const j = await getJSON(`https://api.weather.gov/zones?type=coastal&point=${lat.toFixed(4)},${lon.toFixed(4)}`, NWS);
  const f = (j.features || [])[0];
  return f ? { id: f.properties.id, name: f.properties.name } : null;
};
/** Launches sit on the shoreline, often just outside a zone's water outline, so when the point itself has no zone this
 *  looks at the water 0.25 and then 0.5 nmi around it (8 directions) and takes the zone found closest. */
export async function coastalZoneAt(lat, lon) {
  return cached(`mwt14-cz2-${lat.toFixed(3)},${lon.toFixed(3)}`, 7 * 24 * 3600e3, async () => {
    const here = await zoneAtPoint(lat, lon);
    if (here) return { ...here, dist: 0 };
    const kx = 1 / (60 * Math.cos((lat * Math.PI) / 180)), ky = 1 / 60;
    let failed = 0; // an answer that did not come is not "no zone": then nothing is kept, and it is asked again
    for (const r of [0.25, 0.5]) {
      const tries = [0, 45, 90, 135, 180, 225, 270, 315].map((a) => [lat + r * ky * Math.cos((a * Math.PI) / 180), lon + r * kx * Math.sin((a * Math.PI) / 180)]);
      const got = (await Promise.all(tries.map(([a, b]) => zoneAtPoint(a, b).catch(() => { failed++; return null; })))).find(Boolean);
      if (got) return { ...got, dist: r };
    }
    if (failed) throw new Error('NWS did not say which zones are around this point');
    return null;
  });
}

export const valueAt = (map, t) => (map && map.has(t) ? map.get(t) : null);

/** Observed wind at an NWS station (e.g. KLGA) since local midnight, as hourly rows in knots like NOAA's:
 *  {t, kt, gust, dir}. NWS reports a gust only when the wind varies 10 kt or more between peaks and lulls, so gust
 *  is often null. Calm comes as 0 from 0 degrees, which is no direction, so it never gives the hour one. */
/** Hourly measured air temperature (°F) at an NWS station since a time: fills the early hours of today that the grid
 *  forecast no longer carries, so the day's high and low cover the whole day (decision, Dec 19). */
export async function stationTemps(id, since) {
  return cached(`mwt14-nwstemp-${id}-${Math.floor(Date.now() / (20 * 60e3))}`, 20 * 60e3, async () => {
    const j = await getJSON(`https://api.weather.gov/stations/${id}/observations?start=${new Date(since).toISOString()}`, NWS);
    const by = new Map();
    for (const f of j.features || []) {
      const pr = f.properties, t = Date.parse(pr.timestamp), c = pr.temperature && pr.temperature.value; if (!Number.isFinite(t) || c == null) continue;
      const h = Math.floor(t / HOUR) * HOUR, o = by.get(h) || { n: 0, f: 0 }; o.n++; o.f += c2f(c); by.set(h, o);
    }
    return by.size ? { id, rows: [...by].map(([t, o]) => ({ t, f: o.f / o.n })).sort((a, b) => a.t - b.t) } : null;
  });
}
/** The newest measured rain at an NWS station in the past 2 hours: {id, t, inches (past hour), text}. Only reports that
 *  carry a past-hour amount count (routine hourly reports, and special reports when they include one). Null if none. */
export async function stationRain(id) {
  return cached(`mwt14-nwsrain-${id}-${Math.floor(Date.now() / (5 * 60e3))}`, 5 * 60e3, async () => {
    const j = await getJSON(`https://api.weather.gov/stations/${id}/observations?start=${new Date(Date.now() - 2 * HOUR).toISOString()}`, NWS);
    let best = null;
    for (const f of j.features || []) {
      const p = f.properties, t = Date.parse(p.timestamp), mm = p.precipitationLastHour && p.precipitationLastHour.value;
      if (!Number.isFinite(t) || mm == null) continue;
      if (!best || t > best.t) best = { id, t, inches: mm / 25.4, text: p.textDescription || '' };
    }
    return best;
  });
}
export async function stationWind(id, since) {
  return cached(`mwt14-nwsobs-${id}`, 5 * 60e3, async () => {
    const j = await getJSON(`https://api.weather.gov/stations/${id}/observations?start=${new Date(since).toISOString()}`, NWS);
    const KT = 0.539957, by = new Map(); let latest = null;
    for (const f of j.features || []) {
      const p = f.properties, t = Date.parse(p.timestamp), ws = p.windSpeed && p.windSpeed.value; if (!Number.isFinite(t) || ws == null) continue;
      const kt = ws * KT, gv = p.windGust && p.windGust.value, gust = gv == null ? null : gv * KT, dir = p.windDirection && p.windDirection.value;
      if (!latest || t > latest.t) latest = { t, kt, gust, dir: dir ?? null };
      const h = Math.floor(t / HOUR) * HOUR, o = by.get(h) || { t: h, n: 0, kt: 0, gust: null, dir: null };
      o.n++; o.kt += kt; if (gust != null) o.gust = Math.max(o.gust ?? 0, gust); if (dir != null && kt > 0) o.dir = dir; by.set(h, o);
    }
    const rows = [...by.values()].map((o) => ({ t: o.t, kt: o.kt / o.n, gust: o.gust, dir: o.dir })).sort((a, b) => a.t - b.t);
    return rows.length ? { id, rows, latest, kind: 'nws' } : null;
  });
}
