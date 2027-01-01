// Application state and data loading. UI modules subscribe to 'change' and read state; nothing here touches the DOM.
import { lsGet, lsSet, localMidnight, HOUR, nm, miles, DAY } from './util.js';
import { keepUp, toCome } from './day.js';
import places from './data/places.json';
// Short display names (src/data/displayNames.json) are In review in the App Copy Matrix: not used until approved.
const PLACES = places.map((p) => ({ ...p, officialName: p.name }));
import * as noaa from './data/noaa.js';
import * as nws from './data/nws.js';
import { NEAR_MI, covered, fetchNotices, readFile, sortNotices } from './data/uscg.js';
import { loadNbm, withNbm } from './data/nbm.js';
import { loadRainNow as fetchRainNow, radarAt, RAIN_MAX_AGE } from './data/rainnow.js';
import { loadModel } from './data/model.js';
import { sameWater, nearestByWater, onWater, marineZoneOf, stationByWater } from './water.js';
import { HARBOR, SKIPPED, refOfPlace, isChosen, closestLaunch, AREA_NM } from './places.js';
import { waveGrid, buoy44065, openMeteoWaves, whyNoWaves as whyNone } from './data/waves.js';

export { PLACES };
export const placeById = Object.fromEntries(PLACES.map((p) => [p.id, p]));

const DEFAULT_LAYERS = { currents: true, data: true, tides: false, spatial: true, launch: true, landing: true };
/* Two access categories (approved, Dec 20, 2.7c): Launch & Landing and Shore Stops. Data keeps its finer types;
 * landings and pull-ins both show as Shore Stops. Limits and conditions stay in the place details. */
export const placeCat = (p) => (p.type === 'launch' ? 'launch' : 'landing');
export const placeTypeName = (p) => (p.type === 'launch' ? 'Launch & Landing' : 'Shore Stop');

/* Before Dec 29 the app kept a launch and opened with it selected; one test build even kept a launch that nobody had
 * picked. That is let go of: nothing is selected when the app opens (owner, Dec 29), and no place is kept on the phone. */
if (lsGet('mwt14-ref', null) != null) lsSet('mwt14-intro', 1);
try { for (const k of ['mwt14-ref', 'mwt14-area']) localStorage.removeItem(k); } catch (e) { /* no storage */ }
/** Whether the intro screen has had its answer on this device. */
export const introDone = () => !!lsGet('mwt14-intro', null);
/** Where the app opens: always at the Brooklyn Bridge station (owner, Dec 29). Before the intro screen has been answered there is no place,
 *  and the app asks. The tests open with a place picked. */
function opening() {
  const test = PLACES.find((p) => p.id === globalThis.__mwtPlace);
  return test ? refOfPlace(test) : introDone() ? SKIPPED : HARBOR;
}

export const S = {
  sheet: innerWidth < 900 ? 'partial' : 'expanded', // desktop opens with the full panel
  ref: opening(), // where the app starts, and the place picked since
  you: null, // your own position while the phone gives one ({lat, lon, acc, at}); only in this open page, never kept or sent (src/you.js)
  home: null, // the launch or waterway picked in the search, kept when "Use my location" moves the app elsewhere (see myPlace)
  last: null, // what was tapped before "Use my location" moved the app: {ref, focus}
  off: false, // true once the map has been moved off what was tapped (main.js)
  focus: null, // tapped location; null = nothing tapped
  view: null, // the water in the middle of the map, once you have moved away from the reference (owner, Dec 27); null = the reference
  unseen: false, // true while the sheet follows the map and its place is not on it: no water on screen, or the street map is still to come
  rainNow: {}, // rain Now by place (key: lat,lon to 3 decimals): radar reading and station report (MWT-045)
  t: null, // null = Now; otherwise ms (a 15-minute step, or an exact published event time)
  exact: false, // false, or the type of the exact published event at t: 'slack' | 'flood' | 'ebb'
  day: 0, // dates from today, counted from `today` below; 0 = today
  tideView: 'charts', weatherView: 'charts', atmoTab: 'wind',
  layers: { ...DEFAULT_LAYERS, ...lsGet('mwt14-layers4', {}) },
  base: ['standard', 'satellite', 'chart'].includes(lsGet('mwt14-base', 'standard')) ? lsGet('mwt14-base', 'standard') : 'standard', // map selection in Layers (approved, Dec 21)
  place: null, // open place overlay
  screen: 'explore', // explore | notifications | route | trip | settings
  cgone: {}, // current stations that failed after a retry, with the day that failed (harbor model stands in on that day)
  missed: {}, // NOAA's predictions that did not come after a retry, currents and tides alike, by station and day (as in dload): why() below; gone once they come
  net: { offline: navigator.onLine === false, noaa: null, nws: null, lastOk: 0 },
  // data
  obs: null, obsLatest: {}, cfail: {}, cevFull: {}, currentIndexFailed: false, tideIndexFailed: false, cst: null, cev: {}, cser: {}, tst: null, thl: {}, tser: {}, wxfail: {}, model: null, modelErr: null,
  wx: {}, waves: {}, waveWhy: {}, mz: {}, mzone: {}, wavesAt: {}, mzAt: {}, dload: {}, alertsFor: null, alertsAt: null, alertsMissed: false, buoy: null, wst: null, wtemp: {}, alerts: null, zone: null,
  near: {}, // marine alerts for the water in view while a place is picked: {list, at, missed, tried} by the question asked (see waterAsk)
  // Coast Guard notices: null loading, false failed with nothing saved, else {items, checked, bySource, missing} (data/uscg.js)
  cg: lsGet('mwt14-cg4', null),
  measured: { wind: {}, temp: {} }, // by station, never by place: see windFor and airTempFor
};
export const DEFAULT_LAYER_STATE = DEFAULT_LAYERS;
if (isChosen(S.ref)) S.home = S.ref;
/** A new starting place: the map, the readings and the alerts are about it for the rest of this visit. keep: the user's own place stays theirs, to
 *  go back to, while the app moves to the water near them. */
export function setRef(ref, keep = false) {
  const first = asking(); if (!keep) { S.home = isChosen(ref) ? ref : null; S.last = null; }
  // until now the bell's list was the one for all the app's waters: keep it for the water in view, so its count does not blink
  if (bellPlace() === HARBOR && Array.isArray(S.alerts)) S.near.app = { list: S.alerts, at: S.alertsAt, missed: S.alertsMissed, tried: alertsTried };
  set({ ref, focus: null, view: null, unseen: false, place: null, ...(first && S.sheet !== 'map' ? { sheet: innerWidth < 900 ? 'partial' : 'expanded' } : {}) }); loadAlerts();
}

const subs = new Set();
let queued = false;
export const on = (fn) => subs.add(fn);
export function emit() { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; keepDate(); for (const f of subs) f(S); }); }
/** For answers that come in by the dozen, such as the current stations in view: they are shown together every fifth of a second, not one
 *  by one. NOAA answers in a tenth of a second; redrawing the whole app after each answer took five times as long (Dec 27). */
let soon = 0;
export function emitSoon() { if (!soon) soon = setTimeout(() => { soon = 0; emit(); }, 200); }
/** The date the app counts from, as New York's midnight. It moves on only here, before anything is drawn or picked, and takes the picked date
 *  and time along (src/day.js), so what is on screen, what a tap means and what is asked of NOAA are always about the same date. */
