// Expanded sheet (Explore spec v1.2 architecture): day selector, Tidal (stacked Current and Tide Height
// charts or one event list), Weather (Wind / Weather / Precipitation tabs or the Across list),
// Visibility / Sunset / Water temp, Swell & Waves, Marine activity, nearby places, and sources.
import { changeLine } from '../wxchange.js';
import { S, noticesNearby, placeCat, placeTypeName, set, loc, isAway, dayStart, primaryStation, stationFor, pred, tidePred, nearestTide, nyWater, windFor, airTempFor, waterTempFor, wxFor, wxGone, wavesFor, whyNoWaves, whyNoTide, retryWaves, ensureWaves, retryTide, retryCurrent, noaaState, marineHere, ensureMarine, PLACES, tidalOnly, viewT, rainNowFor, asking, hasPlace } from '../store.js';
import { spotName } from '../places.js';
import { subOf } from './dock.js';
import { currentReading } from '../reading.js';
import { listEnd } from '../day.js';
import { timeChart } from './charts.js';
import { I, wxIcon, arrowG, slackBar, SPATIAL_ICON, DATA_ICON, tideSquare } from '../icons.js';
import { currentAt, tideAt, slackName, ebbIsOurs } from '../data/noaa.js';
import { valueAt } from '../data/nws.js';
import { waveEnergyKJ } from '../data/waves.js';
import { parseMarinePeriod, periodDay } from '../data/marine.js';
import { sunTimes } from '../data/sun.js';
import { moonPhase, nextFullOrNew, moonIcon } from '../data/moon.js';
import { TIDE } from '../glyphs.js';
import { $, $$, esc, timeLabel, hourLabel, dateLabel, dateLong, weekday, card, deg3, nm, miles, fmtDist, HOUR, DAY, localMidnight, clamp, parts, wv as windV, windU, visV, distU, shortName, ft1 } from '../util.js';

let sig = '', A = null;
/** Nothing local to show, and why (owner, Dec 30): no forecast or station for this water, one that is too far away or on other water, or an answer that
 *  didn't come, which never reads as if there were none. Refresh asks for that one thing again, and says so when it didn't work. */
const WHY = { none: { waves: 'NWS has no wave forecast for this water.', tide: 'NOAA has no tide station for this water.' }, far: { waves: 'The nearest forecast is too far away to show.', tide: 'The nearest station is too far away to show.' },
  other: { waves: "The nearest forecast is for other water, so it isn't shown.", tide: "The nearest station is on other water, so it isn't shown." } };
const LOST = { current: 'NOAA currents unavailable', tide: 'NOAA tides unavailable', both: 'NOAA tides and currents unavailable' }, ABOUT = { current: 'current predictions', tide: 'tide predictions', both: 'tide and current predictions', waves: 'the wave forecast' };
const again = { waves: null, current: null, tide: null, both: null }; // 'busy' while it is asked for again, 'done' once that didn't bring it
function noneHTML(what, why) {
  if (WHY[why]) return `<div class="none" role="status"><strong>${what === 'waves' ? 'No local wave forecast available' : 'No local tide prediction available'}</strong><span>${WHY[why][what]}</span></div>`;
  return `<div class="none" role="status"><strong>${LOST[what] || 'Wave forecast could not be loaded'}</strong><span>${LOST[what] ? 'Refresh or check back soon.' : `${why === 'model' ? 'The wave model' : 'NWS'} didn't answer. There may be a forecast that we can't show.`}</span></div>
    ${A.refreshBtn(`data-again="${what}" data-f="again-${what}"`, ABOUT[what], again[what] === 'busy')}${again[what] === 'done' ? A.refreshFailed(what) : ''}`;
}
async function askAgain(what) {
  if (again[what] === 'busy') return; again[what] = 'busy'; renderExpanded(true);
  const ask = [...(what === 'waves' ? [retryWaves(loc())] : []), ...(/current|both/.test(what) ? [retryCurrent(primaryStation(loc()))] : []), ...(/tide|both/.test(what) ? [retryTide(nearestTide(loc()))] : [])];
  await Promise.all([...ask, new Promise((r) => { setTimeout(r, 400); })]); // long enough to be seen
  again[what] = 'done'; renderExpanded(true);
}
/** What stands in for NOAA's currents or tides when there are none to show, one rule for the chart and the List (owner, Dec 31). */
const NOT_HERE = { current: { near: 'No nearby current station.', empty: 'No current predictions for this date.', list: 'Loading current stations…', loading: 'Loading NOAA current predictions…' },
  tide: { empty: 'No tide predictions for this date.', list: 'Loading tide stations…', loading: 'Loading NOAA tide predictions…' } };
const line = (x) => `<p class="note" role="status">${x}</p>`;
function notHere(what, state, st) {
  if (state === 'failed') return noneHTML(what, 'failed');
  if (state === 'none' && what === 'tide') return noneHTML('tide', whyNoTide(loc()));
  return line(NOT_HERE[what][state === 'none' ? 'near' : state === 'empty' ? 'empty' : st ? 'loading' : 'list']);
}
const svgSm = (icon, px = 18) => icon.replace(/class="i( [^"]*)?"/, (m) => `${m} style="width:${px}px;height:${px}px"`);

/** What of a measurement changes the page: which station, how much of the day, and how new. */
const measuredSig = (m) => (m && m.rows ? [m.id, m.rows.length, m.latest?.t, m.notReporting.length, m.dist.toFixed(1)].join() : String(m));
/** Wind for one day, observed then forecast (decisions, Dec 19). On today every hour up to the last observation
 *  has a value, with no gaps: wind and gust measured at the station where it reported them; where it did not (a missing
 *  hour, or an NWS airport hour with no gust reported), the NWS forecast for that hour, marked as an estimate. A
 *  measured value is never replaced by a forecast one, and a gust is never shown below the wind. Values in mph (windV
 *  converts). Returns the hour the forecast starts and the filled rows before it: {t, w, gu, dir, estW, estG}. */
function windSplit(g, hrs, d0) {
  const fF = hrs.find((t) => valueAt(g.wind, t) != null) ?? Infinity, KTM = 1.15078;
  const near = S.day === 0 && windFor(loc()), raw = near && near.rows ? near.rows.filter((o) => o.t >= d0 && o.t <= Date.now()) : [];
  if (!raw.length) return { cut: fF, obs: [] };
  const cut = Math.max(fF === Infinity ? 0 : fF, raw[raw.length - 1].t + HOUR), by = new Map(raw.map((o) => [o.t, o])), obs = [];
  for (let t = d0; t < cut; t += HOUR) {
    const o = by.get(t), fw = valueAt(g.wind, t), fg = valueAt(g.gust, t), fd = valueAt(g.dir, t);
    const w = o ? o.kt * KTM : fw, estW = !o; if (w == null) continue;
    let gu = o && o.gust != null ? o.gust * KTM : fg, estG = !(o && o.gust != null);
    if (gu == null) { gu = w; estG = true; }
    if (gu < w) gu = w; // a gust is never below the wind
    obs.push({ t, w, gu, dir: o && o.dir != null ? o.dir : fd, estW, estG });
  }
  return { cut, obs };
}

export function initExpanded(actions) {
  A = actions;
  const e = $('#exp');
  e.addEventListener('click', (ev) => {
    const b = ev.target.closest('button'); if (!b) return;
    const d = b.dataset;
    if (d.again) askAgain(d.again);
    else if (b.id === 'cur-tip-b') { tipOpen = !tipOpen; modeledLine(); }
    else if (d.day != null) set({ day: +d.day, t: null, exact: false });
    else if (d.group === 'tidal') set({ tideView: d.mode });
    else if (d.group === 'weather') set({ weatherView: d.mode });
    else if (d.tab) set({ atmoTab: d.tab });
    else if (d.event) actions.inspectEvent(+d.event);
    else if (d.place) actions.openPlace(d.place);
    else if (b.id === 'x-cal') actions.openDate();
    else if (b.id === 'x-ret') { if (isAway()) actions.returnToRef(); }
    else if (b.id === 'm-info') actions.marineInfo();
    else if (d.info) actions.sectionInfo(d.info);
    else if (b.id === 'g-open') actions.openGlossary();
    else if (b.id === 'm-notices') actions.openNotices();
    else if (b.id === 'm-toggle') showTypes(b, b.getAttribute('aria-expanded') !== 'true');
  });
}

/** The vessel types under Marine Activity, shown or put away. */
function showTypes(b, on) { b.setAttribute('aria-expanded', on); $('#m-types').hidden = !on; b.querySelector('span').textContent = on ? 'Hide details' : 'View details'; b.querySelector('svg').style.transform = on ? 'rotate(180deg)' : ''; }

// New readings redraw the whole sheet. What the reader has open, how far each strip is scrolled, the time touched on a chart and where the keyboard
// is stay as they were, for as long as the sheet is about the same place (owner, Dec 30). Another place starts fresh, and another
// day starts its strips and charts fresh. The chosen tabs and Chart or List are in S.
const STRIPS = '.hstrip, .across';
let drawnPlace = null, drawnDay = null;
const chartKey = (c) => c.host.id || c.host.parentElement?.id;
/** A way to find the same control again after a redraw: its id, or its kind and data, and which one of those it is. */
function controlOf(root) {
  const el = document.activeElement; if (!el || el === root || !root.contains(el)) return null;
  const find = el.id ? '#' + CSS.escape(el.id) : (el.classList.length ? `${el.localName}.${CSS.escape(el.classList[0])}` : el.localName) + [...el.attributes].filter((a) => /^data-(?!key)/.test(a.name)).map((a) => `[${a.name}="${CSS.escape(a.value)}"]`).join('');
  return { find, n: [...root.querySelectorAll(find)].indexOf(el), ptr: el.classList.contains('ptr') }; // ptr: touched, so no keyboard outline (src/ui/charts.js)
}
function readerState() {
  const root = $('#exp');
  return { types: $('#m-toggle')?.getAttribute('aria-expanded') === 'true', sources: !!$('#srcacc')?.open, strips: [...root.querySelectorAll(STRIPS)].map((e) => [e.classList[0], e.scrollLeft]),
    charts: allCharts.filter((c) => c.host.isConnected && c.sel() != null).map((c) => [chartKey(c), c.sel()]), focus: controlOf(root) };
}
function restoreReader(was) {
  const root = $('#exp');
  if (was.types && $('#m-toggle')) showTypes($('#m-toggle'), true);
  if (was.sources && $('#srcacc')) $('#srcacc').open = true;
  if (drawnDay === S.day) {
    for (const [kind, x] of was.strips) { const e = root.querySelector('.' + kind); if (e) e.scrollLeft = x; }
    for (const [key, at] of was.charts) allCharts.find((c) => chartKey(c) === key)?.select(at);
  }
  const el = was.focus && root.querySelectorAll(was.focus.find)[was.focus.n];
  if (el) { if (was.focus.ptr) el.classList.add('ptr'); el.focus({ preventScroll: true }); }
}

