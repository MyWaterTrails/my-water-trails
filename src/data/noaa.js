// NOAA CO-OPS: current stations and predictions, tide stations and predictions, water temperature.
// Ported from Water Trail Explorer. Rules kept: harmonic stations use NOAA's native six-minute series with linear
// interpolation between adjacent samples; other stations use NOAA's series when offered, otherwise the Table 3
// estimate between published Slack and Max (marked estimated). Slack is shown for a published Slack in the step.
import { getJSON, cached, kept, lsGet, lsSet, DAY, nm } from '../util.js';

export const NOAA = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter';
export const MDAPI = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json';
// NYC harbor plus Long Island's south shore inlets (Jones, Fire Island / Democrat Point) and western Long Island Sound
// (decision, Dec 18). Only stations on screen load their predictions.
/** The waters the app covers, as far as the Nautical Chart goes and Montauk: boxes, and a circle where only stations that close are kept.
 *  - New York Harbor, the south shore inlets and western Long Island Sound; the Sound's Connecticut side to Stamford and Rowayton;
 *  - the Hudson to Newburgh and Beacon (owner, Dec 28, 29 and 31);
 *  - Montauk (owner, Dec 29: "NOAA has at least 9 current and 3 tide stations within 10 miles of Montauk. The app just doesn't keep them", "Add
 *    these"). The next current stations there are 10.9 miles off. */
const COVERED = [{ s: 40.45, n: 41.05, w: -74.3, e: -72.9 }, { s: 41.0, n: 41.1, w: -73.65, e: -73.425 }, { s: 41.0, n: 41.55, w: -74.05, e: -73.8 }, { lat: 41.0359, lon: -71.9545, mi: 10.5 }];
export const inArea = (x) => COVERED.some((a) => (a.mi ? nm(a, x) * 1.15078 <= a.mi : x.lat > a.s && x.lat < a.n && x.lon > a.w && x.lon < a.e));
const gmt = (t) => Date.parse(String(t).trim().replace(' ', 'T') + 'Z');
const ymd = (d) => new Date(d).toISOString().slice(0, 10).replace(/-/g, '');
/** A value from NOAA. An empty one is missing, never 0: NOAA leaves the text empty when a sensor or a prediction has nothing for that time. */
const num = (x) => (x == null || String(x).trim() === '' ? NaN : Number(x));

async function api(p) {
  const j = await getJSON(NOAA + '?' + new URLSearchParams({ units: 'english', time_zone: 'gmt', format: 'json', application: 'MyWaterTrails', ...p }));
  if (j.error) throw new Error(j.error.message || 'NOAA error');
  return j;
}

/** Every NOAA current prediction station in the harbor box, one entry per station (shallowest bin), as the earlier
 *  Explorer did. No filter on NOAA's type code: v14 kept only "H" and "S" and lost stations NOAA codes otherwise.
 *  Stations within 0.2 nautical miles of a kept one are dropped, harmonic stations first. It was 0.55, which left out stations
 *  in another channel, such as the one east of Roosevelt Island and the south end of the Harlem River (MWT-042, Dec 29).
 *  stationTypes records what NOAA sent, for the diagnostics page. */
export let stationTypes = {};
export function keepApart(list) {
  const d = [];
  for (const s of [...list].sort((a, b) => (a.type === 'H' ? 0 : 1) - (b.type === 'H' ? 0 : 1))) if (!d.some((k) => nm(k, s) < 0.2)) d.push(s);
  return d;
}
export async function currentStations() {
  const c = lsGet('mwt14-cst7', null);
  if (c && Date.now() - c.at < 14 * DAY) { stationTypes = c.types || {}; return c.d; }
  const j = await getJSON(MDAPI + '?type=currentpredictions');
  const byId = {}, types = {};
  for (const x of j.stations || []) {
    const s = { id: String(x.id), name: String(x.name || x.id), lat: +x.lat, lon: +(x.lng ?? x.lon), bin: x.currbin ?? null, depth: x.depth != null ? +x.depth : null, dt: x.depthType || null, type: x.type || null };
    if (!Number.isFinite(s.lat) || !Number.isFinite(s.lon) || !inArea(s)) continue;
    const o = byId[s.id]; // shallowest bin: paddlers are at the surface
    if (!o || (s.depth != null && (o.depth == null || s.depth < o.depth))) byId[s.id] = s;
  }
  for (const s of Object.values(byId)) types[s.type ?? 'none'] = (types[s.type ?? 'none'] || 0) + 1;
  const d = keepApart(Object.values(byId));
  types.kept = d.length; stationTypes = types;
  lsSet('mwt14-cst7', { at: Date.now(), d, types });
  return d;
}