let today = localMidnight(Date.now()), ahead = false;
function keepDate() {
  const k = keepUp({ today, day: S.day, t: S.t, exact: S.exact, ahead }, Date.now()); if (!k) return;
  today = k.today; ahead = k.ahead; S.day = k.day; S.t = k.t; S.exact = k.exact;
}
export function set(patch) { Object.assign(S, patch); if ('t' in patch) ahead = toCome(S.t, Date.now()); if ('t' in patch || 'day' in patch) keepDate(); fit(); if ('layers' in patch) lsSet('mwt14-layers4', S.layers); if ('base' in patch) lsSet('mwt14-base', S.base); emit(); }

/** What the sheet is about: what you tapped, else the water you are looking at, else the reference, where the map starts. */
export const loc = () => S.focus || S.view || S.ref;
export const isAway = () => !!(S.focus || S.view);
/** The place the map's arrow goes back to (owner, Dec 31: "the Nav icon resets to the station or launch ... If not it geolocates me"): the launch or
 *  waterway picked in the search, else what was tapped last. Where the app opens by itself is nobody's pick, so there is none then: null. */
export const myPlace = () => S.home || S.focus || S.last?.focus || null;
/** Whether the map or the sheet has left that place, over land too, so that there is something to go back to. */
export const leftMyPlace = () => (S.home ? S.ref !== S.home || isAway() || S.unseen : S.focus ? S.off : !!S.last);
/** True once there is a place to return to. */
export const hasPlace = () => S.ref !== HARBOR;
/** The place the bell is about: the one the user chose, or the station nearest to them; else all New York City waters. */
export const bellPlace = () => (S.ref === SKIPPED ? HARBOR : S.ref);
const hasPredictions = (s) => !noPredictions(s.id);
/** The station nearest to you by water, once NOAA's list is in; null when it can't be had. */
export async function stationNear(at) {
  for (const t = Date.now(); !S.cst && !S.currentIndexFailed && Date.now() - t < 8e3;) await new Promise((r) => { setTimeout(r, 100); });
  return stationByWater((S.cst || []).filter(hasPredictions), at);
}
/** True while the app has no place to read: none chosen, nothing tapped, and the map not zoomed in on any water. The sheet asks then. */
export const asking = () => loc() === HARBOR;
/** With no place there are no detailed conditions, so the sheet has two sizes. */
function fit() { if (S.sheet === 'expanded' && asking()) S.sheet = 'partial'; }
fit();
export const dayStart = (d = S.day) => localMidnight(today, d);
/** The other way round: how many dates from today a time falls. */
export const dayOf = (t) => Math.max(0, Math.round((localMidnight(t) - today) / DAY));
/** The time shown on the map and in readings. */
export const viewT = () => S.t ?? (S.day === 0 ? Date.now() : dayStart() + 12 * HOUR);
// ---------- network bookkeeping ----------
let noaaOk = 0; // when NOAA last answered
function ok(src) { S.net[src] = 'ok'; S.net.lastOk = Date.now(); if (src === 'noaa') noaaOk = S.net.lastOk; }
function fail(src) { S.net[src] = 'error'; }
addEventListener('offline', () => { S.net.offline = true; emit(); });
addEventListener('online', () => { S.net.offline = false; emit(); refreshAll(); });

// ---------- current stations ----------
const pending = new Set(), tries = new Map();
export async function loadStations() {
  // the current arrows start as soon as their own list is in; the other two lists come beside it
  await Promise.all([
    noaa.currentStations().then((l) => { S.cst = l; S.currentIndexFailed = false; ok('noaa'); }).catch(() => { S.currentIndexFailed = true; fail('noaa'); retryLater('lists', loadStations); }).then(emit),
    noaa.tideStations().then((l) => { S.tst = l; S.tideIndexFailed = false; ok('noaa'); }).catch(() => { S.tideIndexFailed = true; fail('noaa'); retryLater('lists', loadStations); }).then(emit),
    noaa.obsStations().then((l) => { S.obs = l; }).catch(() => { S.obs = false; }).then(emit),
    noaa.waterStations().then((l) => { S.wst = l; if (!asking()) waterTempFor(loc()); }).catch(() => { if (!S.wst) { S.wst = false; retryLater('lists', loadStations); } }).then(emit),
  ]);
}
/** NOAA current predictions for a station. full = 16 days of events (the inspected location's station);
 *  otherwise a light window of 8 days from the day before the selected one: one small request that covers every date in the
 *  date row, so only the main stations need another (their 6-minute series) when a date is tapped. */
const LIGHT = 192; // hours
/** Loads a station's events and its 6-minute series together, and only then makes the station available, so an
 *  arrow appears once with its final value instead of changing a moment later (decision, Dec 17: nothing is
 *  shown until a station has its speed). A failed station is asked for again (see ensureCurrent); if it still fails it is listed in
 *  S.cgone and the harbor model stands in for it on the map. */
/** Load state of NOAA predictions for one station and day: 'loading', 'ok' or 'error' (rule: loading,
 *  unavailable and none look different). kind is 'c' for currents, 't' for tides. */
export const loadState = (kind, id, from) => S.dload[kind + id + '|' + from];
const nextDay = (from) => localMidnight(from + 26 * HOUR);
/** True when a map station still has to be asked for the shown day: neither asked nor covered by a day already loaded
 *  (tomorrow comes with today). Before Dec 27 a station loaded for one day was never asked for another, so its arrow was
 *  missing on later dates. A day that failed is asked for again when the map moves. */
export function needsCurrent(s, from = dayStart()) {
  const st = loadState('c', s.id, from); if (st === 'ok' || st === 'loading') return false;
  return !noaa.coversDay(s, pred(s), from, nextDay(from));
}
/** True while the shown day of a main station is still on its way, so an estimate is not shown first and then replaced. */
export const awaiting = (s, from = dayStart()) => loadState('c', s.id, from) !== 'error' && needsCurrentOrLoading(s, from);
const needsCurrentOrLoading = (s, from) => loadState('c', s.id, from) === 'loading' || needsCurrent(s, from);
/** Stations whose shown day failed after a retry. */
export const goneToday = (s) => S.cgone[s.id] === dayStart();
/** NOAA's own direction did not come with the series: ask for it again after 30 seconds, 2 minutes and 10 minutes. */
const dirWait = [30e3, 120e3, 600e3], dirPending = new Set();
function directionLater(s, from, n) {
  const k = s.id + '|' + from; if (n >= dirWait.length || (n === 0 && dirPending.has(k))) return; dirPending.add(k);
  setTimeout(async () => {
    let ser = null; try { ser = (await noaa.mainStation(s, from, S.cev[s.id] || [], [], await noaa.currentSeries(s, from))).series; } catch (e) { /* asked again below */ }
    if (!ser || noaa.lacksDirection(s, ser)) { if (n + 1 < dirWait.length) directionLater(s, from, n + 1); else dirPending.delete(k); return; }
    dirPending.delete(k); S.cser[s.id] = noaa.mergeSeries(S.cser[s.id], ser); emit();
  }, dirWait[n]);
}
/** NOAA lists the station but has no predictions for it: nothing failed to load, and there is nothing to wait for. */
export const noPredictions = (id) => /not available from the requested station/.test(S.cfail[id] || '') || (S.cst || []).some((s) => s.id === id && s.type === 'W'); // W: weak and variable, listed without predictions
/** Where NOAA's predictions for a station and a day stand, one rule for currents ('c') and tides ('t'), for the chart and the List (owner, Dec 31):
 *  'here'; 'loading' until they came or failed twice; 'failed' from then until they do come, also while they are asked for again; 'none' without a station
 *  for this water; 'empty' when NOAA answered and has none for that day. */