export function renderExpanded(force) {
  if (asking()) { sig = drawnPlace = null; $('#exp').innerHTML = ''; return; } // no place, no conditions
  if (S.sheet !== 'expanded' && innerWidth < 900) return;
  const p = loc(), st = primaryStation(p), nt = nearestTide(p), w = wxFor(p), wv = wavesFor(p);
  if (wv === undefined) ensureWaves(p);
  const mz = marineHere(p);
  if (mz === undefined) ensureMarine(p);
  const cs = noaaState('c', st), ts = noaaState('t', nt && nt.s);
  for (const [k, back] of [['current', cs !== 'failed'], ['tide', ts !== 'failed'], ['both', cs !== 'failed' || ts !== 'failed'], ['waves', !!wv]]) if (back && again[k] === 'done') again[k] = null; // it came after all
  const s2 = [mz === undefined ? -1 : mz === null ? 0 : mz.zone ? mz.fc.updated : 'none', p.kind, p.id || p.lat, S.day, S.tideView, S.weatherView, S.atmoTab, isAway(), st && (S.cev[st.id] || []).length, st && (S.cser[st.id] || []).length, nt && (S.thl[nt.s.id] || []).length, nt && (S.tser[nt.s.id] || []).length, w?.at, S.day === 0 ? Math.floor(Date.now() / HOUR) : null, wv ? 1 : wv === null ? 0 : -1, !!S.model, S.buoy ? 1 : 0, JSON.stringify(waterTempFor(p)), S.day === 0 ? measuredSig(airTempFor(p)) + measuredSig(windFor(p)) : 0, S.ref.id, String(noticesNearby(p)), !!S.cst, !!S.tst, S.currentIndexFailed, S.tideIndexFailed, S.net.noaa, S.net.nws, !!S.zone, S.net.offline, cs, ts, S.wavesAt[p.lat.toFixed(3) + ',' + p.lon.toFixed(3)], S.day === 0 && S.atmoTab === 'precip' ? rainNowKey(p, w) : null].join('|');
  if (!force && s2 === sig) { patchRainNow(p, w); patchTidalNow(); const e = $('#x-sub'); if (e && e.textContent !== subOf(p)) e.textContent = subOf(p); return; } sig = s2; lastLive = Date.now();
  const panel = innerWidth >= 900 ? $('#sheet') : $('#exp');
  const scroll = panel.scrollTop;
  // Keep a shortcut aligned through late data, but leave manual scrolling alone.
  const anchor = scroll > 0 && ['#p-current', '#p-tide', '#g-weather']
    .find(id => $(id) && Math.abs(sectionGap($(id), panel)) < 2);
  const d0 = dayStart(), d1 = dayStart(S.day + 1), today = S.day === 0;
  const placeKey = `${p.kind}|${p.id || `${p.lat},${p.lon}`}`, was = drawnPlace === placeKey ? readerState() : null; drawnPlace = placeKey;
  $('#exp').innerHTML = `
    <div class="exp-head">
      <div class="locrow"><div class="nm"><h1>${esc(p.name)}</h1><p id="x-sub">${esc(subOf(p))}</p></div><button class="retbtn" id="x-ret" data-state="${isAway() ? 'away' : 'at'}" aria-disabled="${!isAway()}" aria-label="${isAway() ? 'Return to ' + esc(S.ref.name) : 'At reference: ' + esc(S.ref.name)}">${I.ret}</button></div>
      ${daysHTML()}
    </div>
    <div class="datectx"><strong>${today ? 'Today' : dateLabel(d0)}</strong> · ${tidalOnly() ? 'Tidal predictions only. Weather forecasts reach 7 days.' : 'Local time'}</div>
    <article class="card" id="g-tidal">${safe('Tidal', () => tidalHTML(p, st, nt))}</article>
    <article class="card" id="g-weather">${safe('Weather', () => weatherHTML(p, w))}</article>
    ${safe('', () => secondaryHTML(p, w))}
    <article class="card" id="g-swell">${safe('Swell & Waves', () => swellHTML(p, wv, mz))}</article>
    <article class="card" id="g-marine">${safe('Marine Activity', () => marineHTML(p))}</article>
    <article class="card">${safe('Nearby launches & landings', () => nearbyHTML(p))}</article>
    <article class="card" id="g-sources">${safe('Data, Sources & Glossary', () => sourcesHTML(p, st, nt, w, wv))}</article>`;
  try { mountCharts(p, st, nt, w, wv, d0, d1); } catch (e) { console.error('[MWT] charts', e); }
  if (was) restoreReader(was); // before the scroll position, which counts on the open sections' height
  drawnDay = S.day;
  // Restoring before the charts have height lets scroll anchoring push the target down the sheet.
  panel.scrollTop = scroll;
  if (anchor && $(anchor)) panel.scrollTop += sectionGap($(anchor), panel);
}

/** One section failing (unexpected live data) must not take the rest of the sheet with it. */
function safe(title, fn) {
  try { return fn(); } catch (e) { console.error('[MWT] section', title, e); return title ? `${sectionHead(title)}<p class="note">This section could not be drawn from the data received.</p>` : ''; }
}

function daysHTML() {
  const q = [0, 1, 2, 3, 4].map((i) => { const t = dayStart(i) + 12 * HOUR; return `<button data-day="${i}" aria-pressed="${S.day === i}" aria-label="${i === 0 ? 'Today' : dateLabel(t)}">${i === 0 ? 'Today' : weekday(t)}<br>${parts(t).day}</button>`; }).join('');
  return `<div class="days"><div class="q" role="group" aria-label="Forecast date">${q}</div><button class="cal" id="x-cal" aria-label="Choose another date, up to 12 months ahead" aria-pressed="${S.day > 4}">${svgSm(I.cal, 19)}</button></div>`;
}

/** Every section starts the same way (owner, Dec 31): its title with the ⓘ beside it, and on that row, at the far end, the section's Chart and List switch
 *  where it has one. info is the button's own attribute: data-info, or an id. */
function sectionHead(title, info = '', side = '') {
  return `<div class="ghead"><div class="gh"><h2>${esc(title)}</h2>${info ? `<button class="iconbtn" ${info} aria-label="About ${esc(title)}">${I.info}</button>` : ''}</div>${side}</div>`;
}
const viewSwitch = (group, title, view) => `<div class="seg" role="group" aria-label="${title} display">${[['charts', 'Chart'], ['list', 'List']].map(([k, t]) => `<button data-group="${group}" data-mode="${k}" aria-pressed="${view === k}">${t}</button>`).join('')}</div>`;

// ---------------- Tidal ----------------
function tidalHTML(p, st, nt) {
  const seg = viewSwitch('tidal', 'Tidal', S.tideView);
  return tidalBody(p, st, nt, seg);
}
/** Station lines: shown under Data & sources (decision, Dec 16), not under each chart. */
function stationLines(p, st, nt) {
  const curSrc = st ? `NOAA ${esc(shortName(st.name))} (${st.id})${stationFor(p).d > 0.05 ? ' · ' + fmtDist(stationFor(p).d) : ''} · Predicted · Point${st.type === 'S' ? ' · event times only' : ''}` : 'No NOAA current station nearby';
  const tideSrc = nt ? `NOAA ${esc(shortName(nt.s.name))} (${nt.s.id})${nt.d > 0.05 ? ' · ' + fmtDist(nt.d) : ''} · Predicted · Point · MLLW` : 'No NOAA tide station nearby';
  return { curSrc, tideSrc };
}
/** When the current reading in the sheet is the harbor model and the chart and list are a NOAA station somewhere else,
 *  say so where the numbers sit (paddler testing, Dec 19). */
const CUR_NOTE_ON = true; // awaiting approval of the wording (Dec 19)
function curSourceNote(p, st) {
  if (!CUR_NOTE_ON || noaaState('c', st) !== 'here') return ''; // with no currents in it, the chart or list is not that station's
  const cr = currentReading(viewT(), p), k = cr.primary && cr.primary.src && cr.primary.src.kind;
  if (k !== 'model') return '';
  // below the chart or list, like every note (decision, Dec 19)
  return `<p class="note srcdiff">This ${S.tideView === 'list' ? 'list' : 'chart'} is NOAA ${esc(shortName(st.name))} station, ${fmtDist(stationFor(p).d)} away. The current in the summary is the NOAA harbor model at this point, so the two can differ.</p>`;
}
function tidalBody(p, st, nt, seg) {
  if (S.tideView === 'list') return `${sectionHead('Tidal', 'data-info="tidal"', seg)}${eventList(st, nt)}${curSourceNote(p, st)}`;
  return `${sectionHead('Tidal', 'data-info="tidal"', seg)}
    <section class="part" id="p-current"><div class="phead">${svgSm(I.current)}<h3>Current</h3></div><div class="readout"></div><div class="ch"></div>
      <div id="cur-modeled"></div><div class="readout2 sub" id="slack-ctx"></div>${curSourceNote(p, st)}</section>
    <section class="part" id="p-tide"><div class="phead">${svgSm(TIDE.neutral)}<h3>Tide Height</h3></div><div class="readout"></div><div class="ch"></div></section>`;
}

function eventList(st, nt) {
  const d1 = dayStart(S.day + 1), now = Date.now();
  // Today: start at the last current event before now, so the next transition reads in context (decision, Dec 17).
  // Falls back to the last High or Low when no current station is loaded. Other days show the whole day.
  let d0 = dayStart();
  if (S.day === 0) {
    const lastCur = st && S.cev[st.id] ? S.cev[st.id].filter((e) => e.t <= now).pop() : null;
    const lastTide = nt && S.thl[nt.s.id] ? S.thl[nt.s.id].filter((e) => e.t <= now).pop() : null;
    const last = lastCur || lastTide;
    if (last) d0 = last.t;
  }
  // an arrow and its row in the list agree: NOAA's own direction at that time where there is one
  const toward = (e) => { const c = currentAt(st, pred(st), e.t); return c && c.type !== 'slack' ? c.dir : e.ty === 'flood' ? e.fd : e.ed; };
  // Today runs without a gap up to the second next current event and the second next tide, whichever comes last; those after midnight stand under a
  // "Tomorrow" row (owner, Dec 31). Other days show that day only.
  const end = S.day === 0 ? listEnd(now, d1, st && S.cev[st.id], nt && S.thl[nt.s.id]) : d1, listed = (all) => all.filter((e) => e.t >= d0 && e.t < end);
  const cur = st && S.cev[st.id] ? listed(S.cev[st.id]).map((e) => ({ t: e.t, kind: e.ty, label: e.ty === 'slack' ? slackName(S.cev[st.id], e) : e.ty === 'flood' ? 'Max Flood' : 'Max Ebb', v: e.ty === 'slack' ? '0.0 kt' : Math.abs(e.v).toFixed(1) + ' kt', go: true, dir: e.ty === 'slack' ? null : toward(e) })) : [];
  const tid = nt && S.thl[nt.s.id] ? listed(S.thl[nt.s.id]).map((e) => ({ t: e.t, kind: 'tide', label: e.type === 'H' ? 'High' : 'Low', v: ft1(e.v) + ' ft', go: true, hl: e.type })) : [];
  const rows = [...cur, ...tid].sort((a, b) => a.t - b.t);
  // what is missing, in the chart's words: a list without currents or tides must not read as a day without any. What didn't come, or not yet, stands
  // above the list; that this water has no station, or its station nothing for this date, stands below it, like every note
  const cs = noaaState('c', st), ts = noaaState('t', nt && nt.s), lost = (x) => x === 'failed', kinds = [['current', cs, st], ['tide', ts, nt]], say = (when) => kinds.filter(([, x]) => when(x)).map((k) => notHere(...k)).join('');
  if (cs === 'loading' && ts === 'loading') return line('Loading NOAA events…');
  const over = lost(cs) && lost(ts) ? noneHTML('both', 'failed') : say((x) => lost(x) || x === 'loading'), under = say((x) => x === 'none' || x === 'empty');
  if (!rows.length) return over + under;
  const ic = (r) => r.kind === 'slack' ? '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4.5"/><path d="M2 12h3M19 12h3"/></svg>'
    : r.kind === 'tide' ? (r.hl === 'H' ? '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M3 19q4.5-4 9 0t9 0M12 15V4m-4 4 4-4 4 4"/></svg>' : '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M3 19q4.5-4 9 0t9 0M12 3v11m-4-4 4 4 4-4"/></svg>')
    : r.kind === 'ebb' ? `<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v15M6 13l6 6 6-6"/></svg>`
    : `<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V5M6 11l6-6 6 6"/></svg>`;
  let html = '', placedNow = false, placedNext = false;
  for (const r of rows) {
    if (S.day === 0 && !placedNow && r.t > now) { html += `<tr class="nowrow"><td colspan="4">Now · ${timeLabel(now)}</td></tr>`; placedNow = true; }
    if (S.day === 0 && !placedNext && r.t >= d1) { html += `<tr class="dayrow"><td colspan="4">Tomorrow · ${esc(dateLabel(d1))}</td></tr>`; placedNext = true; }
    const cls = (r.kind === 'slack' ? 'slackr' : r.kind) + (S.day === 0 && r.t < now ? ' past' : '');
    html += `<tr class="${cls}"><td>${r.t < dayStart() ? 'Yesterday ' : ''}${timeLabel(r.t)}</td><td><button class="go lab" data-event="${r.t}" aria-label="Show map at ${r.label}, ${timeLabel(r.t)}">${ic(r)}<span>${r.label}</span></button></td><td class="tw">${Number.isFinite(r.dir) ? `${card(r.dir)} ${String(Math.round(r.dir)).padStart(3, '0')}°` : ''}</td><td>${r.v}</td></tr>`;
  }
  if (S.day === 0 && !placedNow) html += `<tr class="nowrow"><td colspan="4">Now · ${timeLabel(now)}</td></tr>`; // late in the day: Now after the last event
  return `${over}<table class="evlist"><thead><tr><th>Time</th><th>Event</th><th class="tw">Toward</th><th>Value</th></tr></thead><tbody>${html}</tbody></table>${under}`;
}