export async function tideStations() {
  const c = lsGet('mwt14-tst4', null);
  if (c && Date.now() - c.at < 14 * DAY) return c.d;
  const j = await getJSON(MDAPI + '?type=tidepredictions');
  const d = (j.stations || []).map((x) => ({ id: String(x.id), name: String(x.name || x.id), lat: +x.lat, lon: +(x.lng ?? x.lon) })).filter(inArea);
  lsSet('mwt14-tst4', { at: Date.now(), d });
  return d;
}

function parseCurrent(j, eventsOnly) {
  const cp = j?.current_predictions?.cp;
  if (!Array.isArray(cp)) return [];
  return cp.map((e) => {
    let v = num(e.Velocity_Major); const ty = String(e.Type ?? '').toLowerCase();
    if (ty === 'slack') v = 0; else if (eventsOnly && ty === 'ebb' && v > 0) v = -v; else if (eventsOnly && ty === 'flood' && v < 0) v = -v;
    return { t: gmt(e.Time), v, ty, fd: num(e.meanFloodDir), ed: num(e.meanEbbDir) };
  }).filter((e) => Number.isFinite(e.t) && Number.isFinite(e.v) && (!eventsOnly || ['flood', 'ebb', 'slack'].includes(e.ty))).sort((a, b) => a.t - b.t);
}

/** Events (Slack, Max Flood, Max Ebb) for 16 days. Throws if NOAA cannot be reached. */
export async function currentEvents(s, from = Date.now() - DAY, hours = 16 * 24) {
  const start = new Date(from);
  const p = { product: 'currents_predictions', station: s.id, begin_date: ymd(start), range: String(hours), interval: 'MAX_SLACK' };
  if (s.bin != null) p.bin = s.bin;
  return kept(`mwt14-cpe-${s.id}-${ymd(start)}-${hours}`, 6 * 3600e3, async () => { const l = parseCurrent(await api(p), true); if (!l.length) throw new Error('NOAA sent no times for ' + s.id); return l; }); // when it is busy NOAA now and then answers with nothing: that is not an answer, so it is asked again
}
/** Merge event lists by time, keeping one entry per published event. */
export function mergeEvents(a, b) { const m = new Map(); for (const e of [...(a || []), ...(b || [])]) m.set(e.t + e.ty, e); return [...m.values()].sort((x, y) => x.t - y.t); }
/** Do two replies for a station give the same Slack and Max times? null when they share no time to compare. */
export function sameTimes(a, b) {
  const ev = (l) => (l || []).filter((e) => ['flood', 'ebb', 'slack'].includes(e.ty)), A = ev(a), B = ev(b); if (!A.length || !B.length) return null;
  const near = 7 * 60e3, lo = Math.max(A[0].t, B[0].t) - near, hi = Math.min(A.at(-1).t, B.at(-1).t) + near, cut = (l) => l.filter((e) => e.t >= lo && e.t <= hi), x = cut(A), y = cut(B);
  if (hi - lo < 6 * 3600e3) return null;
  return x.length === y.length && x.every((e, i) => e.ty === y[i].ty && Math.abs(e.t - y[i].t) <= near);
}
/** Slack and Max times that two replies agree on. Of some 3,000 checked replies one had every time about three hours off (Macombs
 *  Dam Bridge, Dec 27), which would turn an arrow the wrong way. A smaller station is asked twice anyway (NOAA answers the
 *  6-minute question for it with its Slack and Max times), so the two are compared. When they differ, NOAA is asked once more and
 *  the pair that agrees is used; with no pair nothing is shown. known: what is already loaded, fresh: new lists, second: the other reply. */