/** 'empty' when NOAA said in words that it has no predictions; else 'failed', also for a reply with nothing in it, which NOAA sends when it is busy. */
const why = (e) => (/No \w* ?data was found|not available from the requested station/i.test(e?.message || '') ? 'empty' : 'failed');
export function noaaState(kind, s, from = dayStart()) {
  const c = kind === 'c', k = kind + (s && s.id) + '|' + from;
  if (!s) return (c ? S.cst : S.tst) ? 'none' : (c ? S.currentIndexFailed : S.tideIndexFailed) ? 'failed' : 'loading';
  if ((c ? [S.cev[s.id], s.type === 'H' && S.cser[s.id]] : [S.thl[s.id], S.tser[s.id]]).some((l) => (l || []).some((e) => e.t >= from && e.t < nextDay(from)))) return 'here';
  return S.dload[k] === 'ok' || (c && noPredictions(s.id)) ? 'empty' : S.missed[k] || 'loading';
}
const notBefore = new Map(), later = new Map(); // station and day -> not asked again before this time
export async function ensureCurrent(s, from = dayStart(), full = true) {
  const k = s.id + '|' + from + '|' + full, lk = 'c' + s.id + '|' + from;
  if (pending.has(k) || Date.now() < (notBefore.get(k) || 0)) return; pending.add(k);
  if (S.dload[lk] !== 'ok') S.dload[lk] = 'loading';
  try {
    const known = S.cev[s.id] || [], lists = [];
    if (full && !S.cevFull[s.id]) lists.push(noaa.currentEvents(s));
    else if (!full && !S.cevFull[s.id] && !noaa.eventsCover({ events: known }, from, nextDay(from))) lists.push(noaa.currentEvents(s, from - DAY, LIGHT));
    if ((full || S.cevFull[s.id]) && from - Date.now() > 13 * DAY) lists.push(noaa.currentEvents(s, from - DAY, 72)); // a day past the 16-day list
    // both questions go out together, not one after the other (Dec 27: arrows were slow); the answers are still compared below
    let [ser, ...fresh] = await Promise.all([noaa.currentSeries(s, from), ...lists]);
    const main = s.type === 'H'; let whole = full; // whole: the 16-day list is in
    {
      const r = main ? await noaa.mainStation(s, from, known, fresh, ser) : await noaa.agreedEvents(s, from, known, fresh, ser); // no list or series is believed alone
      if (r.changed) (S.codd ||= []).push(s.id); // for the tests: NOAA's replies differed
      if (r.dropped) { // what was loaded before is wrong, so its other days are asked for again when shown
        for (const x of Object.keys(S.dload)) if (x.startsWith('c' + s.id + '|')) delete S.dload[x];
        for (const x of pending) if (x.startsWith(s.id + '|') && x !== k) pending.delete(x);
        S.cevFull[s.id] = false; if (main) whole = false; // only the days around this one came again
      }
      S.cev[s.id] = r.dropped ? r.events : noaa.mergeEvents(S.cev[s.id], r.events);
      if (main) { ser = r.series; S.cser[s.id] = noaa.mergeSeries(S.cser[s.id], ser); } else S.cser[s.id] = r.changed ? [] : noaa.mergeSeries(S.cser[s.id], ser);
    }
    if (whole) S.cevFull[s.id] = true;
    delete S.cfail[s.id]; delete S.cgone[s.id]; delete S.missed[lk]; S.dload[lk] = 'ok'; ok('noaa');
    if (noaa.lacksDirection(s, ser)) directionLater(s, from, 0);
  } catch (e) {
    // asked again after 8 seconds; then the message shows and the harbor model fills in, and while that day stays on screen
    // NOAA is asked again after 45 seconds, after 3 minutes and then every 5 minutes, but for a station it has no predictions for
    S.cfail[s.id] = String((e && e.message) || e).slice(0, 120); pending.delete(k);
    const n = tries.get(k) || 0, again = [8e3, 45e3, 180e3][n] || (noPredictions(s.id) ? 0 : 300e3); tries.set(k, n + 1);
    if (n > 0) { S.cgone[s.id] = from; S.missed[lk] = why(e); if (S.dload[lk] !== 'ok') S.dload[lk] = 'error'; if (Date.now() - noaaOk > 60e3) fail('noaa'); } // one station missing while NOAA answers for the others is not "NOAA could not be reached"
    notBefore.set(k, n > 0 && noPredictions(s.id) ? Infinity : Date.now() + 7900); // every redraw comes through here: without a pause a station without an answer was asked for over and over, until NOAA stopped answering
    clearTimeout(later.get(k)); if (again) later.set(k, setTimeout(() => { if (n === 0 || (from === dayStart() && S.dload[lk] !== 'ok')) ensureCurrent(s, from, full); }, again));
  }
  full ? emit() : emitSoon();
}
/** Latest Actual readings for a NOAA observation station, refreshed at most every 6 minutes. */
export async function ensureObs(s) {
  const o = S.obsLatest[s.id];
  if ((o && Date.now() - o.at < 6 * 60e3) || pending.has('o' + s.id)) return; pending.add('o' + s.id);
  try { S.obsLatest[s.id] = await noaa.obsLatest(s); } catch (e) { S.obsLatest[s.id] = { at: Date.now(), error: true }; }
  pending.delete('o' + s.id); emit();
}
/** Asked for again on a tap: the list of stations when that is what didn't come, else this station's predictions. */
export function retryCurrent(st) { if (!st) return loadStations(); notBefore.delete(st.id + '|' + dayStart() + '|true'); return ensureCurrent(st); }
export const retryTide = (nt) => (nt ? ensureTide(nt.s.id) : loadStations());
export const pred = (s) => (S.cev[s.id] ? { events: S.cev[s.id], series: S.cser[s.id] || [] } : null);

export async function ensureTide(id, from = dayStart()) {
  const k = 't' + id + '|' + from;
  if (pending.has(k)) return; pending.add(k);
  if (S.dload[k] !== 'ok') S.dload[k] = 'loading';
  try {
    let hl = S.thl[id] || (await noaa.tideHilo(id));
    if (from - Date.now() > 13 * DAY || !hl.some((e) => e.t > from + 24 * HOUR) || !hl.some((e) => e.t < from)) hl = noaa.mergeHilo(hl, await noaa.tideHilo(id, from - DAY, 72)); // a day outside the list that is loaded
    let ser; try { ser = await noaa.tideSeries(id, from); } catch (e) { S.thl[id] = hl; throw e; } // the high and low tides still show, as at NOAA's smaller tide stations, which have no 6-minute series
    const r = await noaa.tidePair(id, from, hl, ser); // the two replies are held against each other
    S.thl[id] = r.hilo; S.tser[id] = noaa.mergeSeries(S.tser[id], r.series);
    S.dload[k] = 'ok'; delete S.missed[k]; tries.delete(k); ok('noaa');
  } catch (e) { // asked again after 8 seconds, as a current station is; only then is it missing, and asked for every minute while that day is shown
    const n = tries.get(k) || 0; tries.set(k, n + 1); pending.delete(k);
    if (n > 0) { if (S.dload[k] !== 'ok') S.dload[k] = 'error'; S.missed[k] = why(e); fail('noaa'); }
    retryLater(k, () => { if (from === dayStart() && nearestTide(loc())?.s.id === id) ensureTide(id, from); }, n > 0 ? 60e3 : 8e3);
  }
  emit();
}
export const tidePred = (id) => (S.thl[id] ? { hilo: S.thl[id], series: S.tser[id] || [] } : null);