// ---------------- Weather ----------------
function weatherHTML(p, w) {
  const seg = viewSwitch('weather', 'Weather', S.weatherView);
  const head = sectionHead('Weather', 'data-info="weather"', tidalOnly() ? '' : seg);
  if (tidalOnly()) return head + `<p class="note">NWS forecasts reach 7 days. Wind, weather and precipitation for ${dateLabel(dayStart())} are not published yet.</p>`;
  if (!w) return head + (wxGone(p) ? `<p class="note">The NWS forecast could not be loaded.</p><button class="retry" data-retry="nws">Try again</button>` : `<p class="note">Loading the NWS forecast…</p>`);
  const src = `<p class="note">NWS forecast grid ${esc(w.g.cell)} · Forecast · Area · updated ${timeLabel(Date.parse(w.g.updated))} · Wind is named by the direction it comes from.</p>`;
  if (S.weatherView === 'list') return head + acrossHTML(w);
  const tabs = ['wind', 'weather', 'precip'].map((k) => `<button role="tab" data-tab="${k}" aria-selected="${S.atmoTab === k}">${k === 'wind' ? 'Wind' : k === 'weather' ? 'Weather' : 'Precipitation'}</button>`).join('');
  let panel = '';
  const hrs = dayHrs(), g = w.g;
  if (S.atmoTab === 'wind') {
    // the summary covers everything the chart shows: today's observed hours before the forecast, then the forecast
    const { cut: ff, obs: ob } = windSplit(g, hrs, dayStart());
    const ws = [...ob.map((o) => windV(o.w)), ...hrs.filter((t) => t >= ff).map((t) => windV(valueAt(g.wind, t)))].filter((v) => v != null);
    const gs = [...ob.map((o) => windV(o.gu)), ...hrs.filter((t) => t >= ff).map((t) => windV(valueAt(g.gust, t)))].filter((v) => v != null);
    const lo = Math.round(Math.min(...ws)), hi = Math.round(Math.max(...ws));
    const key = ws.length ? keyHTML(lo === hi ? lo : `${lo}–${hi}`, windU(), gs.length ? `Gusts up to ${Math.round(Math.max(...gs))} ${windU()}` : 'Gusts not available') : keyHTML('—', '', 'No wind forecast for this day');
    panel = `<div class="readout wxhead"${keyAttr(key)}>${key}</div><div class="ch" id="ch-wind"></div><div class="legend"><span><i class="ln"></i>Wind</span><span><i class="ln dash"></i>Gusts</span><span class="grow"></span><span class="sub">Arrows: where the wind blows</span></div><p class="wline" hidden></p>`;
  } else if (S.atmoTab === 'weather') {
    const t = S.day === 0 ? Math.floor(Date.now() / HOUR) * HOUR : dayStart() + 12 * HOUR;
    const temps = hrs.map((h) => tempAt(g, h)).filter((v) => v != null), tx = textAt(w, t), fl = valueAt(g.feels, t);
    const tt = tempAt(g, t), hl = temps.length && dayCovered(g, hrs) ? `H ${Math.round(Math.max(...temps))}° L ${Math.round(Math.min(...temps))}°` : '', ic = svgSm(wxIcon(tx?.text, isDayAt(t)), 26);
    const sub = [esc(tx?.text || 'Description not available'), hl, fl != null && S.day === 0 ? `Feels like ${Math.round(fl)}°` : ''].filter(Boolean).join(' · ');
    // today leads with the temperature now; other days with the day's high and low, as a forecast has no single "now"
    panel = `<div class="readout wxhead">${S.day === 0 && tt != null ? keyHTML(`${Math.round(tt)}`, `°F ${ic}`, sub) : keyHTML(hl || '—', ic, [esc(tx?.text || 'Description not available'), 'midday'].join(' · '))}</div>
      <div class="hstrip" tabindex="0" aria-label="Hourly temperature and chance of rain, scroll sideways">${[...hrs, dayStart(S.day + 1)].filter((h) => S.day > 0 || h >= Math.floor(Date.now() / HOUR) * HOUR).map((h) => { const x = textAt(w, h); return `<div class="${S.day === 0 && h === Math.floor(Date.now() / HOUR) * HOUR ? 'now' : ''}"><span class="t">${hourLabel(h)}</span>${svgSm(wxIcon(x?.text, isDayAt(h)), 24)}<span class="m">${valueAt(g.temp, h) != null ? Math.round(valueAt(g.temp, h)) + '°' : '—'}</span><span class="p">${valueAt(g.pop, h) != null ? Math.round(valueAt(g.pop, h)) + '%' : ''}</span>${(valueAt(g.qpf, h) ?? 0) >= 0.01 ? `<span class="q" aria-label="about ${valueAt(g.qpf, h).toFixed(2)} inches expected">${valueAt(g.qpf, h).toFixed(2)} in</span>` : ''}</div>`; }).join('')}</div>${wxSummary(w)}`;
  } else {
    const rn = rainNow(loc(), w), src = rn ? rn.src : rainSrc(w, null);
    const key = rainKey(w);
    // below the chart, only what radar shows falling now (rain.now.observed); a dry radar adds no sentence, and start and
    // end times stay out because the chart shows them
    const when = '';
    const nowLine = rn && rn.lead === 'radar' && !/^No /.test(rn.head) ? `${esc(rn.head)} now.` : '';
    panel = `<div class="readout wxhead"${keyAttr(key)}>${key}</div><div class="ch" id="ch-rain"></div><div class="legend"><span><i class="bar"></i>Expected precipitation</span></div>${rainGap(w)}${nowLine || when ? `<p class="wline">${[nowLine, when].filter(Boolean).join(' ')}</p>` : ''}${src ? `<p class="nowsrc">${src}</p>` : ''}`;
  }
  return head + `<div class="tabs-in" role="tablist" aria-label="Weather">${tabs}</div><section role="tabpanel">${panel}</section>`;
}
// Weather header (decision, Dec 27): the day's measure in large type, one qualifying line under it. Touching a
// chart puts the hour there instead (time, value, line), and lifting the finger brings the day back.
const keyHTML = (v, unit, sub) => `<span class="kt"></span><span class="kv">${v}${unit ? `${unit === '%' ? '<small class="pct">' : ' <small>'}${unit}</small>` : ''}</span><span class="ks">${sub || ''}</span>`;
const hourHTML = (time, v, unit, sub) => `<span class="kt">${time}</span><span class="kv">${v}${unit ? ` <small>${unit}</small>` : ''}</span><span class="ks">${sub || ''}</span>`;
const keyAttr = (html) => ` data-key="${esc(html)}"`;
/** The hours a Weather header covers: today from this hour to midnight, other days the whole day. */
const keyHrs = () => dayHrs().filter((h) => S.day > 0 || h >= nowHr());
/** NWS gives rain amounts about three days ahead, and chances for seven. An hour without an amount has no bar, as a dry hour has none, so a line
 *  under the chart says which hours have none; without it an unknown day reads as a dry one (Dec 30). */
function rainGap(w) {
  const hs = keyHrs(), has = (h) => valueAt(w.g.qpf, h) != null, last = hs.findLastIndex(has);
  if (hs.every(has) || !hs.some((h) => valueAt(w.g.pop, h) != null)) return '';
  return `<p class="note">NWS has no rain amounts ${last < 0 ? 'for this day yet' : hs.slice(0, last + 1).every(has) ? `after ${hourLabel(hs[last] + HOUR)} yet` : 'for some of these hours'}.</p>`;
}
/** Precipitation header: expected amount and the highest chance over keyHrs. A missing hour is never counted as zero. */
function rainKey(w) {
  // Copy Matrix rain.summary and rain.day (approved Dec 27, confirmed Dec 28): the chance leads; the amount only from
  // 0.1 in, to one decimal, and never while snow is forecast (it is melted water, not depth). A missing hour is never zero.
  const g = w.g, hs = keyHrs(), qs = hs.map((h) => valueAt(g.qpf, h)), known = qs.filter((v) => v != null), sum = known.reduce((a, v) => a + v, 0);
  const pops = hs.map((h) => valueAt(g.pop, h)).filter((v) => v != null), top = pops.length ? Math.round(Math.max(...pops)) : null;
  const span = S.day === 0 ? 'through midnight' : dateLong(dayStart()).split(',')[0];
  if (top == null) return keyHTML('—', '', 'Forecast unavailable.');
  const snow = hs.some((h) => /snow|flurr|blizzard|sleet|wintry/i.test(textAt(w, h)?.text || ''));
  if (top === 0 && known.length === qs.length && sum < 0.005) return keyHTML('0', '%', `No precipitation expected ${span}.`);
  const amt = snow || sum < 0.05 ? '' : known.length < qs.length ? ` At least ${sum.toFixed(1)} inches possible.` : ` About ${sum.toFixed(1)} inches possible.`;
  return keyHTML((top < 100 ? 'Up to ' : '') + top, '%', `chance of precipitation ${span}.${amt}`);
}
// Summaries compare the current reading with subsequent hours on the selected date.
const nowHr = () => Math.floor(Date.now() / HOUR) * HOUR;
const aheadHrs = () => dayHrs().filter(h => S.day > 0 || h > nowHr());
const sentence = x => x ? x.toLowerCase() : '';
const sumHTML = parts => parts.length ? `<p class="wline">${parts.join('<span class="wsep"> · </span>')}</p>` : '';
const spanText = (lo, hi) => lo === hi ? String(lo) : `${lo}–${hi}`;
function forecastLead(current, lo, hi, down, up) {
  if (S.day > 0) return esc(weekday(dayStart())) + ' ';
  if (current == null) return 'Forecast ';
  if (hi < current) return down + ' to ';
  if (lo > current) return up + ' to ';
  return lo === hi ? 'steady at ' : 'expected range ';
}
function windSummary(lt, hours, g) {
  const lines = [], unit = windU(), speed = mph => Math.round(windV(mph));
  const current = lt?.kt == null ? null : speed(lt.kt * 1.150779);
  if (current != null) {
    const dir = lt.dir == null ? '' : ` ${card(lt.dir)} (${deg3(lt.dir)})`;
    const gust = lt.gust > lt.kt ? `, gusting to ${speed(lt.gust * 1.150779)} ${unit}` : '';
    lines.push(`${current} ${unit}${dir}${gust}`);
  }
  if (hours.length) {
    const speeds = hours.map(h => speed(valueAt(g.wind,h)));
    const lo = Math.min(...speeds), hi = Math.max(...speeds);
    const dirs = hours.map(h => valueAt(g.dir,h)).filter(d => d != null).map(card);
    const changes = dirs.filter((d,i) => d !== dirs[i-1]);
    const range = spanText(lo,hi);
    let phrase = forecastLead(current,lo,hi,'easing','increasing') + range + ' ' + unit;
    if (changes.length === 1) phrase += ' ' + changes[0];
    if (changes.length === 2) phrase += `, shifting from ${changes[0]} to ${changes[1]}`;
    if (changes.length > 2) phrase += ' with variable direction';
    const peaks = hours.filter(h => valueAt(g.gust,h) != null && valueAt(g.gust,h) > valueAt(g.wind,h));
    if (peaks.length) {
      const top = peaks.reduce((a,b) => valueAt(g.gust,b) > valueAt(g.gust,a) ? b : a);
      phrase += `. Gusts may reach ${speed(valueAt(g.gust,top))} ${unit} around ${hourLabel(top)}.`;
    }
    lines.push(phrase);
  }
  return lines;
}
/** Only what is about to change; empty when nothing does (src/wxchange.js). */
function wxSummary(w) {
  const line = changeLine(aheadHrs().map((h) => ({ h, text: textAt(w, h)?.text, temp: tempAt(w.g, h) })), S.day === 0);
  return line ? `<p class="wline">${esc(line)}</p>` : '';
}
function rainWindows(hours) {
  const groups = [];
  for (const t of hours) {
    const last = groups[groups.length - 1];
    if (last && last.end === t) last.end += HOUR;
    else groups.push({start: t, end: t + HOUR});
  }
  if (groups.length > 3) return 'at several times';
  return groups.map(({start,end}) => end - start === HOUR
    ? 'around ' + hourLabel(start)
    : 'from ' + hourLabel(start) + ' to ' + (end === dayStart(S.day+1) ? 'midnight' : hourLabel(end))).join(' and ');
}
// Rain intensity by rate, as defined for weather observing (NWS Federal Meteorological Handbook No. 1; AMS glossary):
// light up to 0.10 in/h, moderate 0.11 to 0.30, heavy over 0.30. Decision, Dec 24: the chart names the intensity.
export const RAIN_BANDS = [{ from: 0, to: 1, label: 'Light', cls: 'b-light' }, { from: 1, to: 2, label: 'Moderate', cls: 'b-mod' }, { from: 2, to: 3, label: 'Heavy', cls: 'b-heavy' }];
// Equal height for each band (decision, Dec 24): a rate is placed within its own band, so
// light rain is not squeezed into a thin strip. Heavy runs from 0.30 to 1.00 in/h; anything above sits at the top.
export function rainBandPos(q) {
  if (q == null) return null;
  return q <= 0.10 ? Math.max(0, q) / 0.10 : q <= 0.30 ? 1 + (q - 0.10) / 0.20 : 2 + Math.min(1, (q - 0.30) / 0.70);
}
export function rainIntensity(q) {
  if (q == null) return null;
  const r = Math.round(q * 100) / 100;
  return q < 0.005 ? 'No rain' : r <= 0.10 ? 'Light' : r <= 0.30 ? 'Moderate' : 'Heavy';
}
/** Source and age under the chart (Copy Matrix rain.now.source.radar, approved Dec 27): "Radar {time} · Forecast from {time}",
 *  "Radar unavailable · Forecast from {time}", and on another day "Forecast from {time} today". The forecast time is when
 *  the forecast behind the viewed day was issued: the NOAA blend's run where it reaches that day, else the NWS update. */