export async function agreedEvents(s, from, known, fresh, second, again = currentEvents) {
  if (!sameTimes(second, second)) second = await again(s, from - DAY, 96).catch(() => []);
  if (fresh.length && !sameTimes(second, second)) throw new Error('NOAA sent no second reply for ' + s.id); // one reply alone is never shown
  const lists = [known, ...fresh].filter((l) => l && l.length), all = (l) => lists.reduce((m, x) => mergeEvents(m, x), l);
  if (lists.every((l) => sameTimes(l, second) !== false && lists.every((k) => sameTimes(l, k) !== false))) return { events: all([]), changed: false };
  const third = await again(s, from - DAY, 97), good = lists.filter((l) => sameTimes(l, third) !== false);
  if (![...lists, second].some((l) => sameTimes(l, third))) throw new Error('NOAA sent different times for ' + s.id);
  return { events: good.reduce((m, x) => mergeEvents(m, x), third), changed: good.length < lists.length || sameTimes(second, third) === false, dropped: !!(known && known.length) && !good.includes(known) };
}
/** NOAA's own speed and direction (vel_type speed_dir), added to the flood and ebb series at the same times. The series alone
 *  gives only the part of the flow along the average flood and ebb line, so its arrows could point well off the real direction
 *  (at Dimond Reef by 35 to 86 degrees, Dec 27). NOAA offers this for harmonic stations only. */
export function addDirection(series, j) {
  const cp = j?.current_predictions?.cp, m = new Map();
  for (const e of Array.isArray(cp) ? cp : []) { const sp = num(e.Speed), dir = num(e.Direction); if (Number.isFinite(sp) && Number.isFinite(dir) && dir >= 0 && dir <= 360) m.set(gmt(e.Time), { sp, dir: dir % 360 }); }
  return series.map((e) => (m.has(e.t) ? { ...e, ...m.get(e.t) } : e));
}
/** NOAA's 6-minute series for the 60 hours starting at `from` (ms), enough for today's slider, which runs 24 hours ahead of now. Harmonic stations always have one; NOAA may also
 *  compute one for a subordinate station. If NOAA declines, return [] and the map estimates between published events. */
export async function currentSeries(s, from, again = false) {
  const p = { product: 'currents_predictions', station: s.id, begin_date: ymd(from), interval: '6' }, day = `${s.id}-${ymd(from)}${again ? '-2' : ''}`; // again: a second reply, asked with other lengths
  if (s.bin != null) p.bin = s.bin;
  const get = async () => parseCurrent(await ask(p, 'Velocity_Major', again ? ['66', '68'] : ['60', '62', '64']), false);
  if (s.type !== 'H') return kept(`mwt14-cps5-${day}`, 6 * 3600e3, async () => { try { return await get(); } catch (e) { return []; } });
  // without the direction the series is still useful; the store asks for the direction again a little later
  const own = async () => ({ current_predictions: { cp: (await ask({ ...p, vel_type: 'speed_dir' }, 'Direction', again ? ['67', '69'] : ['61', '63', '65'])).current_predictions.cp.map((e) => ({ Time: e.Time, Speed: e.Speed, Direction: e.Direction })) } });
  const [ser, dir] = await Promise.all([kept(`mwt14-cps5-${day}`, 6 * 3600e3, get), kept(`mwt14-dir1-${day}`, 6 * 3600e3, own).catch(() => null)]);
  return dir ? addDirection(ser, dir) : ser;
}
/** Does a 6-minute series run with the published Max times (or high and low tides)? null when they share nothing strong enough to compare.
 *  At each such time the series must give the published value. When every time in one of the two is hours off, it does not. */
export function runsWith(series, peaks, off) {
  let k = 0, n = 0, good = 0;
  for (const e of peaks) {
    while (k < series.length && series[k].t < e.t) k++;
    if (k === 0 || k >= series.length) continue;
    const a = series[k - 1], b = series[k], q = e.t - a.t < b.t - e.t ? a : b; if (Math.abs(q.t - e.t) > 6 * 60e3) continue;
    n++; if (Math.abs(q.v - e.v) <= off(e.v)) good++;
  }
  return n ? good > n / 2 : null;
}
/** Two replies about the same water, held against each other: the pair as it is when it agrees, else both are asked for again and the pair that
 *  agrees is used. With no pair it fails, so nothing is shown. Gives [list, series, was the list replaced, was anything asked again]. */
async function agreeing(list, series, fits, askList, askSeries, name) {
  if (fits(series, list) !== false) return [list, series, false, false];
  const [ser, li] = await Promise.all([askSeries().catch(() => null), askList().catch(() => null)]);
  if (ser && fits(ser, list) === true) return [list, ser, false, true];
  if (li && fits(series, li) === true) return [li, series, true, true];
  if (ser && li && fits(ser, li) === true) return [li, ser, true, true];
  throw new Error('NOAA sent different times for ' + name);
}
const maxes = (events) => (events || []).filter((e) => (e.ty === 'flood' || e.ty === 'ebb') && Math.abs(e.v) >= 0.3), CURRENT_OFF = (v) => Math.max(0.15, Math.abs(v) * 0.25);
/** Do NOAA's own speed and direction belong to the flood and ebb series they were added to? Over a tide the water runs with the flood
 *  where the series says flood, at no less than its speed. null when there is nothing to compare. */