// ---------- weather, waves, notices ----------
export async function ensureWx(p) {
  const k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3);
  loadRainNow(p); // rain Now has its own 1-minute limit, so it stays current even while the forecast is fresh
  if ((S.wx[k] && Date.now() - S.wx[k].at < FRESH) || pending.has('w' + k)) return S.wx[k]; pending.add('w' + k);
  try {
    const pt = await nws.point(p.lat, p.lon);
    const [g, h] = await Promise.allSettled([nws.grid(pt), nws.hourlyText(pt)]);
    if (g.status !== 'fulfilled') throw g.reason;
    let grid = g.value;
    // hourly rain from the NOAA blend for launches it covers (MWT-050); the NWS grid stays if the blend is missing or old
    if (p.id) { try { grid = withNbm(grid, await loadNbm(), p.id); } catch (e) { /* NWS grid only */ } }
    S.wx[k] = { pt, g: grid, text: h.status === 'fulfilled' ? h.value : [], at: Date.now(), got: Date.now() };
    delete S.wxfail[k]; ok('nws');
  } catch (e) {
    fail('nws'); S.wxfail[k] = true;
    if (S.wx[k]) S.wx[k].at = Date.now() - FRESH + 5 * 60e3; // keep the last forecast shown; try again in 5 minutes
    else retryLater('w' + k, () => ensureWx(p)); // nothing to show yet: try again in 1 minute
  }
  pending.delete('w' + k);
  emit();
  return S.wx[k];
}
/** When the forecast shown for a place came, if a newer one could not be loaded and it is over an hour old; else null. */
export const wxOldSince = (p) => { const k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3), w = S.wx[k]; return w && S.wxfail[k] && Date.now() - w.got > HOUR ? w.got : null; };
/** True when the forecast for a place could not be loaded and there is none to show. */
export const wxGone = (p) => !wxFor(p) && !!S.wxfail[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)];
export const wxFor = (p) => S.wx[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)] || null;

/** Waves for a place: the Open-Meteo wave model first (decision, Dec 19), the NWS grid when it has no values. */
export async function ensureWaves(p) {
  const k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3);
  if ((k in S.waves && Date.now() - (S.wavesAt[k] || 0) < FRESH) || pending.has('v' + k)) return; pending.add('v' + k);
  let om = null, lost = null;
  try { om = await openMeteoWaves(p); } catch (e) { lost = 'model'; }
  try {
    const w = om || (await waveGrid(p)); if (!w && lost) throw new Error(lost); // "no forecast" is said only once every source has answered
    S.waveWhy[k] = w ? null : await whyNone(p); S.waves[k] = w; S.wavesAt[k] = Date.now();
  } catch (e) { if (!S.waves[k]) { S.waves[k] = null; S.waveWhy[k] = e.message === 'model' ? 'model' : 'failed'; } S.wavesAt[k] = Date.now() - FRESH + 5 * 60e3; } // keep what is shown; retry in 5 minutes
  pending.delete('v' + k);
  emit();
}
/** Why a place shows no waves: 'none', 'far', 'other' (data/waves.js), 'failed' when NWS didn't answer, or 'model' when the wave model didn't. */
export const whyNoWaves = (p) => S.waveWhy[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)];
/** Asked for again on a tap. */
export function retryWaves(p) { S.wavesAt[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)] = 0; return ensureWaves(p); }
export const wavesFor = (p) => S.waves[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)];

/** The marine forecast at a place is that of the NWS marine zone nearest over its water, up to 5 miles (statute, as for the notices on the same screen):
 *  NWS has no zone on the rivers. Up to there it is clear which zone is meant; farther out two can be almost as near (owner, Dec 30). A choice, not a limit
 *  of NWS's. Up to IN_ZONE_NM the water counts as in the zone: a launch stands on the shore, and NWS draws the shore its own way. Outside the water map
 *  only the zone NWS names for the point counts. {zone:{id, name, dist}, fc:{updated, periods}}, {zone:null}, or null if NWS could not be reached. */
const ZONE_NM = NEAR_MI / miles(1), IN_ZONE_NM = 0.5;
export async function ensureMarine(p) {
  const k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3);
  if ((k in S.mz && Date.now() - (S.mzAt[k] || 0) < FRESH) || pending.has('m' + k)) return; pending.add('m' + k);
  try {
    const zone = await nws.coastalZoneAt(p.lat, p.lon);
    S.mzone[k] = zone; emit(); // which zone it is counts for the alerts, also when the forecast itself does not come
    const by = marineZoneOf(p, ZONE_NM), of = by === undefined ? zone : by;
    S.mz[k] = of ? { zone: of, fc: await nws.marineZone(of.id) } : { zone: null }; S.mzAt[k] = Date.now();
  } catch (e) { if (S.mz[k]) S.mzAt[k] = Date.now() - FRESH + 5 * 60e3; else { S.mz[k] = null; S.mzAt[k] = Date.now() - FRESH + 5 * 60e3; } }
  pending.delete('m' + k);
  emit();
}
export const marineFor = (p) => S.mz[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)];
/** How far off the zone is, in statute miles, where the water is not in it; else null. */
export const zoneAway = (z) => (z && z.dist > IN_ZONE_NM ? miles(z.dist) : null);
/** Only a forecast for the zone the water is in: its waves are never shown as the waves on a river. */
export const marineHere = (p) => { const m = marineFor(p); return m && zoneAway(m.zone) !== null ? { zone: null } : m; };
/** Why a place has no marine forecast: 'far', or 'none' for water that leads to no zone. */
export const whyNoMarine = (p) => (onWater(p) ? 'far' : 'none');

let alertRequest = 0, alertsTried = 0;
const refKey = (r) => (r ? r.id || `${r.lat},${r.lon}` : null);
/** The NWS zones an alert can be issued for, shore and water: the launch's own, or for a station those of the closest launch. */
function zonesOf(r) { const c = placeById[r.id] || (({ p, d }) => (d <= AREA_NM ? p : null))(closestLaunch(PLACES, r)); return c ? [c.nwsZone, c.nwsMarineZone].filter(Boolean) : []; }
/** The list to show after a check: what NWS sent, and after a check that missed an answer also the alerts already shown that have not ended.
 *  The same list keeps its identity, so a check that finds nothing new does not redraw the open notices. */
function nextList(shown, list, complete) {
  const old = Array.isArray(shown) ? shown : [], next = complete ? list : [...list, ...old.filter((a) => !nws.alertEnded(a) && !list.some((b) => b.id === a.id))];
  return Array.isArray(shown) && JSON.stringify(next) === JSON.stringify(shown) ? shown : next;
}
/** Alerts for the reference launch. A new launch shows Loading; a refresh for the same launch keeps the list shown
 *  until the new one arrives, and keeps it if that request fails (what was shown stays until new data arrives).
 *  When only some of the lookups answer, an alert already shown stays until it ends, matched by its ID, never by its name: a
 *  failed marine lookup must never look like a Gale Warning that was lifted. S.alertsAt is the last time every lookup
 *  answered; S.alertsMissed is true when the latest check did not get every answer. */