function rainSrc(w, radar) {
  const g = w.g, run = g.rain && dayStart() < g.rain.until ? g.rain.run : g.updated, t = Date.parse(run || '');
  const at = Number.isFinite(t) ? 'Forecast from ' + timeLabel(t) + (t < dayStart(0) ? ' ' + weekday(t) : S.day !== 0 ? ' today' : '') : '';
  if (S.day !== 0) return at;
  return [radar ? 'Radar ' + timeLabel(radar.t) : 'Radar unavailable', at].filter(Boolean).join(' · ');
}
/** Precipitation now, today only: the radar estimate at the place, when there is one. No station readings (decision, Dec 27).
 *  {lead, head, src}; null on other days. */
function rainNow(p, w) {
  if (S.day !== 0 || !w) return null;
  const r = rainNowFor(p), word = (v) => { const n = rainIntensity(v); return n == null ? null : n === 'No rain' ? n : n + ' rain'; };
  // the radar's own precipitation type (NOAA MRMS PrecipFlag, NSSL flag table): 3 snow, 7 hail; 1, 6, 10, 91 and 96 are rain;
  // 0 none; -3 no radar coverage (radar not used). Any other code names no type, so the rate is called precipitation.
  const RAIN = [1, 6, 10, 91, 96];
  const rtype = (x) => { if (x.rate < 0.005 || x.flag === 0) return x.flag === 3 ? 'No precipitation' : 'No rain';
    if (x.flag === 3) return 'Snow'; if (x.flag === 7) return 'Rain with hail'; if (RAIN.includes(x.flag)) return word(x.rate);
    return rainIntensity(x.rate) + ' precipitation'; };
  if (r && r.radar && r.radar.flag !== -3) return { lead: 'radar', head: rtype(r.radar), src: rainSrc(w, r.radar) };
  return { lead: 'forecast', head: '', src: rainSrc(w, null) };
}
const rainSummaryText = (w) => rainParts(w, false).join(' · ');
// Redraw the sheet only when what the paddler reads changes (the rain word or its source), so a chart the paddler is
// touching is not reset every 2 minutes; the times in the source line are updated in place.
function rainNowKey(p, w) { const r = rainNow(p, w); return r ? [r.lead, r.head].join(':') : ''; }
function patchRainNow(p, w) {
  const el = document.querySelector('#ch-rain') && document.querySelector('#ch-rain').closest('section').querySelector('.nowsrc');
  const r = el && rainNow(p, w);
  if (r && el.innerHTML !== r.src) el.innerHTML = r.src;
}
function rainSummary(w, withHour = true) { return sumHTML(rainParts(w, withHour)); }
function rainParts(w, withHour = true) {
  const g = w.g, ah = aheadHrs(), out = [];
  const pp = S.day === 0 && withHour ? valueAt(g.pop,nowHr()) : null;
  const q = S.day === 0 && withHour ? valueAt(g.qpf,nowHr()) : null;
  if (pp != null) out.push(q > 0.004 ? `${rainIntensity(q)} rain this hour, ${Math.round(pp)}% chance, about ${q.toFixed(2)} in` : `${Math.round(pp)}% chance of rain`);
  else if (q > 0.004) out.push(`${rainIntensity(q)} rain this hour, about ${q.toFixed(2)} in`);
  if (!ah.length) return out;
  const pops = ah.map((h) => valueAt(g.pop, h)).filter((v) => v != null);
  // Missing amounts stay missing (review finding, Dec 19): a total only when NWS gives an amount for every hour ahead;
  // otherwise the known part is "at least", and with no amounts at all, "amount not available". Never 0.00 for missing.
  const qs = ah.map((h) => valueAt(g.qpf, h)), known = qs.filter((v) => v != null), sum = known.reduce((a, v) => a + v, 0);
  const amt = !known.length ? 'amount not available' : known.length < qs.length ? `at least ${sum.toFixed(2)} in (amount not given for ${qs.length - known.length} h)` : `${sum.toFixed(2)} in`;
  const rainMentioned = ah.some(h => /rain|shower|drizzle|thunder/i.test(textAt(w,h)?.text || ''));
  const wet = ah.filter((h) => (valueAt(g.qpf, h) ?? 0) > 0.004 || (valueAt(g.pop, h) ?? 0) >= 30), peak = pops.length ? Math.round(Math.max(...pops)) : null;
  const prefix = S.day > 0 ? esc(weekday(dayStart())) + ' · ' : '';
  let phrase;
  if (!pops.length && !known.length) phrase = 'rain forecast unavailable';
  else if (peak === 0 && pops.length === ah.length && known.length === ah.length && !sum)
    phrase = rainMentioned ? 'no measurable rain in the hourly forecast' : S.day > 0 ? 'no rain expected' : 'no rain expected through midnight';
  else {
    const chance = peak == null ? 'chance unavailable' : `up to ${peak}% chance of rain`;
    phrase = (wet.length ? 'rain possible ' + rainWindows(wet) + ', ' + chance.replace(' of rain','') : chance)
      + ', ' + amt + (known.length ? (S.day ? ' for the day' : ' through midnight') : '');
  }
  if (pp === 0 && !(q > 0) && phrase.startsWith('no rain expected')) out.length = 0;
  out.push(prefix + (!out.length && !prefix ? phrase[0].toUpperCase()+phrase.slice(1) : phrase));
  return out;
}
// Day or night icon from this place's own sunrise and sunset, not NWS's fixed 6 AM to 6 PM split (decision, Dec 19)
const isDayAt = (h) => { const p = loc(), su = sunTimes(Math.floor(h / 864e5) * 864e5 + 17 * HOUR, p.lat, p.lon); return h + HOUR / 2 >= su.rise && h + HOUR / 2 < su.set; };
// Air temperature for an hour: the NWS forecast, or for today's early hours that the forecast no longer carries, the
// temperature measured at the nearest NWS station (decision, Dec 19: the day's high and low cover the whole day)
const tempAt = (g, h) => valueAt(g.temp, h) ?? (S.day === 0 ? (airTempFor(loc())?.rows?.find((r) => r.t === h) || {}).f ?? null : null);
/** Whether there is a temperature for the whole day, with no gap over 2 hours. NWS's forecast drops today's early hours; with no station near enough to fill
 *  them, the highest and lowest of what is left are not the day's high and low, so neither is given. */