export function ownFits(series) {
  let n = 0, good = 0;
  for (const e of series) {
    if (e.sp == null || Math.abs(e.v) < 0.3) continue; const mean = e.v > 0 ? e.fd : e.ed; if (!Number.isFinite(mean)) continue;
    n++; if (e.sp >= Math.abs(e.v) - 0.15 && Math.cos(((e.dir - mean) * Math.PI) / 180) > 0) good++;
  }
  return n ? good > n * 0.8 : null;
}
/** Slack and Max times and the 6-minute series of a main station, held against each other. Now and then every time in one of NOAA's replies is
 *  about three hours off (Macombs Dam Bridge, Dec 27; Rockaway Inlet Entrance, Dec 30, in the speeds), which would turn an arrow the wrong way.
 *  When they differ NOAA is asked for both again, and the pair that agrees is used; with no pair nothing is shown. A direction that does not
 *  belong to the series is asked for again too, and left out when it still does not. known: events already loaded, fresh: new lists. */
export async function mainStation(s, from, known, fresh, first, ask2 = (x, f) => currentSeries(x, f, true), again = currentEvents) {
  const all = fresh.reduce((m, l) => mergeEvents(m, l), known || []); let two = null;
  const [events, series, dropped, changed] = await agreeing(all, first, (ser, ev) => runsWith(ser, maxes(ev), CURRENT_OFF), () => again(s, from - DAY, 97), async () => (two = await ask2(s, from)), s.id), r = { events, series, dropped, changed };
  if (ownFits(r.series) === false) {
    r.changed = true; two ||= await ask2(s, from).catch(() => null);
    const own = two && ownFits(two) === true ? new Map(two.filter((e) => e.sp != null).map((e) => [e.t, e])) : null, bare = r.series.map(({ sp, dir, ...e }) => e);
    const mended = own && bare.map((e) => (own.has(e.t) ? { ...e, sp: own.get(e.t).sp, dir: own.get(e.t).dir } : e));
    r.series = mended && ownFits(mended) === true ? mended : bare;
  }
  return r;
}
/** NOAA keeps a reply for a while and gives it to the next request for the same station, day and length, whatever vel_type that
 *  request asks for (seen Dec 27: a speed_dir request got the flood and ebb series back, and the other way round). So each kind
 *  is asked for with its own length, a reply of the other kind is never used, and another length is tried instead. */
async function ask(p, field, ranges) {
  for (const range of ranges) {
    const j = await api({ ...p, range }), cp = j?.current_predictions?.cp;
    if (!Array.isArray(cp)) break;
    if (!cp.length && field === 'Velocity_Major') return j;
    if (cp.some((e) => Number.isFinite(num(e[field])))) return j;
  }
  throw new Error('NOAA sent no ' + field);
}
/** True when a main station's series still lacks NOAA's own direction. */
export const lacksDirection = (s, ser) => s.type === 'H' && !!ser && ser.length > 0 && !ser.some((e) => e.sp != null);
/** Merge series chunks into one sorted, de-duplicated array. */
export const mergeSeries = (...arrs) => { const m = new Map(); for (const a of arrs) for (const e of a || []) m.set(e.t, { ...m.get(e.t), ...e }); return [...m.values()].sort((a, b) => a.t - b.t); }; // a row that came without its direction never wipes one that has it

/** True when the published events run from before a to after b with no long gap: a speed can be given at any time between. */
export function eventsCover(pred, a, b) {
  const ev = (pred && pred.events) || [], i = ev.findLastIndex((e) => e.t <= a), j = ev.findIndex((e) => e.t >= b);
  if (i < 0 || j < 0) return false;
  for (let k = i; k < j; k++) if (ev[k + 1].t - ev[k].t > 9 * 3600e3) return false;
  return true;
}
/** True when a station's loaded predictions span the whole day a to b: its events and, for a main station, the 6-minute series too. */
export const coversDay = (s, pred, a, b) => eventsCover(pred, a, b) && (s.type !== 'H' || (pred.series || []).filter((e) => e.t >= a && e.t < b).length >= 0.95 * (b - a) / (6 * 60e3));