export async function loadAlerts() {
  alertsTried = Date.now();
  const request = ++alertRequest, r = bellPlace(), same = S.alertsFor === refKey(r) && Array.isArray(S.alerts);
  if (!same) { S.alerts = null; S.alertsAt = null; S.alertsMissed = false; emit(); }
  try {
    const { list, complete } = r === HARBOR ? await nws.alertsNYC() : await nws.alerts(r.lat, r.lon, zonesOf(r));
    if (request !== alertRequest || r !== bellPlace()) return;
    S.alerts = nextList(same ? S.alerts : null, list, complete);
    S.alertsFor = refKey(r); S.alertsMissed = !complete;
    if (complete) S.alertsAt = Date.now(); else retryLater('alerts', loadAlerts);
    ok('nws');
  } catch {
    if (request !== alertRequest || r !== bellPlace()) return;
    S.alertsMissed = true;
    if (!same) { S.alerts = false; retryLater('alerts', loadAlerts); } // nothing to show yet: try again in 1 minute
  }
  emit();
}
/** The alerts in force now. One that has ended is left out, also when it came before NWS stopped answering. */
export const alertsNow = (now = Date.now()) => (S.alerts || []).filter((a) => !nws.alertEnded(a, now));
const ALERTS_LATE = 10 * 60e3; // five missed checks
/** What the alerts on screen cannot promise: 'part' when no check of this launch has had every answer yet, so an alert may be
 *  missing; 'late' when the last full check is over 10 minutes old and the app cannot get a new one; null when they are current. */
export const alertsGap = (now = Date.now()) => gapOf(bellList(), now);
const bellList = () => ({ list: S.alerts, at: S.alertsAt, missed: S.alertsMissed });
function gapOf({ list, at, missed }, now) {
  if (!Array.isArray(list) || !(missed || S.net.offline)) return null;
  return at == null ? 'part' : now - at > ALERTS_LATE ? 'late' : null;
}
/** A list as a count: null while loading, false when a number would read as the whole story (nothing loaded, a check that was never
 *  complete, or no alert on a list that is out of date). */
const countable = ({ list, gap }) => (list == null ? null : list === false || gap === 'part' || (gap === 'late' && !list.length) ? false : list);
const marineOf = (src, now, keep = () => true) => ({ at: src.at, gap: gapOf(src, now), list: Array.isArray(src.list) ? src.list.filter((a) => !nws.alertEnded(a, now) && nws.isMarineAlert(a) && keep(a)) : src.list });
/** The marine alerts on the bell's list, as a count. */
export const marineAlertsNow = (now = Date.now()) => countable(marineOf(bellList(), now));

// ---------- marine alerts for the water in view ----------
// The Marine Activity count and the Marine notices it opens are about the water in view, as the Coast Guard notices are, while the bell stays
// with the place picked. Before (review, Dec 29), an advisory for the ocean side was counted at Brooklyn Bridge, and was missing at Riis Landing
// with Pier 4 Beach picked.
const HARBOR_ZONE = 'ANZ338', marine = (c) => /^ANZ/.test(c);
/** Which NWS zones are about a place: shore and water, of every launch and landing within NEAR_MI, and the marine zone of the water itself.
 *  Far from all of them only NWS can say which water this is: null while it is being asked, false when it could not be asked.
 *  far: where no marine zone is that close (the Hudson above Pier 40, the Harlem and Bronx Rivers), the nearest one and New York Harbor, where
 *  those rivers end; only within FAR_MI. lost: farther than that no known zone is about this water, so another water's alerts never stand in
 *  for its own (Dec 30: New York Harbor's at Montauk, when NWS named no zone there): only the point is asked, and the list says that alerts may be missing. at: no launch or landing is that close, so the alerts are those for the water at the place itself.
 *  key: 'app' when one list, for all the app's waters, has the answer; else the place, which is then asked for by itself. */
const FAR_MI = 30;
function waterAsk(p) {
  const k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3), own = S.mzone[k]; // null: no marine zone covers it
  const by = PLACES.map((x) => ({ x, mi: miles(nm(p, x)) })).sort((a, b) => a.mi - b.mi), near = by.filter((o) => o.mi <= NEAR_MI);
  if (own === undefined && !near.length) return marineFor(p) === null ? false : null; // near a launch or landing its zones already say it, so nothing waits
  const codes = new Set([...near.flatMap((o) => [o.x.nwsZone, o.x.nwsMarineZone]), own?.id].filter(Boolean)), far = [], next = by.find((o) => o.x.nwsMarineZone);
  const none = ![...codes].some(marine), lost = none && next.mi > FAR_MI;
  if (none && !lost) { far.push(...new Set([HARBOR_ZONE, next.x.nwsMarineZone])); far.forEach((c) => codes.add(c)); }
  return { codes, far, lost, at: !near.length, key: near.length && [...codes].every((c) => nws.NYC_CODES.has(c)) ? 'app' : refKey(p) };
}
const onBell = (w) => w.key === 'app' && bellPlace() === HARBOR; // then the bell's list is that same list
/** Asks NWS about the water in view, with the same rules as loadAlerts: what is shown stays when a check fails, an alert only goes when a full
 *  check no longer has it or it ends, and at is the last full check. */
async function loadNear() {
  const p = loc(); if (p === HARBOR || !counted()) return;
  const w = waterAsk(p); if (w === null) { ensureMarine(p); return; }
  if (!w) { S.mzAt[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)] = 0; ensureMarine(p); return; } // which water this is could not be asked: ask again
  if (onBell(w)) return;
  const r = (S.near[w.key] ||= { list: null, at: null, missed: false }), n = r.n = (r.n || 0) + 1, stale = () => S.near[w.key] !== r || r.n !== n;
  r.tried = Date.now();
  try {
    const { list, complete } = w.key === 'app' ? await nws.alertsNYC() : await nws.alerts(p.lat, p.lon, [...w.codes]);
    if (stale()) return;
    r.list = nextList(r.list, list, complete); r.missed = !complete;
    if (complete) r.at = Date.now(); else retryLater('near', loadNear);
  } catch {
    if (stale()) return;
    r.missed = true;
    if (!Array.isArray(r.list)) { r.list = false; retryLater('near', loadNear); }
  }
  emit();
}
let nearKey = null;
/** Whether the count or its list is on screen, or about to be: the starting place has its answer before the sheet is raised. While the map is
 *  moved with the sheet down, NWS is not asked about every stop along the way. */
const counted = () => !isAway() || S.sheet === 'expanded' || innerWidth >= 900 || location.hash === '#notifications-marine';
/** Other water in view: ask for it at once. A list from an earlier look is shown meanwhile, unless it is out of date. */
on(() => {
  const p = loc(); if (p === HARBOR) return;
  if (!counted()) { nearKey = null; return; }
  const w = waterAsk(p), key = w && (onBell(w) ? 'bell' : w.key);
  if (w === null) { ensureMarine(p); return; }
  if (!w) retryLater('near', loadNear);
  if (!w || key === 'bell' || (key === nearKey && S.near[key])) { nearKey = key; return; }
  nearKey = key;
  for (const k of Object.keys(S.near)) if (k !== key && k !== 'app') delete S.near[k];
  const r = S.near[key], age = r ? Date.now() - r.tried : Infinity;
  if (r && Date.now() - (r.at ?? r.tried) > ALERTS_LATE) delete S.near[key];
  if (!S.near[key] || age >= ALERTS_EVERY) loadNear();
});
/** The marine alerts for a place: {list, at, gap, far, spot}. list: null while loading, false when they could not be loaded. at, gap: when that list
 *  was last checked in full, and what it cannot promise (see alertsGap). An alert that names no zones is never left out. */