const dayCovered = (g, hrs) => { let gap = 0; return hrs.every((h) => (gap = tempAt(g, h) == null ? gap + 1 : 0) <= 2); };
const dayHrs = () => { const a = dayStart(), b = dayStart(S.day + 1), out = []; for (let t = a; t < b; t += HOUR) out.push(t); return out; };
const textAt = (w, t) => (w.text || []).filter((x) => x.t <= t).pop() || null;
// Hourly table: today starts one hour before now (decision, Dec 17)
function acrossHTML(w) {
  const g = w.g, hrs = [...dayHrs(), dayStart(S.day + 1)].filter((h) => S.day > 0 || h >= Math.floor(Date.now() / HOUR) * HOUR - HOUR), nowH = Math.floor(Date.now() / HOUR) * HOUR;
  const c = (h) => (h === nowH ? ' class="nowc"' : '');
  const f = (m, h, fn) => { const v = valueAt(m, h); return v == null ? '<span aria-label="no value">–</span>' : fn(v); };
  // stronger rules between the Weather, Wind and Precipitation groups, no headings (decision, Dec 19)
  const row = (label, fn, aria, grp) => `<tr${grp ? ' class="grp"' : ''}><th scope="row"${aria ? ` aria-label="${aria}"` : ''}>${label}</th>${hrs.map((h) => `<td${c(h)}>${fn(h)}</td>`).join('')}</tr>`;
  const z = (v, txt) => (v === 0 ? `<span class="zero">${txt}</span>` : txt); // zeros quieter, still readable
  return `<div class="across" tabindex="0" aria-label="Hourly forecast table, scroll sideways"><table><thead><tr><th>Time</th>${hrs.map((h) => `<th${c(h)}>${h === nowH ? 'Now<br>' : ''}${hourLabel(h)}</th>`).join('')}</tr></thead><tbody>
    ${row('Weather', (h) => { const x = textAt(w, h); return svgSm(wxIcon(x?.text, isDayAt(h)), 20); })}
    ${row('Air temp (°F)', (h) => f(g.temp, h, (v) => Math.round(v) + '°'))}
    ${row('Feels like (°F)', (h) => f(g.feels, h, (v) => Math.round(v) + '°'), 'Feels like, degrees Fahrenheit')}
    ${row('Wind', (h) => f(g.dir, h, (v) => `<span class="wdir"><svg viewBox="0 0 24 24" style="transform:rotate(${(v + 180) % 360}deg)" aria-hidden="true"><path d="M12 20V5M6 11l6-6 6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>${card(v)}</span>`), 'Wind from, compass point, with arrow showing where it blows', true)}
    ${row('Bearing (°)', (h) => f(g.dir, h, (v) => Math.round(v) + '°'), 'Wind from, degrees')}
    ${row(`Speed (${windU()})`, (h) => f(g.wind, h, (v) => Math.round(windV(v))))}
    ${row(`Gust (${windU()})`, (h) => f(g.gust, h, (v) => Math.round(windV(v))))}
    ${row('Rain chance', (h) => f(g.pop, h, (v) => z(Math.round(v), Math.round(v) + '%')), 'Chance of rain, percent', true)}
    ${row('Rain (in)', (h) => f(g.qpf, h, (v) => z(v, v > 0 && v < 0.00995 ? '<span aria-label="Less than 0.01 in">&lt;0.01</span>' : v > 0 ? v.toFixed(2) : '0')), 'Expected rain in the hour, inches, estimated from multi-hour totals')}
  </tbody></table></div>`;
}

// ---------------- Secondary row ----------------
/** Moon tile (decision, Dec 19): phase and the next full or new moon, when the month's
 *  biggest tides and strongest currents come. Calculated, no data source. */
function moonTile(t) {
  const m = moonPhase(t), nx = nextFullOrNew(t), soon = nx.t - t < 6.5 * 864e5;
  const when = `${nx.kind} ${soon ? esc(weekday(nx.t)) : esc(dateLabel(nx.t))} ${timeLabel(nx.t)}`;
  return `<div class="moon"><span class="lb">${moonIcon(m)}Moon</span><strong>${Math.round(m.illum * 100)}<small>%</small></strong><span class="s">${m.name}<br>${when}</span></div>`;
}
function secondaryHTML(p, w) {
  const t = S.t ?? (S.day === 0 ? Date.now() : dayStart() + 12 * HOUR), h = Math.floor(t / HOUR) * HOUR;
  const vis = w && !tidalOnly() ? valueAt(w.g.vis, h) : null;
  // Sunset tile: civil dusk under the sunset time, then sunrise (owner, Jan 1, 2027). Boat light rules start at sunset, so nothing here ties lights to dusk
  const sun = sunTimes(dayStart() + 12 * HOUR, p.lat, p.lon);
  const wa = waterTempFor(p), wt = wa && wa.f != null ? wa : null;
  return `<div class="sec">
    <div><span class="lb">${svgSm(I.eye, 15)}Visibility</span><strong>${vis != null ? (vis >= 10 ? Math.round(visV(10)) + '+' : visV(vis) < 1 ? visV(vis).toFixed(1) : Math.round(visV(vis))) + ` <small>${distU()}</small>` : '—'}</strong><span class="s">${vis != null ? 'NWS forecast' : tidalOnly() ? 'Forecast to 7 days' : w ? 'No forecast value' : 'Loading'}</span></div>
    <div><span class="lb">${svgSm(I.sunset, 15)}Sunset</span><strong>${timeLabel(sun.set).replace(/ ?([AP]M)/, ' <small>$1</small>')}</strong><span class="s">${sun.dusk > 0 ? `Civil dusk <span class="nw">${timeLabel(sun.dusk)}</span><br>` : ''}Sunrise <span class="nw">${timeLabel(sun.rise)}</span></span></div>
    ${moonTile(t)}
    <div><span class="lb">${svgSm(I.therm, 15)}Water temp</span><strong>${wt ? Math.round(wt.f) + '<small>°F</small>' : '—'}</strong><span class="s">${wt ? `NOAA ${esc(wt.name)}, ${timeLabel(wt.t)}` : wa === 'none' ? 'No station near' : wa === false ? 'No recent reading' : 'Loading'}</span></div></div>`;
}

// ---------------- Swell & Waves ----------------
// Decisions (Dec 16, Dec 19): Swell & Wave Energy follows the Figma frame (dark · Expanded · Weather), with real
// data only (no demo values): the NWS wave forecast for the place's own water cell, every 3 hours, and the latest
// measured ocean swell at the harbor entrance (NDBC buoy 44065) as context, never as the conditions at the place.
let swellSel = null;
const ARR = ['↑', '↗', '→', '↘', '↓', '↙', '←', '↖'];
const travel = (from) => ARR[Math.round((((from + 180) % 360) / 45)) % 8];
function swellRows(wv) {
  const d0 = dayStart(), rows = [];
  if (!wv || !wv.g) return { rows, unit: 'kJ' };
  const g = wv.g;
  for (let hr = 0; hr < 24; hr += 3) {
    // height, period and direction all describe the same combined sea (NWS waveHeight, wavePeriod, waveDirection); primary
    // swell and secondary-wave fields describe other wave systems and are never mixed in (review finding 4.2, Dec 19)
    const h = d0 + hr * HOUR, H = valueAt(g.waveH, h), T0 = valueAt(g.waveP, h), D = valueAt(g.waveD, h);
    const T = H != null && T0 > 0 ? T0 : null; // NWS gives a period even under 1 ft (short wind chop)
    rows.push({ h, H, T, D: H > 0 ? D : null, E: waveEnergyKJ(H, T) });
  }
  return { rows: rows.some((r) => r.H != null) ? rows : [], unit: 'kJ' };
}
/** Latest measured ocean swell at the harbor entrance (today only): "2.3 ft, 9 s from SE 139° · buoy 44065, 9:50 AM". */
function buoyLine() {
  const b = S.buoy; if (S.day !== 0 || !b || !nyWater(loc()) || Date.now() - b.t > 3 * HOUR) return '';
  const dir = b.from != null ? ` from ${card(b.from)} ${deg3(b.from)}` : '';
  const ek = waveEnergyKJ(b.hFt, b.dpd);
  return `<div class="swbuoy"><span class="sub">Ocean swell at the harbor entrance</span><span>${b.hFt.toFixed(1)} ft${b.dpd != null ? ', ' + Math.round(b.dpd) + ' s' : ''}${dir}${ek != null ? ', ' + Math.round(ek) + ' kJ' : ''} <span class="sub">· buoy 44065, ${timeLabel(b.t)}</span></span></div>`;
}

function swellSummary(rows) {
  const whole = rows.every((x) => x.H == null || Math.abs(x.H - Math.round(x.H)) < 0.02), ft = (v) => (whole ? (v < 0.5 ? 'under 1' : String(Math.round(v))) : v < 0.05 ? 'under 0.1' : v.toFixed(1)), now = Date.now(), out = [];
  const cur = S.day === 0 ? rows.filter((r) => r.h <= now).pop() : null;
  if (cur && cur.H != null) out.push(`${ft(cur.H)} ft${cur.T ? ', ' + Math.round(cur.T) + ' s' : ''}`);
  const later = rows.filter((r) => (S.day === 0 ? r.h > now : true) && r.H != null);
  if (later.length) {
    const hs = later.map((r) => r.H), lo = Math.min(...hs), hi = Math.max(...hs), ts = later.map((r) => r.T).filter(Boolean);
    const per = ts.length ? ', ' + spanText(Math.round(Math.min(...ts)), Math.round(Math.max(...ts))) + ' s' : '';
    const low = ft(lo), high = ft(hi);
    const range = low.startsWith('under') && low !== high ? low + ' to ' + high : spanText(low,high);
    const height = cur?.H == null ? null : Math.round(cur.H*10);
    const phrase = forecastLead(height, Math.round(lo*10), Math.round(hi*10), 'subsiding', 'building') + range + ' ft' + per;
    if (out[0] !== range + ' ft' + per) out.push(phrase);
  }
  return out.length ? `<p class="wline">${out.join('<span class="wsep"> · </span>')}</p>` : '';
}
const FULLDAY = { sun: 'Sunday', mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday' };
const periodLabel = (n) => { const x = String(n).trim(), k = x.slice(0, 3).toLowerCase(); if (/^rest of today$/i.test(x)) return 'Rest of today';
  const full = FULLDAY[k] && /^[A-Za-z]{3,9}( night)?$/i.test(x) ? FULLDAY[k] + (/night$/i.test(x) ? ' night' : '') : x; return full.charAt(0) + full.slice(1).toLowerCase(); };
/** For the model: the chosen interval split into ocean swell and local wind waves (the harbor has swell). */
function splitLine(wv, r) {
  if (!wv || wv.src !== 'om' || !r) return '';
  const g = wv.g, sh = valueAt(g.swellH, r.h), sp = valueAt(g.swellP, r.h), sd = valueAt(g.swellD, r.h), wh = valueAt(g.windH, r.h);
  if (sh == null && wh == null) return '';
  const f = (v) => (v < 0.05 ? '<0.1' : v.toFixed(1));
  const sw = sh != null ? `Swell ${f(sh)} ft${sp ? ` at ${Math.round(sp)} s` : ''}${sd != null ? ` from ${card(sd)}` : ''}${sh > 0 && sp ? `, ${Math.round(waveEnergyKJ(sh, sp)) || '<1'} kJ` : ''}` : '';
  return `<p class="note msplit">${hourLabel(r.h)} · ${[sw, wh != null ? `wind waves ${f(wh)} ft` : ''].filter(Boolean).join(' · ')}</p>`;
}
/** The NWS marine forecast for the place's zone, as a short line under the chart: the next two periods from the day in
 *  view, with the wave detail and its energy when NWS gives one (decision, Dec 19: chart first, forecast beside it). */
function marineLine(p, mz) {
  if (!mz || !mz.zone || !mz.fc) return '';
  const fc = mz.fc, issued = Date.parse(fc.updated), off = Math.round((localMidnight(issued) - dayStart(0)) / DAY);
  const late = S.day === 0 && parts(Date.now()).hour >= 18; // "Rest of today" is over in the evening, before NWS reissues
  const rows = (fc.periods || []).map((x) => ({ name: x.name, ...parseMarinePeriod(x.text), ...periodDay(x.name, issued) }))
    .map((r) => ({ ...r, day: r.day == null ? null : r.day + off })).filter((r) => r.day != null && r.day >= S.day && r.waves && !(late && r.day === 0 && !r.night));
  if (!rows.length) return '';
  const ocean = rows.some((r) => r.kind === 'Seas'), word = ocean ? 'seas' : 'waves';
  const e1 = (v) => (v < 0.05 ? '<0.1' : v < 10 ? v.toFixed(1) : String(Math.round(v)));
  const zoneName = /^ANZ338$/.test(mz.zone.id) ? 'New York Harbor' : mz.zone.name;
  const one = (r) => `<span>${esc(periodLabel(r.name))}: ${word} ${esc(r.waves)}${r.detail.length ? ', ' + esc(r.detail.map((d) => `${d.dir} ${d.ft} ft at ${d.s} s`).join(' and ')) : ''}${r.energy != null ? ', ' + e1(r.energy) + ' kJ' : ''}</span>`;
  return `<div class="swbuoy mline"><span class="sub">NWS marine forecast · ${esc(zoneName)}${ocean ? ' (open ocean)' : ''}, issued ${Number.isFinite(issued) ? timeLabel(issued) : ''}</span>${rows.slice(0, 2).map(one).join('')}</div>`;
}
// One forecast, the place's own (owner, Dec 31, in place of the Here and Outside the harbor tabs of Dec 19): the 3-hour chart, then the NWS marine forecast
// of the zone the place is in, then what buoy 44065 measures. Ocean swell out there is context, never shown as the conditions at the place.
let swellFor = null;
function swellHTML(p, wv, mz) {
  const key = p.id || p.lat + ',' + p.lon; if (swellFor !== key) { swellFor = key; swellSel = null; }
  const head = sectionHead('Swell & Waves', 'data-info="swell"'), tail = () => marineLine(p, mz) + buoyLine();
  if (tidalOnly()) return head + `<p class="note">NWS wave forecasts reach about 7 days; ${dateLabel(dayStart())} is not published yet.</p>`;
  if (wv === undefined) return head + `<p class="note">Loading the NWS wave forecast…</p>`;
  const { rows, unit } = swellRows(wv);
  if (!rows.length) return head + noneHTML('waves', whyNoWaves(p) || 'none') + tail();
  const T = viewT();
  let si = swellSel != null ? swellSel : Math.max(0, rows.findLastIndex((x) => x.h <= T)); // the interval that contains the time in view
  si = clamp(si, 0, rows.length - 1);
  // NWS publishes harbor waves in whole feet: no decimal unless the source has one (no false precision)
  // NWS grid waves are whole feet, so 0 means under half a foot: "<1 ft", never "0 ft" (report, Dec 19)
  const whole = rows.every((x) => x.H == null || Math.abs(x.H - Math.round(x.H)) < 0.02), hv = (v) => (whole ? (v < 0.5 ? '<1' : String(Math.round(v))) : v < 0.05 ? '<0.1' : v.toFixed(1));
  const hasDir = rows.some((x) => x.D != null); // NWS gives no wave direction for many harbor cells: hide the row rather than show dashes
  const r = rows[si], fH = (v) => (v == null ? '–' : hv(v) + ' ft'), fT = (v) => (v == null ? '–' : Math.round(v) + ' s');
  const e1 = (v) => (v < 0.05 ? '<0.1' : v < 10 ? v.toFixed(1) : String(Math.round(v))), fE = (v) => (v == null ? '–' : e1(v) + ' ' + unit);
  // Darker once the 3 hours have passed, lighter for now and later (owner, Jan 1, 2027): by the real time, never the time chosen, so only today has a
  // past. One blue for every past wave and line: 4.4 to 1 on the card and 3.3 to 1 on the green of a chosen column (WCAG 1.4.11 asks 3 to 1).
  const past = (x) => x.h + 3 * HOUR <= Date.now(), blue = (x) => (past(x) ? '#429bbd' : '#79d1ff');
  // Whole day in 3-hour intervals, scrolling sideways; the height scale and row labels stay put (decision, Dec 17)
  const cw = 72, W = rows.length * cw, Hh = 200, base = 168, top = 44, AX = 63;
  // Fixed 0-10 ft scale so the same height always looks the same; extends in 5 ft steps for bigger swells (decision, Dec 17)
  const hmax = Math.max(0, ...rows.map((x) => x.H || 0));
  const ymax = hmax <= 10 ? 10 : Math.ceil(hmax / 5) * 5, ystep = ymax <= 10 ? 2 : 5;
  const yv = (v) => base - (v / ymax) * (base - top);
  let axis = `<svg class="swaxis" viewBox="0 0 ${AX} ${Hh}" aria-hidden="true">`;
  for (let v = 0; v <= ymax; v += ystep) axis += `<text x="27" y="${yv(v) + 4}" class="ax">${v}</text>`;
  axis += `<text x="27" y="${top - 18}" class="ax">ft</text></svg>`;
  let svg = `<svg class="swchart" viewBox="0 0 ${W} ${Hh}" style="width:${W}px" role="img" aria-label="Wave height every 3 hours"><defs><linearGradient id="swg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#79D1FF" stop-opacity=".55"/><stop offset="1" stop-color="#79D1FF" stop-opacity=".08"/></linearGradient><linearGradient id="swp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#429BBD" stop-opacity=".4"/><stop offset="1" stop-color="#429BBD" stop-opacity=".06"/></linearGradient></defs>`;
  svg += `<rect x="${si * cw + 2}" y="${top - 30}" width="${cw - 4}" height="${base - top + 30}" rx="6" fill="#244739"/>`;
  for (let v = 0; v <= ymax; v += ystep) svg += `<line x1="0" x2="${W}" y1="${yv(v)}" y2="${yv(v)}" stroke="#365364" stroke-dasharray="3 4"/>`;
  rows.forEach((x, k) => {
    const cx = k * cw + cw / 2, hw = cw / 2 - 3;
    if (x.H != null) {
      const yt = yv(x.H);
      svg += `<path d="M${cx - hw},${base} C${cx - hw * 0.45},${base} ${cx - hw * 0.55},${yt} ${cx},${yt} C${cx + hw * 0.55},${yt} ${cx + hw * 0.45},${base} ${cx + hw},${base} Z" fill="url(#${past(x) ? 'swp' : 'swg'})" stroke="${blue(x)}" stroke-width="2"/>`;
      if (k !== si) svg += `<text x="${cx}" y="${yt - 8}" text-anchor="middle" class="sv">${hv(x.H)}</text>`;
    }
    svg += `<text x="${cx}" y="${base + 20}" text-anchor="middle" class="ax">${hourLabel(x.h)}</text>`;
  });
  if (r.H != null) { const cx = si * cw + cw / 2, yt = yv(r.H), bx = clamp(cx - 34, 1, W - 69);
    svg += `<line x1="${cx}" x2="${cx}" y1="${top - 4}" y2="${base}" stroke="#F3F7F8" stroke-width="1.5"/><circle cx="${cx}" cy="${yt}" r="5" fill="#B8F35D" stroke="#0B2230" stroke-width="1.5"/>`;
    svg += `<rect x="${bx}" y="0" width="68" height="${top - 6}" rx="5" fill="#E7F6F8"/><text x="${bx + 34}" y="13" text-anchor="middle" class="tt1">${hourLabel(r.h)}</text><text x="${bx + 34}" y="30" text-anchor="middle" class="tt2">${hv(r.H)} ft</text>`; }
  svg += '</svg>';
  const cols = (f, cls = '') => rows.map((x, k) => `<td class="${k === si ? 'sel' : ''} ${cls}">${f(x, k)}</td>`).join('');
  // whose water it is, how far and which way: one line, and the distance and direction never part (owner, Dec 31)
  const off = wv.at && !wv.at.here && wv.at.dist != null ? `, ${wv.src === 'om' ? 'sea cell ' : ''}${wv.at.dist.toFixed(1)}&nbsp;nmi&nbsp;${card(wv.at.dir)}` : '';
  const where = wv.src === 'om' ? ` · Open-Meteo wave model${off}` : off ? ` · ${esc(wv.at.name)}${off}` : '';
  return head + `<div class="swsub">${S.day === 0 ? 'Today' : esc(dateLabel(dayStart()))}${where}</div>
    <div class="swm"><div><span>Height</span><strong>${fH(r.H)}</strong></div><div><span>Period</span><strong>${fT(r.T)}</strong></div>
      ${hasDir ? `<div><span>From</span><strong>${r.D != null ? `${travel(r.D)} ${card(r.D)}` : '–'}</strong>${r.D != null ? `<span>${deg3(r.D)}</span>` : ''}</div>` : ''}<div><span>Energy</span><strong>${fE(r.E)}</strong></div></div>
    <div class="swgrid"><div class="swfix">${axis}<table class="swt swth"><tbody><tr><th scope="row">Time</th></tr><tr><th scope="row">Height</th></tr>${hasDir ? '<tr class="two"><th scope="row">From</th></tr>' : ''}<tr><th scope="row">Period</th></tr><tr><th scope="row">Energy</th></tr></tbody></table></div>
    <div class="swscroll" tabindex="0" aria-label="Swell by 3-hour interval, scroll sideways"><div style="width:${W}px">
    <div class="swwrap">${svg}<div class="swhit">${rows.map((x, k) => `<button data-swi="${k}" aria-pressed="${k === si}" aria-label="${hourLabel(x.h)}: ${fH(x.H)}, ${fT(x.T)}"></button>`).join('')}</div></div>
    <table class="swt swtd" style="width:${W}px"><tbody>
      <tr>${cols((x) => hourLabel(x.h))}</tr>
      <tr>${cols((x) => fH(x.H))}</tr>
      ${hasDir ? `<tr class="two">${cols((x) => (x.D != null ? `${travel(x.D)} ${card(x.D)}<br>${deg3(x.D)}` : '–'))}</tr>` : ''}
      <tr>${cols((x) => fT(x.T))}</tr>
      <tr>${cols((x) => `${fE(x.E)}<i class="eb" style="background:${x.E == null ? 'transparent' : blue(x)}"></i>`)}</tr>
    </tbody></table></div></div></div>${swellSummary(rows)}${splitLine(wv, r)}${tail()}`;
}
/** Scroll cue (decision, Dec 19): a soft fade on the right edge while more columns sit off screen; none at the end. */
export function placeScrollCues() {
  for (const el of document.querySelectorAll('#exp .hstrip, #exp .across, #exp .swscroll')) {
    const upd = () => el.classList.toggle('more', el.scrollLeft + el.clientWidth < el.scrollWidth - 4);
    upd(); el.addEventListener('scroll', upd, { passive: true });
  }
}
/** Keep the swell strip where the paddler left it across re-renders; on first view, show the interval nearest now. */
let swellScroll = null;
export function placeSwellScroll() {
  const sc = document.querySelector('#g-swell .swscroll'); if (!sc) return;
  if (swellScroll == null) { const sel = sc.querySelector('td.sel'); if (sel) sc.scrollLeft = Math.max(0, sel.offsetLeft - sc.clientWidth / 2 + sel.offsetWidth / 2); }
  else sc.scrollLeft = swellScroll;
  sc.onscroll = () => { swellScroll = sc.scrollLeft; };
}
// ---------------- Marine activity ----------------
// Decision (Dec 15): placeholder numbers demonstrate the card where no live source is connected yet.
// Labeled Sample on screen (decision, Dec 19: no accurate live vessel source without an AIS relay). Active notices stay live (NWS).
// Explained in the info popover and in docs/explore-v14.md.
// Sample values and categories from the Marine Activity spec (Dec 19): ferries are a subset of vessels reported.
const MARINE_SAMPLE = { total: 18, ferries: 6, types: [['Ferries', 6], ['Tugs and towing vessels', 4], ['Cargo vessels', 3], ['Pleasure craft', 3], ['Other known vessels', 1], ['Unclassified', 1]] };
function marineHTML(p) {
  const n = noticesNearby(p); // the same notices the Marine notices view lists for this place
  const nState = n == null ? ['…', 'Notices nearby: loading'] : n === false ? ['—', 'Notices nearby: some could not be loaded'] : n === 'unknown' ? ['—', 'Notices nearby: not known for this water'] : [String(n), `Notices nearby: ${n}`];
  return `${sectionHead('Marine Activity', 'id="m-info"')}
    <div class="mctx"><b>${esc(p.kind === 'place' && p.sub ? p.sub.split(' · ')[0] : p.name)}</b><span>Last 15 minutes</span></div>
    <div class="counts"><div><strong>${MARINE_SAMPLE.total}</strong><span>Vessels reported</span><span class="badge smp">Sample</span></div><div><strong>${MARINE_SAMPLE.ferries}</strong><span>Ferries</span><span class="badge smp">Sample</span></div>
      <button id="m-notices" aria-label="${nState[1]}. Open marine notices"><strong>${nState[0]}</strong><span>Notices nearby</span>${I.arrow}</button></div>
    <button class="linkrow" id="m-toggle" aria-expanded="false" aria-controls="m-types" style="border-top:0;padding:8px 0;min-height:44px"><span>View details</span>${svgSm(I.down, 16)}</button>
    <div id="m-types" hidden><table class="wtable mtypes" aria-label="Vessel types, sample numbers"><thead><tr><th scope="col" style="text-align:left">Vessel type</th><th scope="col" style="text-align:right">Reported</th></tr></thead><tbody>${MARINE_SAMPLE.types.map(([n, v]) => `<tr><td style="text-align:left">${n}</td><td style="text-align:right;font-weight:600">${v}</td></tr>`).join('')}<tr class="tot"><td style="text-align:left">Total</td><td style="text-align:right;font-weight:700">${MARINE_SAMPLE.types.reduce((a, [, v]) => a + v, 0)}</td></tr></tbody></table></div>
    <p class="note">Based on available AIS reports. Not all vessels are represented.</p>
    <p class="note"><span class="badge smp">Sample</span> Vessel numbers are sample values for testing, not live traffic, so no update time is shown. Notices are from NWS and the US Coast Guard.</p>`;
}

// ---------------- Nearby & sources ----------------
// The four nearest places, nearest first, each with its kind and nothing else: the name says where it is. No distance
// (owner, Dec 29): paddling is not a straight line, and distance belongs to Route and Trip.
/** The four nearest places within 10 miles, nearest first; farther ones are not nearby, so with none that close it says so (owner, Dec 30). */
const NEARBY_MI = 10;
function nearbyHTML(p) {
  const near = PLACES.map((x) => ({ x, d: miles(nm(p, x)) })).filter((o) => o.x.id !== p.id && o.d <= NEARBY_MI).sort((a, b) => a.d - b.d).slice(0, 4);
  return `<div class="ghead near"><h2>Nearby launches & landings</h2></div>${near.map(({ x }) => `<button class="linkrow" data-place="${x.id}"><span><strong>${esc(x.name)}</strong><span class="sub">${placeTypeName(x)}</span></span>${svgSm(I.chev, 18)}</button>`).join('') || `<p>None listed within ${NEARBY_MI} miles yet.</p>`}`;
}
function sourcesHTML(p, st, nt, w, wv) {
  const li = [], sl = stationLines(p, st, nt);
  li.push(`<b>Current station:</b> ${sl.curSrc}`, `<b>Tide station:</b> ${sl.tideSrc}`);
  if (st) li.push(`Current: NOAA CO-OPS current predictions, ${esc(st.name)} (${st.id}), ${st.depth != null && (st.dt === 'B' || st.dt === 'S') ? `prediction depth ${Math.round(st.depth)} ft below ${st.dt === 'S' ? 'surface' : 'chart datum'}` : 'depth unavailable'}. ${st.type === 'H' ? 'Six-minute harmonic predictions.' : 'NOAA six-minute predictions where offered; otherwise modeled between published Slack and Max times by the method of NOAA Tidal Current Tables, Table 3.'}${ebbIsOurs(S.cev[st.id]) ? ' NOAA gives no Ebb direction here: the speed is NOAA\'s, and the direction is My Water Trails\' own, the reverse of NOAA\'s Flood.' : ''}`);
  if (S.model && nyWater(p)) li.push(`NOAA harbor model: NYOFS surface currents, about 300 × 392 m cells at 4.5 m depth, run issued ${esc(String(S.model.meta.issue).slice(0, 16).replace('T', ' '))} UTC.`);
  if (nt) li.push(`Tide Height: NOAA CO-OPS predictions, ${esc(nt.s.name)} (${nt.s.id}), MLLW.`);
  if (w) li.push(`Wind, weather, rain, visibility: NWS forecast grid ${esc(w.g.cell)}, updated ${timeLabel(Date.parse(w.g.updated))}.`);
  const ny = nyWater(p), wt = waterTempFor(p), at = airTempFor(p), o = windFor(p);
  if (w && at && at.rows && S.day === 0) li.push(`Today's high and low: hours before the NWS forecast begins use air temperature measured at NWS ${esc(at.name)} (${at.id}), ${at.dist.toFixed(1)} nmi away. Feels like is the NWS apparent temperature.`);
  if (w) li.push('Rain amounts: NWS forecasts rain for periods of several hours (often 6). Hourly amounts here are the period total shared evenly across its hours, so they are estimates; the day total adds them up. A dash means NWS gave no amount, which is not the same as no rain.');
  if (o && o.rows) {
    const who = o.kind === 'nws' ? `NWS ${o.name} (${o.id})` : `NOAA ${o.name}`, far = `, ${o.dist.toFixed(1)} nmi from ${esc(p.spot || p.name)}`;
    li.push(`Wind before now (today): measured at ${esc(who)}${far}${o.latest ? ', last reading ' + timeLabel(o.latest.t) : ''}. Hourly averages; gusts are the strongest in each hour.${o.notReporting && o.notReporting.length ? ` Not reporting wind now: ${esc(o.notReporting.join(', '))}.` : ''}`);
    li.push(`Hours or gusts the station did not measure use the NWS forecast for that hour. ${o.kind === 'nws' ? 'NWS reports a gust only when the wind varies 10 kt or more between peaks and lulls.' : ''}`.trim());
  }
  const mz = marineHere(p);
  if (mz && mz.zone) li.push(`Waves here: NWS Coastal Waters Forecast for ${esc(mz.zone.name)} (${esc(mz.zone.id)}), issued ${timeLabel(Date.parse(mz.fc.updated))}, written by the NWS office in Upton, NY. One range covers the whole zone. Period and energy come from the forecast's wave detail when it gives one.`);
  else if (mz && !mz.zone) li.push(`Waves here: no NWS marine zone covers the water at ${esc(p.name)}.`);
  const wh = wavesFor(p);
  if (wh && wh.src === 'om') li.push(`Waves here (chart): Open-Meteo Marine API, best-match wave models (NOAA GFS-Wave, DWD, ECMWF and others), the nearest sea cell (${wh.at.lat.toFixed(3)}, ${wh.at.lon.toFixed(3)}), ${wh.at.dist.toFixed(1)} nmi ${card(wh.at.dir)}. Model values on a grid of several kilometres, so narrow waterways and sheltered shore are not resolved. Swell and wind waves are shown separately. Weather data by Open-Meteo.com (CC BY 4.0), free for non-commercial use.`);
  if (S.buoy && ny) li.push(`Ocean swell at the harbor entrance: measured at NDBC buoy 44065 (New York Harbor Entrance, 15 nmi SE of Breezy Point)${hasPlace() ? `, ${nm(S.ref, { lat: S.buoy.lat, lon: S.buoy.lon }).toFixed(0)} nmi from ${esc(spotName(S.ref))}` : ''}, last reading ${timeLabel(S.buoy.t)}. Period is the dominant period. Ocean swell does not reach sheltered harbor waters in the same way. Wave Energy (kJ) is 1.962 × height² (m) × period² (s), height being the significant wave height; it is a deep-water figure.`);
  if (wt && wt.f != null) li.push(`Water temperature: NOAA ${esc(wt.name)} (${wt.id}), measured ${timeLabel(wt.t)}.`);
  li.push('Slack, maximum Flood and maximum Ebb come from the NOAA current station; High and Low from the NOAA tide station, MLLW. Slack is never inferred from High or Low.');
  li.push("Between stations, arrows show the NOAA harbor model. At stations where NOAA publishes only Slack and Max, the speed in between is modeled by the method in NOAA's Tidal Current Tables.");
  if (w) li.push('Wind is named by the direction it comes from. Rain (in) is the NWS amount per forecast period, spread evenly by hour; a dash means no forecast value, not zero.');
  li.push('Satellite photos: USDA, USGS The National Map; in New York State when zoomed in, NYS ITS Geospatial Services.');
  li.push('Sunset, civil dusk and sunrise: calculated from the sun position.');
  li.push('Moon: calculated (Meeus, Astronomical Algorithms), about a minute from the U.S. Naval Observatory. Full and new moon bring the month\'s largest tides and strongest currents (spring tides), most of all when the moon is also closest to Earth.');
  li.push('Satellite, zoomed out and over open water: one photo from September 3, 2024. Contains modified Copernicus Sentinel data 2024.');
  return `<details class="srcacc" id="srcacc"><summary><h2>Data, Sources &amp; Glossary</h2><svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></summary>
    ${glossaryHTML(`<h3 class="acch">Sources</h3><ul class="srclist">${li.map((x) => `<li>${x}</li>`).join('')}</ul>`)}</details><p class="note">Testing prototype. Conditions inform your decision; they do not say whether a trip is safe. Not for navigation.</p>`;
}
/** The map key and the glossary, with the sources of one place between them where there is a place. */
export function glossaryHTML(sources = '') {
  // Data, Sources & Glossary (decision, Dec 19): map key, sources and terms in one place; collapsed by default and
  // the safety line stays visible (decision, Dec 17). The map key moved here from the Layers panel.
  const place = (k, n) => `<span><span class="pmk place ${k}"><i></i></span>${n}</span>`;
  const key = `<div class="key" aria-label="Map key"><span>${arrowG}Flood</span><span class="kdown">${arrowG}Ebb</span><span>${slackBar}Slack</span><span class="ksmall">${arrowG}Zoom in for its speed</span><span>${SPATIAL_ICON}Spatial currents</span><span><span class="pmk data">${DATA_ICON}</span>Data station</span><span>${tideSquare}Tide station</span>${place('launch', 'Launch & Landing')}${place('landing', 'Shore Stop')}</div>`;
  const G = [
    ['Flood', 'Current flowing in from the sea, up the harbor and rivers.'], ['Ebb', 'Current flowing out toward the sea.'],
    ['Slack', 'The turn between Flood and Ebb, when the current is weakest. Slack before Flood and Slack before Ebb name which way it turns next.'],
    ['Max Flood, Max Ebb', 'The strongest predicted flow of each flood and each ebb. Today the Current line shows the next of each still to come, from tomorrow when today has none left; other days show the day\'s strongest.'],
    ['Spring tide', 'The larger tides and stronger currents around each full and new moon. Not about the season.'],
    ['Civil dusk', 'Sun 6° below the horizon. Boat lights required by USCG from sunset.'],
    ['Moon %', 'How much of the moon is lit. Waxing grows toward full; waning shrinks toward new.'],
    ['Tide Height', 'Water level above MLLW, the average of the lower low tides. High and Low are the turning points.'],
    ['Predicted', 'Calculated by NOAA from the tide cycle at a station. Wind and river flow can change the day itself.'],
    ['Forecast', 'An NWS or NOAA model estimate for an area, updated through the day.'],
    ['Measured', 'Observed at a station at the time shown.'], ['Modeled speed', "A current speed between NOAA's published Slack and Max times, worked out by the method in NOAA's Tidal Current Tables."], ['NOAA harbor model', 'NOAA\'s computer model of the harbor\'s currents. It draws the arrows between stations.'],
    ['Estimate', 'Filled in from a forecast or a model, not measured or predicted directly.'],
    ['Area reading', 'Conditions for a point you tapped on the water, from the nearest sources, each named.'],
    ['Wind from', 'Wind is named by the direction it comes from. G15 means gusts to 15 kt, a short burst above the steady wind.'],
    ['Significant wave height', 'The average of the highest third of waves. Some waves are taller.'],
    ['Period', 'Seconds between wave crests. Longer periods carry more energy.'],
    ['Wave Energy (kJ)', 'The energy in one wavelength per metre of wave crest. It grows with height squared and period squared, so a long-period swell carries far more energy than a short chop of the same height.'],
    ['Warning, Watch, Advisory, Statement', 'NWS alert types. A Warning is the most serious, a Statement is information.'],
  ];
  return `<h3 class="acch">Map key</h3>${key}
    ${sources}
    <h3 class="acch">Glossary</h3><dl class="gloss">${G.map(([t, d]) => `<dt>${esc(t)}</dt><dd>${esc(d)}</dd>`).join('')}</dl>`;
}