const HALF_STEP = 7.5 * 60e3; // the slider moves in 15-minute steps
/** Speed at t between two published events, by the method of NOAA's Tidal Current Tables (Table 3):
 *  current rises from slack to maximum, and falls from maximum to slack, along a sine curve. */
function table3(ev, t) {
  const k = ev.findIndex((e) => e.t > t);
  if (k <= 0) return null;
  const a = ev[k - 1], b = ev[k], span = b.t - a.t;
  if (span <= 0 || span > 9 * 3600e3) return null; // no published neighbour close enough: show nothing
  if (a.ty === 'slack' && b.ty !== 'slack') return { v: b.v * Math.sin((Math.PI / 2) * (t - a.t) / span), row: b };
  if (a.ty !== 'slack' && b.ty === 'slack') return { v: a.v * Math.sin((Math.PI / 2) * (b.t - t) / span), row: a };
  return null; // max to max (the current does not reach slack) or slack to slack: NOAA gives no basis for a speed
}
/** NOAA's own flow at t as {kt, dir}, between two 6-minute rows, or null where NOAA gives no direction. */
function flowAt(series, t) {
  const k = series.findIndex((e) => e.t >= t); if (k < 0) return null;
  const b = series[k], a = b.t === t ? b : series[k - 1];
  if (!a || a.sp == null || b.sp == null || b.t - a.t > 6 * 60e3 + 1000) return null;
  const f = b.t === a.t ? 0 : (t - a.t) / (b.t - a.t), rad = Math.PI / 180, part = (fn) => (1 - f) * a.sp * fn(a.dir * rad) + f * b.sp * fn(b.dir * rad);
  const x = part(Math.sin), y = part(Math.cos), dir = (Math.atan2(x, y) / rad + 360) % 360;
  return { kt: Math.hypot(x, y), dir };
}
// At a published Slack the flow along the channel stops, but water can still move across it. NOAA calls a quarter knot or less
// weak and variable, so above that the arrow and its speed stay on the map instead of a Slack bar.
const SLACK_MAX_KT = 0.25;
/** Some stations have an Ebb speed from NOAA and no direction for it, so there was no arrow through every Ebb. The direction is then ours: the reverse
 *  of NOAA's own Flood direction there, and the app says so. NOAA's direction always wins. Checked on Dec 31 at all 155 stations in the app's waters
 *  with predictions: only five lack it, all on the Hudson (Dobbs Ferry, Tarrytown, Ossining, Peekskill, West Point), where the reverse follows the
 *  river's course on the chart within 25 degrees. At the Hudson's stations with both directions it is within 14 degrees of NOAA's Ebb. Off points and
 *  in bay mouths it can be further off, so tests/hudson.py names any new station that comes to need this. */
const reverse = (d) => (Number.isFinite(d) && d >= 0 && d <= 360 ? (d + 180) % 360 : null);
/** Current at time t for a station: {kt, type: flood|ebb|slack, or null when it runs across the channel, dir (TO), ownDir when that direction is ours, estimated, source, axis} or null. kt and dir are NOAA's
 *  own speed and direction where NOAA gives them; axis is the signed flood and ebb part, which the chart line draws.
 *  Order: a published Slack within this 15-minute step; NOAA's 6-minute series; the Table 3 estimate between events. */