export function waterAlerts(p, now = Date.now()) {
  if (p === HARBOR) return marineOf(bellList(), now);
  const w = waterAsk(p); if (!w) return { list: w, at: null, gap: null };
  const had = onBell(w) ? bellList() : S.near[w.key] || { list: null, at: null }, src = w.lost ? { ...had, at: null, missed: true } : had;
  return { ...marineOf(src, now, (a) => w.key !== 'app' || !a.codes?.length || a.codes.some((c) => w.codes.has(c))), far: w.far, spot: w.at, lost: w.lost };
}
/** The NWS zones a list of alerts is about: those of the water at a place, or without one the bell's. Empty while that is not known. */
export function zonesInView(p) {
  if (p && p !== HARBOR) return waterAsk(p)?.codes || new Set();
  const r = bellPlace(); return r === HARBOR || p ? nws.NYC_CODES : new Set(zonesOf(r));
}
/** What a paddler could be missing without knowing: 'none' = no weather alerts could be loaded, 'part' and 'late' as in alertsGap; null when
 *  they are there, or still loading. */
export const alertsOut = (now = Date.now()) => (S.alerts === false ? 'none' : alertsGap(now));
/** Coast Guard notices for the whole region; the screens pick those near a place. A failed check keeps the last good list,
 *  also saved on the device, and the list says when it was checked: it never turns into "no notices". */
let cgTried = 0, cgBusy = false, cgOk = false;
export async function loadCoastGuard() {
  if (cgBusy) return;
  cgTried = Date.now(); cgBusy = true; cgOk = false;
  try {
    const next = readFile(await fetchNotices(), S.cg || null); cgOk = true;
    // an older copy from a cache never replaces a newer list
    if (!(S.cg && S.cg.checked > next.checked) && JSON.stringify(next) !== JSON.stringify(S.cg)) { S.cg = next; lsSet('mwt14-cg4', next); }
  } catch { if (!S.cg) { S.cg = false; retryLater('cg', loadCoastGuard); } } finally { cgBusy = false; }
  emit();
}
const pause = (ms) => new Promise((r) => { setTimeout(r, ms); });
const SPIN_MIN = 1e3; // a tap on Refresh is seen to do something, however fast the answer (owner, Dec 29)
/** Refresh on the Coast Guard notices. S.cgAsk says what the tap brought, and for which list: 'busy', then 'new' (other notices), 'later'
 *  (the same notices, checked again since), 'same' (nothing newer to load yet) or 'failed'. What is listed stays on screen throughout. */
export async function refreshCoastGuard() {
  if (S.cgAsk?.state === 'busy') return;
  const had = S.cg, facts = (l) => (l ? l.items.map((x) => JSON.stringify(x)).sort().join() : ''), mine = { state: 'busy' };
  S.cgAsk = mine; emit();
  clearTimeout(retryTimers.cg); delete retryTimers.cg;
  const ask = async () => { while (cgBusy) await pause(100); await loadCoastGuard(); };
  await Promise.all([ask(), pause(SPIN_MIN)]);
  if (S.cgAsk !== mine) return; // the paddler has left the screen
  S.cgAsk = { state: !cgOk ? 'failed' : facts(S.cg) !== facts(had) ? 'new' : S.cg.checked > had.checked ? 'later' : 'same', of: S.cg }; emit();
}
/** With no place chosen: near any launch or landing in the app. */
export const cgNear = (p, now) => sortNotices(S.cg ? S.cg.items : [], p === HARBOR ? PLACES : p, now);
/** Notices near a place, all types: the marine NWS alerts for its water and the Coast Guard notices. null while loading; false when either
 *  could not be loaded, since a number would then read as the whole story; 'unknown' where there would be none, but the app has no Coast Guard
 *  notices for that water or cannot say how far some of them are. */
export function noticesNearby(p) {
  const w = waterAlerts(p), marine = countable(w); if (w.lost) return 'unknown';
  if (marine === false || S.cg === false || S.cg?.missing) return false;
  if (marine == null || S.cg == null) return null;
  const c = cgNear(p), n = marine.length + c.near.length;
  return n || (covered(p) && !c.afar.length) ? n : 'unknown';
}
/** One pending retry per source, 1 minute after a first load fails (the 10-minute refresh is too slow in a storm). */
const retryTimers = {};
function retryLater(key, fn, ms = 60e3) {
  if (retryTimers[key]) return;
  retryTimers[key] = setTimeout(() => { delete retryTimers[key]; fn(); }, ms);
}
/** Asks NWS again now, for the forecast of the place in view and the alerts. */
function askNws() {
  const p = loc(), k = p.lat.toFixed(3) + ',' + p.lon.toFixed(3);
  for (const key of ['w' + k, 'alerts', 'near']) { clearTimeout(retryTimers[key]); delete retryTimers[key]; }
  if (S.net.nws === 'error') S.net.nws = null; // show Loading while it tries
  if (S.mz[k] === null) delete S.mz[k]; // the marine zone or its forecast could not be asked for: ask again
  if (S.wx[k]) S.wx[k].at = 0; delete S.wxfail[k];
  emit(); if (!asking()) ensureWx(p); return Promise.all([loadAlerts(), loadNear()]);
}
/** Refresh on the NWS alerts. S.nwsAsk is 'busy', then 'done': alerts that still cannot be checked then say that this tap failed too. */
export async function refreshAlerts() {
  if (S.nwsAsk === 'busy') return;
  S.nwsAsk = 'busy'; emit();
  await Promise.all([askNws(), pause(SPIN_MIN)]);
  if (S.nwsAsk === 'busy') { S.nwsAsk = 'done'; emit(); }
}
/** A notices screen was opened or left: what an earlier tap brought is no longer news. */
export function forgetRefresh() { S.cgAsk = S.nwsAsk = null; }
/** Try again now: the NWS forecast for the place in view and the alerts. Shown with the could-not-be-loaded messages. */
export function retryNws() {
  if (S.alerts === false) S.alerts = null;
  for (const r of Object.values(S.near)) if (r.list === false) r.list = null;
  askNws();
}

const loadHarborModel = () => loadModel().then((m) => { S.model = m; S.modelErr = null; emit(); }).catch((e) => { S.modelErr = String(e.message || e); if (!S.model) retryLater('model', loadHarborModel); });
export async function loadOnce() {
  const tasks = [
    loadHarborModel(),
    buoy44065().then((b) => { S.buoy = b; }).catch(() => { S.buoy = false; }),
    loadMeasured(loc(), true),
    loadAlerts(),
    loadCoastGuard(),
    nws.marineZone('ANZ338').then((z) => { S.zone = z; }).catch(() => { S.zone = false; }),
  ];
  await Promise.allSettled(tasks); emit();
}
// ---------- rain now (MWT-045, corrected Dec 25) ----------
// Rain Now is led by the NOAA MRMS radar at the launch (every 2 minutes). A recent rain report from the nearest NWS
// station is kept alongside it, and leads when the radar is missing or too old. Both are dropped after RAIN_MAX_AGE.
const RAIN_NWS = [{ id: 'KNYC', name: 'Central Park', lat: 40.78333, lon: -73.96667 }, { id: 'KLGA', name: 'LaGuardia', lat: 40.77917, lon: -73.88 },
  { id: 'KJFK', name: 'JFK', lat: 40.63915, lon: -73.76393 }, { id: 'KEWR', name: 'Newark', lat: 40.6825, lon: -74.16944 }];