// ---------------- charts ----------------
const shortTime = (t) => timeLabel(t).replace(/\s?AM$/i, 'a').replace(/\s?PM$/i, 'p');
// current event dot: time at the dot, speed on the other side; Slack shows time only
const evDot = (e) => ({ t: e.t, v: e.v, color: e.ty === 'slack' ? 'var(--slack)' : e.ty === 'ebb' ? 'var(--ebb)' : 'var(--line)', up: e.ty === 'flood', time: shortTime(e.t), val: e.ty === 'slack' ? '' : Math.abs(e.v).toFixed(1), label: `${timeLabel(e.t)} ${e.ty}` });
// Current summary (decision, Dec 28): today, the next Max Flood and the next Max Ebb still to come, in the order they happen,
// reaching into tomorrow when today has none left ("tomorrow" added); other days, the day's strongest of each.
// NOAA names every flood's and ebb's maximum a max flood or max ebb.
const peakSummary = (ev, now, all, d1) => {
  const strongest = (ty) => ev.filter((e) => e.ty === ty).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))[0];
  const pool = all || ev;
  const next = (ty) => pool.filter((e) => e.ty === ty && e.t >= now).sort((a, b) => a.t - b.t)[0];
  let fl, eb;
  if (now != null) { fl = next('flood'); eb = next('ebb'); if (!fl && !eb) { fl = strongest('flood'); eb = strongest('ebb'); } }
  else { fl = strongest('flood'); eb = strongest('ebb'); }
  const when = (e) => timeLabel(e.t) + (now != null && d1 != null && e.t >= d1 ? ' tomorrow' : '');
  const parts = [fl && { t: fl.t, s: `Max Flood ${Math.abs(fl.v).toFixed(1)} kt at ${when(fl)}` }, eb && { t: eb.t, s: `Max Ebb ${Math.abs(eb.v).toFixed(1)} kt at ${when(eb)}` }].filter(Boolean).sort((a, b) => a.t - b.t);
  return parts.length ? `<strong class="oneline">${parts.map((p) => `<span class="nw">${p.s}</span>`).join(' · ')}</strong>` : ''; };