export function currentAt(s, pred, t) {
  if (!pred) return null;
  const ev = pred.events || [], series = pred.series || [];
  const floodDir = ev.map((e) => e.fd).find((x) => Number.isFinite(x) && x >= 0 && x <= 360);
  const exact = ev.find((e) => e.t === t);
  const slack = exact?.ty === 'slack' ? exact : ev.find((e) => e.ty === 'slack' && Math.abs(e.t - t) < HALF_STEP);
  // judged at the Slack itself: near it a strong current is already building, and that step still says Slack (decision, Dec 17)
  const flow = flowAt(series, t), moving = flow && flow.kt > SLACK_MAX_KT, turn = slack && flowAt(series, slack.t);
  if (slack && !(turn && turn.kt > SLACK_MAX_KT)) return { kt: 0, type: 'slack', dir: floodDir ?? null, estimated: false, source: 'event', event: slack };
  let v, row = exact, estimated = false, source = 'event';
  if (exact) v = exact.v;
  else {
    const k = series.length ? series.findIndex((e) => e.t >= t) : -1;
    if (k >= 0 && series[k].t === t) { row = series[k]; v = row.v; source = 'series'; }
    else if (k > 0 && series[k].t - series[k - 1].t <= 6 * 60e3 + 1000) {
      const a = series[k - 1], b = series[k]; row = a; v = a.v + ((b.v - a.v) * (t - a.t)) / (b.t - a.t); source = 'series'; // within NOAA's own 6-minute curve: not an estimate
    } else {
      const e = table3(ev, t);
      if (!e) return null;
      v = e.v; row = e.row; estimated = true; source = 'table3';
    }
  }
  if (!Number.isFinite(v)) return null;
  if (Math.abs(v) < 0.05 && !moving) return { kt: 0, type: 'slack', dir: floodDir ?? null, estimated: true, source, event: null };
  // Flood and Ebb name the flow along the channel. When most of the water moves across it, as around some Slacks, neither
  // word is true: type is null and only the speed and direction are given (Spuyten Duyvil at its Slack, Dec 28, 2:23 AM: 0.5 kt toward NW).
  const type = flow && Math.abs(v) < 0.5 * flow.kt ? null : v > 0 ? 'flood' : 'ebb', f = type === 'flood' ? 'fd' : 'ed';
  if (flow) return { kt: flow.kt, type, dir: flow.dir, estimated, source, axis: v };
  const dir = [row?.[f], ...ev.map((e) => e[f])].find((x) => Number.isFinite(x) && x >= 0 && x <= 360);
  const own = dir == null && type === 'ebb' ? reverse(floodDir) : null;
  if (dir == null && own == null) return null;
  return { kt: Math.abs(v), type, dir: (dir ?? own) % 360, ...(own != null ? { ownDir: true } : {}), estimated: estimated || s.type === 'H', source, axis: v }; // a main station without NOAA's own direction: only the average one is known
}
/** Whether a station's Ebb direction is ours: NOAA's events have an Ebb and none has a direction for it. */
export const ebbIsOurs = (events) => (events || []).some((e) => e.ty === 'ebb') && events.every((e) => reverse(e.ed) == null) && events.some((e) => reverse(e.fd) != null);
export const nextEvent = (pred, t, ty) => (pred?.events || []).find((e) => e.t > t && (!ty || e.ty === ty)) || null;

/** Tide high/low events for 16 days, MLLW, feet. */
export async function tideHilo(id, from = Date.now() - DAY, hours = 16 * 24) {
  const start = new Date(from);
  return kept(`mwt14-th-${id}-${ymd(start)}-${hours}`, 6 * 3600e3, async () => { const l = ((await api({ product: 'predictions', station: id, datum: 'MLLW', begin_date: ymd(start), interval: 'hilo', range: String(hours) })).predictions || []).map((p) => ({ t: gmt(p.t), v: num(p.v), type: p.type })).filter((p) => Number.isFinite(p.t) && Number.isFinite(p.v)); if (!l.length) throw new Error('NOAA sent no tides for ' + id); return l; }); // as with currents, a reply with nothing in it is no answer
}
/** Merge high/low lists by time. */
export const mergeHilo = (a = [], b = []) => { const m = new Map(); for (const e of [...a, ...b]) m.set(e.t, e); return [...m.values()].sort((x, y) => x.t - y.t); };
/** Tide 6-minute series for 36 hours from `from`. */
export async function tideSeries(id, from, again = false) {
  return kept(`mwt14-ts3-${id}-${ymd(from)}${again ? '-2' : ''}`, 6 * 3600e3, async () => ((await api({ product: 'predictions', station: id, datum: 'MLLW', begin_date: ymd(from), interval: '6', range: again ? '66' : '60' })).predictions || []).map((p) => ({ t: gmt(p.t), v: num(p.v) })).filter((p) => Number.isFinite(p.t) && Number.isFinite(p.v)));
}
/** High and low tides and the 6-minute series of a station, held against each other the same way. */
export async function tidePair(id, from, hilo, first, askSeries = (i, f) => tideSeries(i, f, true), again = tideHilo) {
  const [h, series, dropped] = await agreeing(hilo, first, (ser, l) => runsWith(ser, l, () => 0.35), () => again(id, from - DAY, 97), () => askSeries(id, from), id); return { hilo: h, series, dropped };
}
/** Tide Height at t: from the 6-minute series when covered, else cosine between published high/low (estimated). */
export function tideAt(tp, t) {
  if (!tp) return null;
  const s = tp.series || [];
  if (s.length && t >= s[0].t && t <= s[s.length - 1].t) {
    const k = s.findIndex((e) => e.t >= t), b = s[k], a = s[Math.max(0, k - 1)];
    const h = b.t === t ? b.v : a.v + ((b.v - a.v) * (t - a.t)) / (b.t - a.t || 1);
    const ahead = s[Math.min(s.length - 1, k + 2)];
    return { h, rising: ahead.v > h, estimated: false };
  }
  const ev = tp.hilo || [];
  for (let i = 0; i < ev.length - 1; i++) if (ev[i].t <= t && ev[i + 1].t > t) {
    const a = ev[i], b = ev[i + 1], f = (t - a.t) / (b.t - a.t);
    return { h: a.v + ((b.v - a.v) * (1 - Math.cos(Math.PI * f))) / 2, rising: b.type === 'H', estimated: true };
  }
  return null;
}