export async function loadRainNow(p = loc()) {
  if (!p || p === HARBOR) return;
  const id = p.id || null, now = Date.now(), key = p.lat.toFixed(3) + ',' + p.lon.toFixed(3);
  const had = S.rainNow[key];
  if ((had && now - had.at < 60e3) || pending.has('r' + key)) return;
  pending.add('r' + key);
  let radar = null, station = null;
  try { radar = radarAt(await fetchRainNow(), id, now); } catch (e) { /* no radar: the next source leads */ }
  for (const st of [...RAIN_NWS].sort((a, b) => nm(p, a) - nm(p, b)).slice(0, 2)) {
    try { const r = await nws.stationRain(st.id); if (r && now - r.t <= RAIN_MAX_AGE) { station = { ...r, name: st.name, dist: nm(p, st) }; break; } } catch (e) { /* next */ }
  }
  pending.delete('r' + key);
  // stored per place, so a slower answer for a place left behind never replaces the answer for the place in view
  if (!S.rainNow[key] || S.rainNow[key].at <= now) S.rainNow = Object.fromEntries([...Object.entries(S.rainNow).filter(([k]) => k !== key).slice(-19), [key, { key, radar, station, at: now }]]); // last 20 places
  emit();
}
export const rainNowFor = (p) => (p && S.rainNow[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)]) || null;
// ---------- measured wind and air temperature (decisions, Dec 19; the nearest source, owner, Jan 1) ----------
// Past hours of today show measured wind, and the day's high and low use measured temperature for the hours the forecast no longer has. Both come from
// the nearest station that is reporting, on the water (NOAA) or on land (an airport, NWS), within 15 nautical miles of the water in view. Farther
// away there is only the forecast. The lists are every NOAA and NWS station with wind or temperature around the water the app covers, checked Jan 1,
// 2027. Central Park gives temperature only: its wind is measured among trees.
// Testing: ?obs=airport skips the NOAA stations, to show the fallback.
const stations = (list, water) => list.map(([id, name, lat, lon]) => ({ id, name, lat, lon, water }));
const WIND_NOAA = stations([
  ['8465705', 'New Haven Harbor', 41.2833, -72.9083], ['8467150', 'Bridgeport Harbor', 41.1758, -73.184], ['8461490', 'New London', 41.3717, -72.0956],
  ['8510560', 'Montauk', 41.0483, -71.9594], ['8516945', 'Kings Point', 40.8103, -73.7649], ['8518750', 'The Battery', 40.7006, -74.0142],
  ['8519532', 'Mariners Harbor', 40.6383, -74.16], ['8530973', 'Robbins Reef', 40.6584, -74.0647], ['8531680', 'Sandy Hook', 40.4669, -74.0094]], true);
const AIRPORTS = stations([
  ['KPOU', 'Dutchess County Airport', 41.6267, -73.8842], ['KMGJ', 'Orange County Airport', 41.5092, -74.265], ['KSWF', 'Stewart Airport', 41.5, -74.1],
  ['KOXC', 'Waterbury-Oxford Airport', 41.4833, -73.1333], ['KDXR', 'Danbury Airport', 41.3717, -73.4844], ['KWST', 'Westerly Airport', 41.3497, -71.7989],
  ['KGON', 'Groton-New London Airport', 41.3275, -72.0494], ['KHVN', 'Tweed New Haven Airport', 41.2639, -72.8872], ['KBID', 'Block Island Airport', 41.1695, -71.5787],
  ['KBDR', 'Bridgeport Airport', 41.1642, -73.1266], ['KMTP', 'Montauk Airport', 41.0731, -71.9233], ['KHPN', 'Westchester County Airport', 41.0624, -73.7046],
  ['KJPX', 'East Hampton Airport', 40.9594, -72.2517], ['KCDW', 'Essex County Airport', 40.8764, -74.2831], ['KTEB', 'Teterboro Airport', 40.8589, -74.0567],
  ['KFOK', 'Gabreski Airport', 40.8505, -72.6193], ['KHWV', 'Brookhaven Airport', 40.8217, -72.8689], ['KMMU', 'Morristown Airport', 40.8, -74.4167],
  ['KISP', 'MacArthur Airport', 40.7939, -73.1017], ['KLGA', 'LaGuardia Airport', 40.7792, -73.88], ['KFRG', 'Republic Airport', 40.7344, -73.4164],
  ['KEWR', 'Newark Airport', 40.6825, -74.1694], ['KJFK', 'JFK Airport', 40.6392, -73.7639], ['KBLM', 'Monmouth Executive Airport', 40.1833, -74.1333]], false);
const AIR = [...AIRPORTS, ...stations([['KNYC', 'Central Park', 40.7833, -73.9667]], false)];
const MEASURED_NM = 15, QUIET = 2 * HOUR, skipWater = () => new URLSearchParams(location.search).get('obs') === 'airport';
const within = (list, p) => list.map((st) => ({ st, d: nm(p, st) })).filter((o) => o.d <= MEASURED_NM).sort((a, b) => a.d - b.d);
const windStations = (p) => within(skipWater() ? AIRPORTS : [...WIND_NOAA, ...AIRPORTS], p);
const calm = (o) => (o.kt > 0 ? o : { ...o, dir: null }); // an airport reports calm as 0 knots from 0 degrees: that is no direction, not north
const askStation = {
  // a station silent for over 2 hours is not reporting, so the next nearest is asked
  wind: async (st) => { const w = st.water ? await noaa.windToday([st.id]) : await nws.stationWind(st.id, dayStart(0) - HOUR); return w && w.rows && Date.now() - w.latest.t < QUIET ? { ...w, latest: calm(w.latest), rows: w.rows.map(calm) } : null; },
  temp: async (st) => { const a = await nws.stationTemps(st.id, dayStart(0) - QUIET); return a && Date.now() - a.rows[a.rows.length - 1].t < QUIET + HOUR ? a : null; },
};
const askedNow = new Map();
/** Asks a station, at most every 6 minutes. Its answer is kept under the station, so one that comes late can't land on a place you have moved
 *  on to. A station that stops answering keeps what it measured; `ok` says whether its last answer came. again: also ask one that just failed. */
function ask(kind, st, again) {
  const k = kind + st.id, all = S.measured[kind], was = all[st.id];
  if (askedNow.has(k)) return askedNow.get(k);
  if (was && Date.now() - was.tried < WIND_EVERY && (was.ok || !again)) return null;
  const job = askStation[kind](st).catch(() => null).then((r) => { all[st.id] = { tried: Date.now(), ok: !!r, rec: r || (was && was.rec) || null }; askedNow.delete(k); emit(); });
  askedNow.set(k, job); return job;
}
/** What is measured near a place: its stations, nearest first, until one answers. */
export async function loadMeasured(p = loc(), again = false) {
  if (asking()) return; // no place, so nothing to measure near
  const upTo = async (kind, list) => { for (const { st } of list) { await ask(kind, st, again); if (S.measured[kind][st.id]?.ok) return; } };
  await Promise.all([upTo('wind', windStations(p)), upTo('temp', within(AIR, p))]);
}
/** The measurement that stands for a place: the nearest station that answers. Undefined while the nearest has not answered yet, so a farther one is not
 *  shown first; false when none of them answers; 'none' when no station is near enough. */