// Today's charts and the Next slack line follow the clock between rebuilds (patchTidalNow, about every 30 s), so a
// Max Flood, slack or Now line that has passed is never shown as still to come. A rebuild happens about hourly.
let liveCharts = [], allCharts = [], slackPaint = null, lastLive = 0, lastSelT = null, tipOpen = false;
const liveNow = () => (S.day === 0 ? Date.now() : null);
const liveChart = (host, o) => { const c = timeChart(host, o); allCharts.push(c); if (o.nowT) liveCharts.push(c); return c; };
/** Said under the chart while the speed shown is one NOAA doesn't publish: most stations have only Slack and Max, and the speed between them is worked out by
 *  the method in NOAA's Tidal Current Tables (owner, Dec 30: "Build with modeled"). Not NOAA's harbor model, which draws the arrows between stations. */
function modeledLine() {
  const el = $('#cur-modeled'); if (!el) return;
  const T = viewT(), c = currentReading(T).primary, on = c && c.source === 'table3' && c.src?.kind !== 'model';
  const h = !on ? '' : `<div class="curmod"><span>${S.t == null && S.day === 0 ? 'Now' : timeLabel(T)} ${c.kt.toFixed(1)} kt · modeled between NOAA's times</span><button class="iconbtn" id="cur-tip-b" aria-label="About modeled speed" aria-expanded="${tipOpen}" aria-controls="cur-tip">${I.info}</button></div>
    <div class="curtip" id="cur-tip"${tipOpen ? '' : ' hidden'}><b>Modeled speed</b><p>NOAA publishes only Slack, Max Flood and Max Ebb here. The speed in between follows the method in NOAA's Tidal Current Tables, so it can differ from the water you find.</p></div>`;
  if (el.dataset.h !== h) { const had = document.activeElement?.id === 'cur-tip-b'; el.dataset.h = h; el.innerHTML = h; if (had) $('#cur-tip-b')?.focus({ focusVisible: false }); }
}
function patchTidalNow() {
  // a time chosen on the slider changes what "next" means for the Tide Height line (decision, Dec 28): update at once
  if (S.t !== lastSelT) { lastSelT = S.t; for (const c of allCharts) { try { c.refresh(); } catch (e) { console.error('[MWT] refresh', e); } } }
  if (S.day !== 0 || Date.now() - lastLive < 25e3) return; lastLive = Date.now();
  for (const c of liveCharts) { try { c.setNow(Date.now()); } catch (e) { console.error('[MWT] now', e); } }
  if (slackPaint) slackPaint(); modeledLine();
}
/** Tide Height line (decision, Dec 28): the next two highs or lows after the chosen time, or after now today, or from
 *  the start of another day; they may fall on the following day, which is then named ("Low 2:10 AM Tue"). */
function tideNext(hilo, d0, d1) {
  const ref = S.t ?? (S.day === 0 ? Date.now() : d0);
  const two = hilo.filter((e) => e.t >= ref).sort((a, b) => a.t - b.t).slice(0, 2);
  return two.length ? `<strong class="oneline">${two.map((e) => `<span class="nw">${e.type === 'H' ? 'High' : 'Low'} ${ft1(e.v)} ft ${timeLabel(e.t)}${e.t >= d1 || e.t < d0 ? ' ' + weekday(e.t) : ''}</span>`).join(' · ')}</strong>` : '';
}