/** The stations where NOAA measures water temperature, from its own list. */
export async function waterStations() {
  const c = lsGet('mwt14-wst1', null);
  if (c && Date.now() - c.at < 14 * DAY) return c.d;
  const j = await getJSON(MDAPI + '?type=watertemp');
  if (!(j.stations || []).length) throw new Error('NOAA sent no water temperature stations'); // not an answer: "none near" is only said with the list in hand
  const d = j.stations.map((x) => ({ id: String(x.id), name: String(x.name || x.id), lat: +x.lat, lon: +(x.lng ?? x.lon) })).filter(inArea);
  lsSet('mwt14-wst1', { at: Date.now(), d });
  return d;
}
/** Latest measured water temperature (°F) at one station: {f, t}. null when NOAA has no reading for it; throws when NOAA did not answer. */
export const WATER_MAX_AGE = 6 * 3600e3;
export async function waterTemp(id) {
  let j; try { j = await api({ product: 'water_temperature', station: id, date: 'latest' }); } catch (e) { if (/no data was found/i.test(e.message)) return null; throw e; }
  const d = (j.data || []).at(-1), r = d && { f: num(d.v), t: gmt(d.t) };
  return r && Number.isFinite(r.f) && Date.now() - r.t < WATER_MAX_AGE ? r : null;
}

// NOAA Tidal Current Tables naming: a slack is "before Flood" or "before Ebb" according to the
// published maximum that follows it (or, failing that, the opposite of the one before it).
// Never inferred from tide height. Plain "Slack" when neither neighbour is in the published data.
export function slackPhase(events, e) {
  if (!e || e.ty !== 'slack' || !events) return null;
  const nx = events.find((x) => x.t > e.t && (x.ty === 'flood' || x.ty === 'ebb'));
  if (nx) return nx.ty;
  let pv = null; for (const x of events) { if (x.t >= e.t) break; if (x.ty === 'flood' || x.ty === 'ebb') pv = x; }
  return pv ? (pv.ty === 'flood' ? 'ebb' : 'flood') : null;
}
export function slackName(events, e) { const ph = slackPhase(events, e); return ph ? `Slack before ${ph === 'flood' ? 'Flood' : 'Ebb'}` : 'Slack'; }

// ---------- observation ("data") stations: Actual readings ----------
// Listed from NOAA's own station metadata (MDAPI types waterlevels, met and currents = real-time current meters),
// never typed in by hand. Each type is fetched independently; one failing does not hide the others.
export async function obsStations() {
  const c = lsGet('mwt14-obs3', null);
  if (c && Date.now() - c.at < 14 * DAY) return c.d;
  const types = [['waterlevels', 'wl'], ['met', 'met'], ['currents', 'cur']];
  const res = await Promise.allSettled(types.map(([t]) => getJSON(MDAPI + '?type=' + t)));
  if (res.every((r) => r.status !== 'fulfilled')) throw new Error('NOAA station lists unavailable');
  const byId = {};
  res.forEach((r, i) => {
    if (r.status !== 'fulfilled') return;
    for (const x of r.value.stations || []) {
      const s = { id: String(x.id), name: String(x.name || x.id), lat: +x.lat, lon: +(x.lng ?? x.lon) };
      if (!Number.isFinite(s.lat) || !inArea(s)) continue;
      const o = byId[s.id] || (byId[s.id] = { ...s, wl: false, met: false, cur: false, bin: null });
      o[types[i][1]] = true;
      if (types[i][1] === 'cur' && x.currbin != null) o.bin = x.currbin;
    }
  });
  const d = Object.values(byId);
  lsSet('mwt14-obs3', { at: Date.now(), d });
  return d;
}