function measuredFor(kind, list) {
  if (!list.length) return 'none';
  const silent = []; let kept = null;
  for (const { st, d } of list) {
    const m = S.measured[kind][st.id]; if (!m) return kept || undefined;
    const r = m.rec && { ...m.rec, name: st.name, water: st.water, dist: d, notReporting: [...silent] };
    if (m.ok) return r;
    silent.push(st.name); kept ||= r;
  }
  return kept || false;
}
export const windFor = (p) => measuredFor('wind', windStations(p));
export const airTempFor = (p) => measuredFor('temp', within(AIR, p));
export function refreshAll() {
  // Keep in-flight forecast requests deduplicated across reconnects.
  notBefore.clear(); waterNext.clear();
  for (const key of pending) if (!key.startsWith('w')) pending.delete(key);
  loadedAt = Date.now();
  loadStations(); loadOnce();
  refreshPlace(); loadNear();
  emit();
}
/** Forecasts for the place in view that age: weather, waves and the NWS harbor
 *  forecast. Each loader fetches again only when its data is older than FRESH and keeps what is shown meanwhile. */
function refreshPlace() { const p = loc(); if (asking()) return; ensureWx(p); ensureWaves(p); ensureMarine(p); }
// Stale data (feedback, Dec 19: a page left open showed an old forecast): weather and observations older than
// FRESH are reloaded when the app comes back to the front, and every 10 minutes while it is open. What was shown stays
// on screen until the new data arrives; each source keeps its own "updated" time.
const FRESH = 30 * 60e3; let loadedAt = Date.now();
export function refreshIfStale() {
  if (Date.now() - loadedAt >= FRESH) return refreshAll();
  // The selected location may have an older forecast than the global refresh.
  refreshPlace();
  emit();
}
// Readings that change fast are asked for again much sooner than FRESH: NWS alerts every 2 minutes, since a Special Marine
// Warning can last under an hour, and measured wind every 6 minutes, as often as NOAA's harbor stations report. Only while
// the app is open and online, and at once when it comes back to the front.
// Coast Guard notices every 5 minutes: the file is small, and its own collector sets how new it can be.
const ALERTS_EVERY = 2 * 60e3, WIND_EVERY = 6 * 60e3, CG_EVERY = 5 * 60e3;
export function refreshLive() {
  if (document.visibilityState !== 'visible' || S.net.offline) return;
  const now = Date.now();
  if (now - alertsTried >= ALERTS_EVERY) loadAlerts();
  if (counted() && S.near[nearKey] && now - S.near[nearKey].tried >= ALERTS_EVERY) loadNear();
  loadMeasured(); // each station at most every 6 minutes
  if (now - cgTried >= CG_EVERY) loadCoastGuard();
}
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { keepDate(); refreshIfStale(); refreshLive(); } });
addEventListener('pageshow', (e) => { if (e.persisted) { keepDate(); refreshIfStale(); refreshLive(); } });
setInterval(refreshLive, 30e3);
setInterval(() => { if (document.visibilityState === 'visible') refreshIfStale(); }, 10 * 60e3);
// the radar updates every 2 minutes, so rain Now is read again every 2 minutes while the app is open (MWT-045)
setInterval(() => { if (document.visibilityState === 'visible') loadRainNow(); }, 2 * 60e3);

// ---------- area reading ----------
/** Current stations on the same water as p, nearest first: never one across land, such as a Hudson station for the Harlem River (MWT-042).
 *  One that NOAA lists as weak and variable counts too: where it is the nearest, there is no prediction, and a farther one never stands in. */
export const stationsNear = (p) => sameWater(S.cst, p);
/** A tide station speaks for water within 4 nautical miles of it, measured over the water, never across land. By a straight line Shoelace Park on the
 *  Bronx River had the Hudson's tide, its highs three hours early, and Montauk's ocean side the bay's (Dec 30). Every place on the harbor's waters is
 *  within 4; Shoelace Park is not, and the river has no tide there (NYC DEP: fresh water north of East Tremont Avenue). Farther out, as off Montauk Point, no station is known to fit, so none is given. */
const TIDE_NM = 4;
export const nearestTide = (p) => nearestByWater(S.tst, p, TIDE_NM);
/** Why a place has no tide station: 'far' the nearest on its water is beyond that; 'other' the ones near it are on other water; 'none' nothing near. */
export const whyNoTide = (p) => (onWater(p) ? 'far' : (S.tst || []).some((s) => nm(p, s) <= TIDE_NM) ? 'other' : 'none');
/** Whether New York's harbor model and the wave buoy off the harbor are about this water. Within 55 nautical miles of The Battery is all the water the
 *  app covered before Montauk. Beyond it they are left out, never shown as if they were local. Measured wind and air temperature: windFor, airTempFor. */
export const nyWater = (p) => nm(p, BATTERY) <= 55;
const BATTERY = { lat: 40.7006, lon: -74.0142 };
/** Water temperature, measured: NOAA's nearest sensor within 6 nautical miles, measured over the water, for every place alike (owner, Dec 31).
 *  Farther sensors read other water: from November to January The Battery is about 3°F warmer than Jamaica Bay. When the nearest one is silent
 *  no other stands in. Gives {f, t, id, name}, null while it loads, false without a recent reading, or 'none' where no sensor is that near. */
const WATER_NM = 6, waterNext = new Map(), waterBusy = new Set();
let waterAt = {}; // the answer for the place in view: every redraw asks, and stations and places don't move
function waterStation(p) {
  if (waterAt.lat !== p.lat || waterAt.lon !== p.lon || waterAt.list !== S.wst) waterAt = { lat: p.lat, lon: p.lon, list: S.wst, s: nearestByWater(S.wst, p, WATER_NM)?.s || null };
  return waterAt.s;
}
export function waterTempFor(p) {
  if (!S.wst) return S.wst; // the list: null while it loads, false when NOAA didn't send it (asked for again in a minute)
  const s = waterStation(p); if (!s) return 'none';
  ensureWaterTemp(s.id);
  const r = S.wtemp[s.id]; return r ? Date.now() - r.t < noaa.WATER_MAX_AGE && { ...r, id: s.id, name: s.name } : r ?? null;
}
/** Asked for as soon as the list is in, before the many requests for currents, and once someone looks elsewhere; then every 10 minutes; after a failure, in a minute. A reading that came in before stays until it is too old. */
async function ensureWaterTemp(id) {
  if (waterBusy.has(id) || Date.now() < (waterNext.get(id) || 0)) return; waterBusy.add(id);
  let r = null, wait = 10 * 60e3;
  try { r = await noaa.waterTemp(id); } catch (e) { wait = 60e3; retryLater('wt', emit, wait + 100); }
  if (r || !S.wtemp[id]) S.wtemp[id] = r || false;
  waterNext.set(id, Date.now() + wait); waterBusy.delete(id); emit();
}
/** The station whose events drive the Slack chip and tidal charts for the current location, and its distance: the nearest on the same water,
 *  as the arrow on the map beside it (owner, Dec 29: "Launches pull data from the nearest data station or defined area"). */
export function stationFor(p = loc()) {
  if (p === HARBOR) return null;
  if (p.kind === 'station') { const s = (S.cst || []).find((x) => x.id === p.id); return s ? { s, d: 0 } : null; }
  return stationsNear(p)[0] || null;
}
export const primaryStation = (p = loc()) => stationFor(p)?.s || null;
export const DAYS_WEATHER = 7, DAYS_TIDE = 365; // tides and currents 12 months ahead (decision, Dec 18)
export const tidalOnly = () => S.day >= DAYS_WEATHER;