function mountCharts(p, st, nt, w, wv, d0, d1) {
  placeSwellScroll(); placeScrollCues();
  const now = S.day === 0 ? Date.now() : null, d2 = dayStart(S.day + 2); // d2: tomorrow's real midnight-to-midnight end
  liveCharts = []; allCharts = []; slackPaint = null; lastSelT = S.t;
  // current
  const cc = $('#p-current .ch');
  if (cc && noaaState('c', st) !== 'here') cc.innerHTML = notHere('current', noaaState('c', st), st);
  if (cc && st) {
    const pr = pred(st);
    if (pr && st.type === 'H' && pr.series.some((e) => e.t >= d0 && e.t <= d1)) {
      const pts = pr.series.filter((e) => e.t >= d0 - 6 * 60e3 && e.t <= d1 + 6 * 60e3);
      const mx = Math.max(1, Math.ceil(Math.max(...pts.map((e) => Math.abs(e.v)))));
      liveChart(cc, { t0: d0, t1: d1, yMin: -mx, yMax: mx, yStep: mx > 2 ? 1 : 0.5, yFmt: (v) => Math.abs(v), unit: 'kt', height: 180, nowT: now,
        topLabel: ['FLOOD', 'var(--line)'], botLabel: ['EBB', 'var(--ebb)'],
        lines: [{ pts, color: 'var(--line)', color2: 'var(--ebb)', split0: true, fill: true }],
        eventTimes: true, dots: pr.events.filter((e) => e.t >= d0 && e.t < d1).map(evDot),
        aria: 'Current through the day. Use arrow keys to inspect by hour.', initial: null,
        summary: () => peakSummary(pr.events.filter((e) => e.t >= d0 && e.t < d1), liveNow(), pr.events.filter((e) => e.t >= d0 && e.t < d2), d1),
        readout: (t) => { const c = currentAt(st, pr, t); if (!c) return { a: '—' }; return { v: c.axis ?? (c.type === 'ebb' ? -c.kt : c.kt), a: c.type === 'slack' ? slackName(pr.events, c.event) : `${c.type ? (c.type === 'flood' ? 'Flood ' : 'Ebb ') : ''}${c.kt.toFixed(1)} kt`, b: c.dir != null ? `toward ${card(c.dir)} ${deg3(c.dir)}` : '' }; } });
    } else if (pr && pr.events.some(e => e.t >= d0 && e.t < d1)) {
      const ev = pr.events.filter((e) => e.t >= d0 && e.t < d1);
      const mx = Math.max(1, Math.ceil(Math.max(1, ...ev.map((e) => Math.abs(e.v)))));
      liveChart(cc, { t0: d0, t1: d1, yMin: -mx, yMax: mx, yStep: mx > 2 ? 1 : 0.5, yFmt: (v) => Math.abs(v), unit: 'kt', height: 150, nowT: now, topLabel: ['FLOOD', 'var(--line)'], botLabel: ['EBB', 'var(--ebb)'],
        eventTimes: true, dots: ev.map((e) => ({ ...evDot(e), r: 4 })),
        snap: 60e3, readout: (t) => { const e = ev.reduce((a, b) => (Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a), ev[0]); return e ? { v: e.v, a: e.ty === 'slack' ? slackName(ev, e) : `Max ${e.ty === 'flood' ? 'Flood' : 'Ebb'} ${Math.abs(e.v).toFixed(1)} kt`, b: 'published event ' + timeLabel(e.t) } : { a: '—' }; },
        summary: () => peakSummary(ev, liveNow(), pr.events.filter((e) => e.t >= d0 && e.t < d2), d1) });
    }
    slackPaint = () => { const ctx = $('#slack-ctx'); if (!ctx || !pr) return; const ref = S.day === 0 ? Date.now() : d0; const ns = pr.events.find((e) => e.ty === 'slack' && e.t > ref); ctx.innerHTML = ns ? `Next slack <button class="go" style="border:0;background:none;padding:0 2px;color:var(--label);text-decoration:underline;min-height:32px" data-event="${ns.t}">${timeLabel(ns.t)}${ns.t >= d1 ? ' ' + weekday(ns.t) : ''}</button>, ${(ns.t - ref) < HOUR ? Math.max(1, Math.round((ns.t - ref) / 6e4)) + ' min' : Math.round((ns.t - ref) / HOUR * 10) / 10 + ' hr'} from ${S.day === 0 ? 'now' : 'midnight'}. Tap to show it on the map.` : ''; }; slackPaint(); modeledLine();
  }
  // tide
  const tc = $('#p-tide .ch');
  const ts = noaaState('t', nt && nt.s);
  if (tc && ts !== 'here') tc.innerHTML = notHere('tide', ts, nt);
  if (tc && ts === 'here') {
    const tp = tidePred(nt.s.id);
    {
      const ser = tp.series.filter((e) => e.t >= d0 - 6 * 60e3 && e.t <= d1 + 6 * 60e3);
      const hl = tp.hilo.filter((e) => e.t >= d0 && e.t < d1);
      const pts = ser.length > 10 ? ser : (() => { const a = []; for (let t = d0; t <= d1; t += 15 * 60e3) { const v = tideAt(tp, t); if (v) a.push({ t, v: v.h }); } return a; })();
      const vals = [...pts.map((e) => e.v), ...hl.map((e) => e.v)], lo = Math.min(0, Math.floor(Math.min(...vals))), hi = Math.ceil(Math.max(...vals)) + 1;
      liveChart(tc, { t0: d0, t1: d1, yMin: lo, yMax: hi, yStep: hi - lo > 6 ? 2 : 1, unit: 'ft', height: 170, nowT: now, lines: [{ pts, color: 'var(--line)', fill: true }],
        eventTimes: true, dots: hl.map((e) => ({ t: e.t, v: e.v, color: 'var(--line)', up: e.type === 'H', time: shortTime(e.t), val: ft1(e.v), label: `${e.type === 'H' ? 'High' : 'Low'} ${ft1(e.v)} ft ${timeLabel(e.t)}` })), aria: 'Tide Height through the day',
        // the next two highs or lows, which may be tomorrow's; every one stays in the chart and the List
        summary: () => tideNext(tp.hilo, d0, d1),
        readout: (t) => { const v = tideAt(tp, t); return v ? { v: v.h, a: `${ft1(v.h)} ft`, b: v.rising ? 'rising' : 'falling' } : { a: '—' }; } });
    }
  }
  // Details charts show the whole selected day; on today the hours before NWS's forecast begins stay empty under the hatching
  // wind
  const wc = $('#ch-wind');
  if (wc && w) {
    const g = w.g, hrs = dayHrs();
    // Earlier hours of today: NWS does not forecast the past, so NOAA's observed wind (The Battery, else Robbins Reef) fills them
    const sp = windSplit(g, hrs, d0), firstF = Math.min(sp.cut, d1), obs = sp.obs;
    const obsAt = (t) => obs.find((o) => o.t === Math.floor(t / HOUR) * HOUR) || null, KT = 1.15078; // knots to mph (windV takes mph)
    const windAt = (t) => { if (t < firstF) { const o = obsAt(t); return o ? { v: windV(o.w), gu: windV(o.gu), dd: o.dir, est: o.estW, estG: o.estG } : null; }
      const v = valueAt(g.wind, t); return v == null ? null : { v: windV(v), gu: windV(valueAt(g.gust, t)), dd: valueAt(g.dir, t) }; };
    // Flowing curves: one point per NWS forecast period (runs of equal hourly values), so the curve passes through every
    // forecast value without the stepped look of hourly repeats (decision, Dec 17)
    const mids = (pts) => { const out = []; for (let i = 0; i < pts.length; ) { if (pts[i].v == null) { i++; continue; } let j = i; while (j + 1 < pts.length && pts[j + 1].v === pts[i].v) j++; out.push({ t: (pts[i].t + pts[j].t) / 2, v: pts[i].v }); i = j + 1; } return out; };
    const fh = hrs.filter((t) => t >= firstF);
    // One continuous line for the whole day (feedback, Dec 18: the chart broke at 12 PM and stopped before
    // midnight): observed hours, then the forecast periods; the line reaches the start and end of what it covers.
    const span = (key) => { const pts = fh.map((t) => ({ t, v: windV(valueAt(g[key], t)) })), m = mids(pts), real = pts.filter((x) => x.v != null);
      if (!m.length) return m;
      return [{ t: real[0].t, v: m[0].v }, ...m, { t: Math.min(d1, real[real.length - 1].t + HOUR), v: m[m.length - 1].v }]; };
    const ow = obs.map((o) => ({ t: o.t + HOUR / 2, v: windV(o.w) })), og = obs.map((o) => ({ t: o.t + HOUR / 2, v: windV(o.gu) }));
    const join = (o, f) => { if (!o.length) return f; const out = [{ t: Math.max(d0, o[0].t - HOUR / 2), v: o[0].v }, ...o]; return f.length ? [...out, ...f.slice(1)] : out; }; // observed runs straight into the forecast
    const ws = join(ow, span('wind')), gs = join(og, span('gust'));
    const lerp = (pts, t) => { for (let i = 1; i < pts.length; i++) if (pts[i].t >= t) { const a = pts[i - 1], b = pts[i]; return a.v + ((b.v - a.v) * (t - a.t)) / (b.t - a.t); } return pts.length ? pts[pts.length - 1].v : null; };
    const all = [...ws, ...gs, ...ow, ...og].map((x) => x.v ?? 0);
    const mx = Math.max(10, Math.ceil(Math.max(0, ...all) / 5) * 5);
    const w0 = d0; liveChart(wc, { t0: w0, t1: d1, yMin: 0, yMax: mx, yStep: mx > 25 ? 10 : 5, unit: windU(), height: 200, nowT: now, snap: HOUR,
      lines: [{ pts: ws, color: 'var(--line)', fill: true, width: 2.4, smooth: true }, { pts: gs, color: 'var(--gust)', dash: '4 3', width: 1.7, smooth: true }],
      summary: () => wc.previousElementSibling.dataset.key || '',
      // header while touching: hour, speed and direction, gusts, and whether it was measured or forecast
      head: (t) => { const x = windAt(t); if (!x) return hourHTML(hourLabel(t), '—', '', 'No wind value for this hour');
        const gu = x.gu == null ? 'Gusts not available' : x.gu > x.v ? `Gusts ${Math.round(x.gu)} ${windU()}` : 'No gusts';
        return hourHTML(hourLabel(t), Math.round(x.v), `${windU()}${x.dd != null ? ' ' + card(x.dd) : ''}`, `${gu} · ${t < firstF && !x.est ? 'Measured' : 'Forecast'}`); },
      // bubble: time and value only, e.g. "5 kt SSW 210° G9 kt" (decisions, Dec 17 and 19)
      readout: (t) => { const x = windAt(t), curve = lerp(ws, t); if (!x) return { a: '—', v: curve };
        // gust in the G form (decision, Dec 19); fallback for an hour the station did not measure (NWS forecast)
        const gtx = x.gu != null && x.gu > x.v ? ` G${Math.round(Math.max(x.gu, x.v))} ${windU()}` : '';
        return { v: curve ?? x.v, a: `${Math.round(x.v)} ${windU()}${x.dd != null ? ' ' + card(x.dd) + ' ' + String(Math.round(x.dd)).padStart(3, '0') + '°' : ''}${gtx}` }; } });
    const svg = wc.querySelector('svg'), NS = 'http://www.w3.org/2000/svg';
    for (let t = w0 + HOUR; t < d1; t += 3 * HOUR) { const x0 = windAt(t), dd = x0 && x0.dd; if (dd == null) continue; const x = 28 + ((t - w0) / (d1 - w0)) * (344 - 38); const a = document.createElementNS(NS, 'path'); a.setAttribute('d', 'M-5 0H5M1 -4L5 0L1 4'); a.setAttribute('transform', `translate(${x} 12) rotate(${(dd + 90) % 360})`); a.setAttribute('fill', 'none'); a.setAttribute('stroke', 'var(--muted)'); a.setAttribute('stroke-width', '1.5'); a.setAttribute('stroke-linecap', 'round'); svg.append(a); }
    const near = S.day === 0 && windFor(p), latest = near && near.latest;
    const row = latest && near.rows[near.rows.length - 1];
    const lt = row && Date.now() - latest.t < 2 * HOUR ? { ...row, dir: latest.dir ?? row.dir } : null;
    const fhrs = hrs.filter(h => h >= firstF && (S.day > 0 || h >= nowHr() + (lt ? HOUR : 0)) && valueAt(g.wind,h) != null);
    const lines = windSummary(lt, fhrs, g);
    // today: when and how far away the wind was measured, in few words (owner, Jan 1, 2027: facts, not sentences; a reading shows its time), or why there
    // are no measured hours (the line above then already says Forecast). The station's name is under Data, Sources & Glossary.
    const why = S.day === 0 && (near === 'none' ? 'No measured wind nearby' : near === false ? 'Measured wind unavailable'
      : near && near.rows ? `Measured ${latest ? timeLabel(latest.t) + ' · ' : ''}${fmtDist(near.dist)} away${near.water ? '' : ', on land'}` : '');
    const wl = wc.parentElement.querySelector('.wline'); if (wl) { wl.hidden = !lines.length && !why; wl.innerHTML = [lines.join('<span class="wsep"> · </span>'), why].filter(Boolean).join('<br>'); }

  }
  const rc = $('#ch-rain');
  if (rc && w) {
    // One fixed scale every day: Light, Moderate and Heavy bands of equal height; chance moves under the time axis so the
    // bars are not read as percentages (decision, Dec 24). Tap label: "5 PM · 93%" over "Moderate", no rate.
    // Rain Now is stated once, in the summary below the chart (radar first, MWT-045); bar charts have no ring (decision, Dec 26)
    const g = w.g, hrs = dayHrs(), cap = rainBandPos;
    liveChart(rc, { t0: d0, t1: d1, yMin: 0, yMax: 3, yStep: 1, height: 200, nowT: now, snap: HOUR, padL: 58, bands: RAIN_BANDS,
      dots: [],
      aria: 'Expected rain by hour, in light, moderate and heavy bands',
      bars: [{ pts: hrs.map((t) => ({ t, v: cap(valueAt(g.qpf, t)) })), color: 'var(--line)', opacity: 0.85 }],
      // chance at each time label, under it (decision, Dec 27); an hour without a chance stays blank, never 0%
      foot: hrs.filter((t) => (t - d0) % (6 * HOUR) === 0).map((t) => { const pp = S.day === 0 && t + HOUR <= now ? null : valueAt(g.pop, t); return { t, text: pp == null ? '' : Math.round(pp) + '%' }; }), // past hours of today: no chance
      footLabel: 'Chance',
      summary: () => rc.previousElementSibling.dataset.key || '',
      head: (t) => { const pp = valueAt(g.pop, t), q = valueAt(g.qpf, t), name = rainIntensity(q);
        const v = name == null ? 'Not available' : name === 'No rain' ? name : name + ' rain';
        return hourHTML(hourLabel(t), v, '', [pp != null ? Math.round(pp) + '% chance' : 'Chance not available', q != null && q >= 0.005 ? q.toFixed(2) + ' in' : ''].filter(Boolean).join(' · ')); },
      readout: (t) => { const pp = valueAt(g.pop, t), q = valueAt(g.qpf, t), name = rainIntensity(q);
        return { v: cap(q), top: hourLabel(t) + (pp != null ? ' · ' + Math.round(pp) + '%' : ''), a: name ?? 'Not available', text: name ? `${name}${pp != null ? ', ' + Math.round(pp) + '% chance' : ''}` : 'rain not available' }; } });
  }
  const swc = $('#g-swell');
  if (swc) swc.querySelectorAll('[data-swi]').forEach((btn) => (btn.onclick = () => { swellSel = +btn.dataset.swi; swc.innerHTML = safe('Swell & Waves', () => swellHTML(p, wavesFor(p), marineHere(p))); mountCharts(p, st, nt, w, wv, d0, d1); }));
}

/** Scroll to a section after a dock shortcut. */
export function scrollToSection(k) {
  const id = k === 'current' ? '#p-current' : k === 'tide' ? '#p-tide' : '#g-weather';
  const el = $(id) || $('#g-tidal');
  if (!el) return;
  const panel = innerWidth >= 900 ? $('#sheet') : $('#exp');
  panel.scrollTop += sectionGap(el, panel);
}

function sectionGap(el, panel) {
  const sticky = $('.exp-head').offsetHeight + (panel.id === 'sheet' ? $('.sheet-acts').offsetHeight : 0);
  return el.getBoundingClientRect().top - panel.getBoundingClientRect().top - sticky - 8;
}