/** Latest Actual readings for an observation station. Each value is null when NOAA has no recent reading. */
export async function obsLatest(s) {
  const one = async (p) => { try { const j = await api({ station: s.id, ...p }); const d = (j.data || []).filter((r) => r && (r.v != null || r.s != null)); return d.length ? d[d.length - 1] : null; } catch (e) { return null; } };
  const fresh = (r, h = 3) => r && Date.now() - gmt(r.t) < h * 3600e3;
  const wlP = s.wl ? one({ product: 'water_level', date: 'latest', datum: 'MLLW' }) : null;
  const metOk = s.wl || s.met;
  const [wl, wind, air, water, cur] = await Promise.all([
    wlP,
    metOk ? one({ product: 'wind', date: 'latest' }) : null,
    metOk ? one({ product: 'air_temperature', date: 'latest' }) : null,
    metOk ? one({ product: 'water_temperature', date: 'latest' }) : null,
    s.cur ? one({ product: 'currents', range: '1', ...(s.bin != null ? { bin: String(s.bin) } : {}) }) : null,
  ]);
  return {
    at: Date.now(),
    wl: fresh(wl) && Number.isFinite(num(wl.v)) ? { ft: num(wl.v), t: gmt(wl.t) } : null,
    // CO-OPS english units: wind in knots; direction is where the wind comes FROM
    wind: fresh(wind) && Number.isFinite(num(wind.s)) ? { kt: num(wind.s), dir: num(wind.d), gust: Number.isFinite(num(wind.g)) ? num(wind.g) : null, t: gmt(wind.t) } : null,
    air: fresh(air) && Number.isFinite(num(air.v)) ? { f: num(air.v), t: gmt(air.t) } : null,
    water: fresh(water) && Number.isFinite(num(water.v)) ? { f: num(water.v), t: gmt(water.t) } : null,
    // observed currents: knots, direction TOWARD which the water flows (sea_water_velocity_to_direction)
    cur: fresh(cur) && Number.isFinite(num(cur.s)) ? { kt: num(cur.s), dir: num(cur.d), t: gmt(cur.t) } : null,
  };
}

/** Observed wind for the past 24 hours (6-minute data, averaged by hour), for the hours of today before the NWS
 *  forecast begins. Tries each station in order and uses the first that reports (The Battery's wind sensor is not
 *  always reporting; Robbins Reef is in Upper New York Bay). CO-OPS english units: knots, direction FROM.
 *  Returns { id, name, rows: [{t, kt, gust, dir}] }. */
export async function windToday(ids) {
  return cached(`mwt14-wobs4-${ids.join('-')}`, 5 * 60e3, async () => {
    const tried = [];
    for (const id of ids) {
      let j; try { j = await api({ product: 'wind', station: id, range: '24' }); } catch (e) { tried.push(id); continue; }
      const by = new Map(); let latest = null;
      for (const r of j.data || []) {
        const t = gmt(r.t), kt = num(r.s); if (!Number.isFinite(t) || !Number.isFinite(kt)) continue;
        if (!latest || t > latest.t) { const g = num(r.g), d = num(r.d); latest = { t, kt, gust: Number.isFinite(g) ? g : null, dir: Number.isFinite(d) ? d : null }; }
        const h = Math.floor(t / 3600e3) * 3600e3, o = by.get(h) || { t: h, n: 0, kt: 0, gust: null, dir: num(r.d) };
        o.n++; o.kt += kt; const g = num(r.g); if (Number.isFinite(g)) o.gust = Math.max(o.gust ?? 0, g); by.set(h, o);
      }
      const rows = [...by.values()].map((o) => ({ t: o.t, kt: o.kt / o.n, gust: o.gust, dir: o.dir })).sort((a, b) => a.t - b.t);
      if (rows.length && latest && Date.now() - latest.t < 3 * 3600e3) return { id, name: (j.metadata && j.metadata.name) || id, rows, latest, tried, kind: 'noaa' };
      tried.push(id);
    }
    return { tried };
  });
}
