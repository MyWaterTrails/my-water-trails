// My Water Trails · Explore testing prototype (fresh build from the v13 study, on the Water Trail Explorer data layer).
import { S, asking, hasPlace, bellPlace, alertsNow, alertsGap, waterAlerts, zonesInView, cgNear, refreshCoastGuard, refreshAlerts, forgetRefresh, placeCat, placeTypeName, set, on, emit, loc, isAway, myPlace, leftMyPlace, stationNear, placeById, PLACES, loadStations, loadOnce, loadAlerts, retryNws, refreshAll, ensureObs, ensureWx, ensureTide, ensureCurrent, ensureWaves, ensureMarine, marineFor, zoneAway, whyNoMarine, setRef, primaryStation, nearestTide, dayStart, DEFAULT_LAYER_STATE, DAYS_TIDE, DAYS_WEATHER, loadWindObs, goneToday, viewT, tidalOnly, wxOldSince, wxGone, dayOf, alertsOut } from './store.js';
import { currentReading, tideReading, wxReading } from './reading.js';
import { closer, missingText } from './ui/notice.js';
import { TYPE_PICTURES } from './ui/thumbs.js';
import { openAt, goTo, initMap, renderMap, applyBase, failedInView, chartStatus, chartMissing, onMap, flyTo, viewSoon, inSight, setPadding, resetNorth, getMap, markerCount, markerShown, waterCheck, arrowAudit, waterNames } from './ui/map.js';
import { inChart } from './ui/nodepth.js';
import { spotName, refOfPlace, refNearYou, closestLaunch, AREA_NM, HARBOR, SKIPPED, FOLLOW_ZOOM } from './places.js';
import { findYou, followYou } from './you.js';
import { noteHTML, howTo } from './ui/located.js';
import { initIntro, openIntro, openSearch, locateHere } from './ui/intro.js';
import { stationTypes } from './data/noaa.js';
import { nwsLevel, NWS_LEVELS, alertPart, alertParagraphs, alertPlace, alertWhen } from './data/nws.js';
import { checkedAt, covered, OFFICIAL_URL, NEAR_MI } from './data/uscg.js';
import VERIFY from './data/verify.json';
import { initSheet, place, visible } from './ui/sheet.js';
import { initDock, renderDock, subOf } from './ui/dock.js';
import { initExpanded, renderExpanded, scrollToSection, glossaryHTML } from './ui/expanded.js';
import { I, arrowG, slackBar, SPATIAL_ICON, DATA_ICON, tideSquare } from './icons.js';
import { $, $$, esc, timeLabel, dateLong, nm, lsGet, lsSet, card, HOUR, agoText, parts, weekday, UNITS, setUnits, windU, shortName, coordLabel } from './util.js';

window.__mwt = { S, set, dayStart, line: () => subOf(loc()), getMap, openPlace: (id) => openPlace(placeById[id]), pick: (id) => openRef(refOfPlace(placeById[id])), placeIds: () => Object.keys(placeById), chartStatus, waterCheck, arrowAudit, refresh: refreshAll, placeZones: (id) => [placeById[id]?.nwsZone, placeById[id]?.nwsMarineZone].filter(Boolean) }; // test hook

// ---------- actions ----------
const actions = {
  goBack: () => goBack(),
  inspectEvent(t) {
    // Exact published event: select its day, its exact time, and show the map (Partial) so the arrows are visible.
    let ev = false; for (const a of Object.values(S.cev)) { const e = a.find((x) => x.t === t); if (e) { ev = e.ty; break; } }
    set({ day: dayOf(t), t, exact: ev, sheet: S.sheet === 'expanded' && innerWidth < 900 ? 'partial' : S.sheet });
  },
  openDate, openPlace: (id) => openPlace(placeById[id]),
  expandTo(k) { if (k === 'wind' || k === 'weather') set({ atmoTab: k, weatherView: 'charts' }); else set({ tideView: 'charts' }); set({ sheet: 'expanded' }); setTimeout(() => { renderExpanded(true); scrollToSection(k); }, 60); },
  choosePlace: () => openSearch(), locate: (busy) => locateHere(busy), marineInfo, openNotices: () => go('notifications-marine'), sectionInfo: (k) => sectionInfo(k), refreshBtn: (...a) => refreshBtn(...a), refreshFailed: (w) => refreshFailed(w), openGlossary: () => openGlossary(),
};
const mapPad = () => (innerWidth >= 900 ? 0 : visible(S.sheet === 'expanded' ? 'partial' : S.sheet));

// ---------- navigation (MWT-024: Explore | Route | Trip | Settings) ----------
const TABS = [['explore', 'Explore', I.explore], ['route', 'Route', I.route], ['trip', 'Trip', I.trip], ['settings', 'Settings', I.settings]];
$('#nav .bar').innerHTML = TABS.map(([k, n, ic]) => `<a href="#${k}" data-tab="${k}" aria-label="${n}">${ic}<span>${n}</span></a>`).join('');
/** The Explore link on the notices screens: always Explore, with its sheet as it was left, however the screen was reached
 *  (owner, Dec 27). It replaces the notices screen in the history, so the browser's own Back does not return to it. */
function toExplore() { history.replaceState(null, '', '#explore'); route(); }
function go(screen) { if (location.hash.slice(1) !== screen) location.hash = screen; else route(); }
/** What the phone actually renders, to compare with the design (11 px badge, 38 to 56 px arrows). */
function displayCheck() {
  const vv = window.visualViewport, l = document.querySelector('.mk.cur .lbl'), a = document.querySelector('.mk.cur .arw');
  const row = (k, v) => `<li>${k}: ${esc(String(v))}</li>`;
  let out = row('Screen', `${innerWidth} × ${innerHeight} px · pixel ratio ${devicePixelRatio} · zoom ${vv ? vv.scale.toFixed(2) : 'n/a'}`);
  if (l) { const c = getComputedStyle(l), r = l.getBoundingClientRect(); out += row('Speed badge text', `${c.fontSize} ${c.fontWeight} ${c.fontFamily.split(',')[0]} · badge ${Math.round(r.width)} × ${Math.round(r.height)} px · text adjust ${c.webkitTextSizeAdjust || c.textSizeAdjust || 'n/a'}`); }
  else out += row('Speed badge text', 'no current arrow on screen');
  if (a) out += row('Arrow size', `${a.offsetWidth} × ${a.offsetHeight} px (unrotated)`);
  const t = document.querySelector('#t-label'); if (t) out += row('Sheet time text', getComputedStyle(t).fontSize);
  return out;
}
/** The alerts screen. Drawn when opened, and again whenever the alerts change (loading, failed, retried, refreshed),
 *  keeping the scroll position; before, it kept whatever it showed when it was opened. */
let noticesShown;
/** Everything the notices screens show that can change: the lists, the place, and what the clock does to them (a zone starts or
 *  ends, the list becomes late). */
function noticesKey() {
  const p = noticesPlace(), { near, unplaced, afar, rest } = cgNear(p), at = S.cg ? checkedAt(S.cg.checked) : { late: false, ago: '' };
  return [location.hash, p.id || `${p.lat},${p.lon}`, S.ref.id, S.cg && S.cg.checked, S.cg && S.cg.missing, String(S.cg), at.late && at.ago, ...[screenAlerts(), bellAlerts()].flatMap((x) => [x.gap && agoText(Date.now() - (x.at || Date.now())), x.at && checkedAt(x.at).label, Array.isArray(x.list) ? x.list.map((a) => a.id) : String(x.list), String(x.far), x.spot]), marineKey(p), [near, unplaced, afar, rest].map((g) => g.map((x) => x.id + x.now.level + x.now.upcoming).join()).join()].join('|');
}
/** The weather alerts of the open screen: those for the water in view, or the bell's. */
const bellAlerts = () => ({ list: Array.isArray(S.alerts) ? alertsNow() : S.alerts, at: S.alertsAt, gap: alertsGap() });
const screenAlerts = () => (location.hash === '#notifications-marine' ? waterAlerts(loc()) : bellAlerts());
/** Marine notices follow the place open in Explore; the bell's screen stays with the default location. */
const noticesPlace = () => (location.hash === '#notifications-marine' ? loc() : bellPlace());
function renderNotices(always = true) {
  const h = location.hash.slice(1), scr = $('#screen'), y = scr.scrollTop, key = `${noticesKey()}|${S.cgAsk?.state}|${S.nwsAsk}`;
  if (!always && noticesShown && noticesShown.alerts === S.alerts && noticesShown.key === key) return;
  const open = new Set($$('details[open][data-k],.notice.cg.open', scr).map((d) => d.dataset.k)), focus = scr.contains(document.activeElement) ? document.activeElement.dataset.f : null;
  scr.innerHTML = notificationsHTML(h === 'notifications-marine'); noticesShown = { alerts: S.alerts, key };
  $$('details[data-k]', scr).forEach((d) => { d.open = open.has(d.dataset.k); }); // what the paddler opened stays open
  $$('.notice[data-k]', scr).forEach((c) => { if (open.has(c.dataset.k)) openCard(c, true); $('[data-open]', c).addEventListener('click', () => openCard(c, !c.classList.contains('open'))); });
  if (focus) $$('[data-f]', scr).find((e) => e.dataset.f === focus)?.focus({ preventScroll: true });
  scr.scrollTop = y;
  scr.querySelector('#n-back')?.addEventListener('click', toExplore);
  scr.querySelector('#cg-retry')?.addEventListener('click', () => sayRefresh(refreshCoastGuard(), '.cgline,.res.cg'));
  // Close ends a long read where it began: at the card's own row, in view and with focus
  $$('[data-close]', scr).forEach((b) => b.addEventListener('click', () => {
    const c = b.closest('.notice.cg'), top = c.getBoundingClientRect().top - scr.getBoundingClientRect().top;
    openCard(c, false); if (top < 0) scr.scrollTop += top - 12;
    $('[data-open]', c).focus({ preventScroll: true });
  }));
}
/** Opens or closes one notice in its place. */
function openCard(c, on) { c.classList.toggle('open', on); $('[data-open]', c).setAttribute('aria-expanded', on); $('.cgbody', c).hidden = !on; }
/** Keyboard and screen reader focus on the notices screens (owner, Dec 27). The screen covers Explore, so Explore cannot be
 *  reached behind it. Focus starts at the screen's title, and goes back to the button that opened it. Not on the first load. */
let noticesFrom = null, routed = false;
function noticesFocus(h) {
  const open = /^notifications(-marine)?$/.test(h), from = noticesFrom;
  ['#map', '.ctrls', '#loc-note', '#ov-place', '#ov-layers', '#sheet'].forEach((s) => { $(s).inert = open; });
  noticesFrom = open ? from || h : null;
  if (routed && open) $('#screen h1').focus({ preventScroll: true });
  if (routed && !open && from && h === 'explore') { const e = from === 'notifications-marine' && $('#m-notices'); (e && e.offsetParent ? e : $('#c-bell')).focus({ preventScroll: true }); }
  routed = true;
}
function route() {
  const h = location.hash.slice(1) || 'explore', scr = $('#screen');
  const tab = ['route', 'trip', 'settings'].includes(h) ? h : 'explore'; forgetRefresh();
  $$('#nav a').forEach((a) => (a.dataset.tab === tab ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
  document.body.dataset.screen = h === 'explore' || h === '' ? '' : tab === 'explore' ? 'sub' : 'tab';
  if (h === 'explore' || h === '') { scr.hidden = true; noticesFocus('explore'); return; }
  scr.hidden = false; scr.scrollTop = 0;
  if (h === 'notifications' || h === 'notifications-marine') { renderNotices(); noticesFocus(h); return; } // renderNotices binds Back
  noticesFocus(h);
  if (h === 'diag') {
    // Hidden diagnostics (open the app link with #diag): what NOAA and NWS returned on this device. Not linked from the UI.
    const vis = (S.cst || []).length, loaded = (S.cst || []).filter((x) => S.cev[x.id]).length;
    const fails = Object.entries(S.cfail || {}).slice(0, 12).map(([id, m]) => `<li>${esc(id)}: ${esc(String(m))}</li>`).join('');
    const near = (S.cst || []).map((x) => ({ x, d: nm(S.ref, x) })).sort((a, b) => a.d - b.d).slice(0, 12)
      .map(({ x, d }) => `<li>${esc(x.id)} ${esc(shortName(x.name))} · ${x.type} · bin ${x.bin ?? '-'} · ${d.toFixed(1)} nmi · ${S.cev[x.id] ? S.cev[x.id].length + ' events' : S.cfail[x.id] ? 'failed' : 'not loaded'}</li>`).join('');
    scr.innerHTML = `<h1>Diagnostics</h1><p class="sub">Build ${esc(typeof __BUILD__ !== 'undefined' ? __BUILD__ : 'dev')} · ${esc(new Date().toLocaleString())}</p>
      <div class="card"><h2>NOAA current stations</h2><p>${vis} listed in the harbor · ${loaded} with predictions loaded · ${Object.keys(S.cfail || {}).length} failed · ${(S.cst || []).filter((x) => markerShown(x.id)).length} drawn on the map now</p><p class="sub">NOAA type codes received: ${esc(JSON.stringify(stationTypes))}</p><ol class="sub">${near}</ol>${fails ? `<p><strong>Errors</strong></p><ul class="sub">${fails}</ul>` : ''}</div>
      <div class="card"><h2>Display check</h2><ul class="sub">${displayCheck()}</ul></div>
      <div class="card"><h2>Other sources</h2><ul class="sub"><li>Tide stations: ${(S.tst || []).length} · drawn ${markerCount('tide')}</li><li>Data station markers drawn: ${markerCount('data')}</li><li>Water check: ${esc(waterCheck())}</li><li>Data stations: ${S.obs === false ? 'failed' : (S.obs || []).length}</li><li>Reference: ${esc(JSON.stringify({ id: S.ref.id, kind: S.ref.kind, name: S.ref.name }))}</li><li>Layers on: ${esc(Object.keys(S.layers).filter((k) => S.layers[k]).join(', '))}</li><li>Network: ${esc(JSON.stringify(S.net || {}))}</li></ul></div>
      <a class="btn" href="#explore" style="display:inline-grid;place-items:center;text-decoration:none">Back to Explore</a>`;
  }
  else if (h === 'settings') {
    const seg = (k, opts) => `<div class="seg wide" role="group" aria-label="${k === 'wind' ? 'Wind speed' : 'Distance'} units">${opts.map(([v, l]) => `<button data-unit="${k}" data-v="${v}" aria-pressed="${UNITS[k] === v}">${l}</button>`).join('')}</div>`;
    scr.innerHTML = `<h1>Settings</h1><p class="sub">Units are saved on this device.</p>
      <div class="card units"><h2>Units</h2>
        <div class="urow"><span><strong>Wind speed</strong><span class="sub">Knots is the marine standard used in NWS marine forecasts.</span></span>${seg('wind', [['kt', 'Knots'], ['mph', 'mph']])}</div>
        <div class="urow"><span><strong>Distance</strong><span class="sub">Also used for visibility.</span></span>${seg('dist', [['mi', 'Miles'], ['nmi', 'Nautical miles'], ['km', 'Kilometers']])}</div>
        <p class="sub">Current speed is always in knots, as NOAA publishes it. Tide Height and waves are in feet.</p></div>
      <div class="card"><button class="linkrow" disabled><span><strong>Profile</strong><span class="sub">Profile lives in Settings. Not part of this test.</span></span></button></div>
      <a class="btn" href="#explore" style="display:inline-grid;place-items:center;text-decoration:none">Back to Explore</a>`;
    scr.querySelectorAll('[data-unit]').forEach((btn) => (btn.onclick = () => { setUnits(btn.dataset.unit, btn.dataset.v); route(); emit(); renderExpanded(true); }));
  }
  else scr.innerHTML = `<h1>${h === 'route' ? 'Route' : 'Trip'}</h1><p class="sub">${h === 'route' ? 'Routes' : 'Trip planning'} is outside this Explore test.</p><a class="btn" href="#explore" style="display:inline-grid;place-items:center;text-decoration:none">Back to Explore</a>`;
}
addEventListener('hashchange', route);

// Notice card (decision, Dec 19): Figma component "Notice card" (Level Warning / Advisory / Information).
// The level comes from the NWS alert name paddlers already know; the no-alerts state and the forecast stay neutral.
// Colour by NWS type: Warning red; Watch and Advisory amber (Figma has no Watch variant yet; the label keeps the NWS term);
// Statement and other information blue.
const noticeLevel = (ev = '') => { const t = nwsLevel(ev); return [t === 'Warning' ? 'warn' : t === 'Watch' || t === 'Advisory' ? 'adv' : 'inf', t]; };
function noticeCard(a, inView) {
  // Short card: what, when and where. The place is the alert's own, never ours (owner, Dec 30). All of it, and what NWS advises, is inside.
  const [cls, label] = noticeLevel(a.event), place = alertPlace(a, inView);
  const what = alertPart(a.desc, 'WHAT') || (a.desc || '').replace(/\s+/g, ' ').trim().slice(0, 280);
  const full = [...alertParagraphs(a.desc), ...(a.advice ? [`PRECAUTIONARY/PREPAREDNESS ACTIONS...\n${alertParagraphs(a.advice).join('\n')}`] : [])];
  const lines = `${what ? `<p class="at">${esc(what)}</p>` : ''}<p class="brief">${esc(alertWhen(a))}</p><p class="at">${esc(place).replace(/(\d) (?=nm\b)/gi, '$1&nbsp;')}</p>`; // a distance is never split over two lines
  const body = full.join(' ').length > what.length + 20 && `<h4>The National Weather Service's words</h4>${full.map((x) => `<p class="own">${esc(x)}</p>`).join('')}<p class="src">${esc(a.sender || 'National Weather Service')}</p>`;
  return openingCard({ cls, tag: `${label} · Weather`, id: esc(a.id), title: esc(a.event), lines, body });
}
/** One card for every notice that opens, weather or Coast Guard (owner, Dec 30). Closed, its lines say how serious, what, when and where, always
 *  in that order. A tap anywhere on it opens the rest in the same card; the arrow says so. Close stays in view while a long one is read. The
 *  title is the button, so keyboard and screen readers get one control with the notice's own name. With nothing more to read it has no arrow. */
function openingCard({ cls, tag, id, title, lines, body, link = '', attrs = '' }) {
  const lvl = `<p class="lvl"><span class="lic" aria-hidden="true">${cls === 'inf' ? 'i' : '!'}</span>${tag}</p>`;
  if (!body) return `<article class="notice cg lv-${cls}"><div class="cghead">${lvl}<h3>${title}</h3>${lines}</div></article>`;
  return `<article class="notice cg lv-${cls}"${attrs} data-k="n-${id}"><div class="cghead">${lvl}
      <h3><button data-open data-f="n-${id}" aria-expanded="false" aria-controls="b-${id}">${title}</button></h3>${lines}${I.chev}</div>
    <div class="cgbody" id="b-${id}" hidden>${body}
      <div class="ntbar">${link}<button data-close data-f="c-${id}" aria-label="Close: ${title}">Close ${I.up}</button></div></div></article>`;
}
/** Coast Guard notice (owner, Dec 30). Closed, it says how serious, what, when and where, so a list can be scanned. One tap on it opens the
 *  rest in the same card: the rule, the Coast Guard's own words and the original. Close stays in view while a long one is read. The file holds
 *  only the dates of a Federal Register rule, so there the link goes to the full rule. Written from facts (data/uscg.js); only a title's place
 *  is the notice's own word (data/named.js). grouped: true under a heading that already says the position is not known. */
function cgCard(o, grouped = false) {
  const cls = o.now.level, label = { warn: 'Warning', adv: 'Advisory', inf: 'Information' }[cls], id = esc(o.id), title = esc(o.now.title), name = o.rule ? 'Full rule, Federal Register' : 'Original at the Coast Guard';
  const lost = !o.sure && grouped !== true, water = o.where && !o.now.title.toLowerCase().includes(o.where.toLowerCase()) && !(lost && o.named) ? o.where : '', where = [water, lost && 'Exact position not known'].filter(Boolean).join(' · ');
  const lines = `<p class="brief">${esc(o.now.brief)}</p>${where ? `<p class="at">${esc(where)}</p>` : ''}${o.exception ? '<p class="brief">Exception for paddlers</p>' : ''}`;
  const body = `<p class="sum">${esc(o.now.sum)}${o.exception ? ` <b>Exception:</b> ${esc(o.exception)}` : ''}</p>
      ${o.note ? `<p class="sum">${esc(o.note)}</p>` : ''}
      ${o.now.unsure && o.quote ? `<p class="sum"><b>In the Coast Guard's words:</b> “${esc(o.quote)}”</p>` : ''}
      ${o.text?.length ? `<h4>${o.rule ? "The rule's dates" : "The Coast Guard's words"}</h4>${o.text.map((x) => `<p class="own">${esc(x)}</p>`).join('')}` : ''}<p class="src">${esc(o.src)}</p>`;
  const link = o.url ? `<a href="${esc(o.url)}" target="_blank" rel="noopener noreferrer" data-f="v-${id}" aria-label="${name}: ${title}. Opens in a new tab">${name}</a>` : '';
  return openingCard({ cls, tag: `${label} · ${esc(o.type)}`, id, title, lines, body, link, attrs: ' data-cg' });
}
const secHead = (title, note, old) => `<div class="nhead${old ? ' old' : ''}${title === 'Weather alerts' ? ' nws' : ''}"><h2>${title}</h2><span>${esc(note)}</span></div>`;
const SPIN = '<svg class="spin" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 9 9"/></svg>';
/** Refresh: a tap answers in the button at once, then in words (owner, Dec 29). It keeps focus while it is busy, so it is never disabled. */
const refreshBtn = (attrs, about, busy) => `<button class="retry" ${attrs} aria-label="Refresh ${about}"${busy ? ' aria-disabled="true" aria-busy="true"' : ''}>${busy ? SPIN : ''}Refresh</button>`;
const refreshFailed = (which) => `<p class="res ${which}">Couldn't refresh. Check your connection.</p>`;
/** Tells a screen reader what a tap on Refresh brought. */
async function sayRefresh(done, where) {
  $('#said').textContent = 'Refreshing'; await done; await new Promise((r) => { setTimeout(r, 100); }); // once the screen shows it
  $('#said').textContent = $$(where, $('#screen')).map((e) => e.textContent.replace('✓', '').trim()).join(' ');
}
const cgAsked = () => (S.cgAsk && (S.cgAsk.state === 'busy' || S.cgAsk.of === S.cg) ? S.cgAsk.state : null);
const cgActs = () => `<div class="nacts">${refreshBtn('id="cg-retry" data-f="cg-retry"', 'Coast Guard notices', cgAsked() === 'busy')}<a class="textlink" href="${esc(OFFICIAL_URL)}" target="_blank" rel="noopener noreferrer">Coast Guard notices online</a></div>${cgAsked() === 'failed' ? refreshFailed('cg') : ''}`;
const cgState = (title, text) => `<div class="notice"><h3>${title}</h3><p>${text}</p>${cgActs()}</div>`;
/** How old the list is, as a plain fact and never as a fault of the app (owner, Dec 29). "No new notices" is said only of a list less than
 *  an hour old; an older one always sends the paddler to the Coast Guard. */
function cgLine(at) {
  const ask = cgAsked(), as = esc(at.label.replace('Checked', 'Notices as of')), nothing = ask === 'same' || (ask === 'later' && !at.late);
  const line = nothing ? (at.late ? `No update yet. ${as}` : as.replace('Notices', 'No new notices')) : `${ask === 'new' || ask === 'later' ? '<span aria-hidden="true">✓ </span>' : ''}${as}`;
  return `<p class="cgline">${at.late ? `${line}. <br>Check USCG notices before you launch.` : line}</p>${cgActs()}`;
}
const AFAR = { hudson: 'Hudson River', sound: 'Long Island Sound and Long Island', jersey: 'New Jersey shore' };
/** The Coast Guard section. Late, failed and missing are said here, and never look like "no notices"; nor does water the notices
 *  are not about, or a notice at a distance the app does not know (data/uscg.js, outside the harbor). */
function coastGuardHTML(p) {
  if (S.cg == null) return secHead('Coast Guard notices', '') + '<div class="notice"><p>Loading Coast Guard notices…</p></div>';
  const FAILED = "There may be active notices that we can't show. Check with the Coast Guard before you go.";
  if (S.cg === false) return secHead('Coast Guard notices', 'Not loaded', true) + cgState('Coast Guard notices could not be loaded', FAILED);
  const at = checkedAt(S.cg.checked), { near, unplaced, afar, rest, side } = cgNear(p), spot = p === HARBOR ? 'the launches and landings in New York City' : esc(spotName(p));
  if (!covered(p) && !near.length) return secHead('Coast Guard notices', '') + `<div class="notice"><h3>Not available for ${spot}</h3><p>This app has Coast Guard notices for New York Harbor, the Hudson River and Long Island Sound. Check with the Coast Guard before you go.</p><div class="nacts"><a class="textlink" href="${esc(OFFICIAL_URL)}" target="_blank" rel="noopener noreferrer">Coast Guard notices online</a></div></div>`;
  return `${S.cg.missing ? secHead('Coast Guard notices', at.label, at.late) + cgState('Some Coast Guard notices could not be loaded', FAILED) : secHead('Coast Guard notices', '') + cgLine(at)}
    <p class="sub">Within ${NEAR_MI} miles of ${spot}</p>
    ${near.length ? near.map((o) => cgCard(o)).join('') : afar.length ? `<div class="notice"><p>We can't tell which notices are within ${NEAR_MI} miles of here. Read each one below for its location.</p></div>` : `<div class="notice"><p>${at.late || S.cg.missing ? 'This list has no notices' : unplaced.length ? 'No active Coast Guard notices are confirmed' : 'No active Coast Guard notices'} within ${NEAR_MI} miles of ${spot}.</p></div>`}
    ${unplaced.length ? `<p class="sub unplaced"><b>Exact position not known</b> · could be near you</p>${unplaced.map((o) => cgCard(o, true)).join('')}` : ''}
    ${afar.length ? `<p class="sub unplaced"><b>${AFAR[side]}</b> · distance not known</p>${afar.map((o) => cgCard(o, true)).join('')}` : ''}
    ${rest.length ? `<details class="region" data-k="region"><summary data-f="region"><span>Rest of the region (${rest.length})</span>${I.chev}</summary>${rest.map((o) => cgCard(o)).join('')}</details>` : ''}`;
}
const NWS_ALERTS_URL = 'https://www.weather.gov/okx/'; // the NWS office for New York City, with its active alerts
const nwsBtn = () => refreshBtn('data-retry="nws" data-f="nws-retry"', 'weather alerts', S.nwsAsk === 'busy'), nwsFailed = () => (S.nwsAsk === 'done' ? refreshFailed('nws') : '');
const alertsNote = (title, text) => `<div class="notice"><h3>${title}</h3><p>${text}</p><div class="nacts">${nwsBtn()}<a class="textlink" href="${NWS_ALERTS_URL}" target="_blank" rel="noopener noreferrer" data-f="nws-online">NWS alerts online</a></div>${nwsFailed()}</div>`;
/** Said above the alerts when the app cannot promise the list is whole or current. "No active alerts" is said only after a check
 *  that had every answer. */
function alertsGapHTML(marineOnly, count, { gap, at }) {
  const what = marineOnly ? 'Marine alerts' : 'Some NWS alerts';
  if (!gap) return '';
  const old = gap === 'late' ? `They were last checked ${agoText(Date.now() - at)} ago. ` : '';
  if (gap === 'late' && count) return alertsNote('These alerts may be out of date', `${old}New alerts may be missing.`);
  return alertsNote(`${count ? 'Some alerts' : what} could not be checked`, `${old}There may be active alerts that we can't show. Check with NWS before you go.`);
}
/** Which water the marine alerts are for. */
const ZONES = { ANZ338: 'New York Harbor', ANZ335: 'western Long Island Sound', ANZ355: 'the ocean from Sandy Hook to Fire Island' };
function waterLine({ far, spot }) {
  const name = esc(spotName(loc()));
  if (far?.length) return `NWS has no marine zone for the water at ${name}. These are for the nearest ${far.length > 1 ? 'ones' : 'one'}, ${far.map((z) => ZONES[z] || z).join(' and ')}.`;
  return spot ? `NWS marine alerts for the water at ${name}` : `NWS marine alerts for water within ${NEAR_MI} miles of ${name}`;
}
function notificationsHTML(marineOnly = false) {
  // Marine notices are about the water in view, the same list the Marine Activity count is from; the bell's screen is about the place picked
  const all = alertsNow(), src = marineOnly ? waterAlerts(loc()) : bellAlerts(), { list, at, gap } = src, al = list || [], others = all.filter((a) => !al.some((b) => b.id === a.id)).length;
  const none = marineOnly ? '<div class="notice"><h3>No active marine alerts</h3><p>NWS has no active marine alerts for this area right now.</p></div>' : '<div class="notice"><h3>No active alerts</h3><p>NWS has no active alerts for this area right now.</p></div>';
  return `<button class="back" id="n-back" data-f="back">${I.left}<span>Explore</span></button><h1 tabindex="-1" data-f="title">${marineOnly ? 'Marine notices' : 'Notifications'}</h1>
    ${secHead('Weather alerts', list === false ? 'Not loaded' : at ? checkedAt(at).label : gap ? (marineOnly ? 'Marine check failed' : 'Check incomplete') : '', list === false || !!gap)}
    ${gap === 'late' && al.length ? alertsGapHTML(marineOnly, al.length, src) : ''}
    <p class="sub">${marineOnly && loc() !== HARBOR ? waterLine(src) : `${marineOnly ? 'NWS marine alerts' : 'NWS alerts'} for ${bellPlace() !== HARBOR ? `${esc(S.ref.name)} and the harbor` : 'all New York City waters'}`}</p>
    ${marineOnly && others > 0 ? `<a class="textlink" id="n-all" data-f="all" href="#notifications">Show all NWS alerts (${all.length})</a>` : ''}
    ${gap && !(gap === 'late' && al.length) ? alertsGapHTML(marineOnly, al.length, src) : ''}
    ${list === false || (list == null && S.nwsAsk) ? `<div class="notice"><p>NWS alerts could not be loaded.</p>${nwsBtn()}${nwsFailed()}</div>` : list == null ? '<div class="notice"><p>Loading NWS alerts…</p></div>' : al.length ? [...al].sort((x, y) => NWS_LEVELS.indexOf(nwsLevel(x.event)) - NWS_LEVELS.indexOf(nwsLevel(y.event))).map((a) => noticeCard(a, zonesInView(marineOnly ? loc() : null))).join('') : gap ? '' : none}
    ${coastGuardHTML(noticesPlace())}
    ${marineForecastHTML(marineOnly ? loc() : bellPlace())}`;
}
/** The marine forecast for the water the page is about: that of the NWS zone nearest over water, always by its own name, and with the distance where the
 *  water itself is in no zone. Farther than 5 miles, or when NWS didn't answer, the page says so (owner, Dec 30). */
const marineOf = (p) => (p === HARBOR ? { zone: { id: 'ANZ338', dist: 0 }, fc: S.zone } : marineFor(p));
function marineKey(p) { const mz = marineOf(p); return mz ? `${mz.zone?.id} ${mz.fc ? mz.fc.updated : mz.fc}` : String(mz); }
function marineForecastHTML(p) {
  const mz = marineOf(p), f = mz?.fc?.periods; if (!mz) ensureMarine(p);
  const h = (t) => `<h2 style="font-size:17px;margin:18px 0 4px">${t}</h2>`, none = (t, why) => `${h('Marine forecast')}<div class="none" role="status"><strong>${t}</strong><span>${why}</span></div>`;
  if (mz === null || mz?.fc === false) return none('Marine forecast could not be loaded', "NWS didn't answer. There may be a forecast that we can't show.");
  if (mz && !mz.zone) return none('No local marine forecast available', whyNoMarine(p) === 'far' ? 'The nearest forecast is too far away to show.' : 'NWS has no marine forecast for this water.');
  if (!f || !f.length) return '';
  const away = zoneAway(mz.zone);
  return `${h(`Marine forecast · ${esc(mz.zone.id === 'ANZ338' ? 'New York Harbor' : mz.zone.name)} (${esc(mz.zone.id)})`)}${away === null ? '' : `<p class="sub mzaway">NWS has no marine zone for the water at ${esc(spotName(p))}. This is the nearest, ${away.toFixed(1)} miles away by water.</p>`}${f.slice(0, 3).map((x) => `<div class="notice"><h3>${esc(x.name)}</h3><p>${esc(x.text)}</p></div>`).join('')}`;
}

// ---------- map controls ----------
$('#c-compass').innerHTML = '<svg viewBox="0 0 32 32" aria-hidden="true"><g id="needle"><text x="16" y="8" text-anchor="middle" font-size="9" font-weight="650" fill="currentColor">N</text><path d="M16 10 22 22 16 19 10 22Z" fill="#153D38"/><path d="M10 22 16 19 22 22 16 29Z" fill="#A6BAB7"/></g></svg>';
$('#c-bell').innerHTML = I.bell; $('#c-layers').innerHTML = I.layers;
$('#c-compass').onclick = resetNorth;
$('#c-bell').onclick = () => go('notifications');
$('#c-layers').onclick = () => toggleLayers();
$('#c-ret').onclick = () => (finding ? stopFinding() : leftMyPlace() ? goBack() : findMe());

// One button, two jobs, and its icon says which (owner, Dec 31): the arrow goes back to the place you picked, once the map has left it. With nothing
// picked, or already there, the target finds you: the map shows you and the nearest water, with that water's readings.
/** Back to the user's own place. Something tapped is opened as it was, over the start it was tapped from. */
function goBack() {
  const to = myPlace(); if (!to) return; closeNote(); closePlace();
  if (S.home) { if (S.ref === S.home) set({ focus: null, view: null, unseen: false, place: null }); else setRef(S.home); flyTo(S.home, mapPad()); return; }
  if (!S.focus) { if (S.ref !== S.last.ref) setRef(S.last.ref, true); set({ focus: to, last: null }); }
  flyTo(to, mapPad());
}
let finding = null;
function stopFinding() { const f = finding; finding = null; f?.stop(); emit(); }
/** Finds the paddler. The map goes to the nearest station by water and never to them, so nothing that is asked for holds their position (src/you.js).
 *  Only a tap starts it. A place picked while the phone is still looking, or another screen, ends it: the map is never pulled away. */
async function findMe() {
  closeNote(); const mine = finding = findYou(), was = [S.ref, S.focus]; $('#said').textContent = 'Finding you…'; emit();
  const r = await mine.done, station = r.you && (await stationNear(r.you)); if (finding !== mine) return; finding = null; emit();
  if (S.ref !== was[0] || S.focus !== was[1] || (location.hash && location.hash !== '#explore') || $('#intro').open) { $('#said').textContent = ''; return; }
  const near = r.you && closestLaunch(PLACES, r.you); if (!near || near.d > AREA_NM) { showNote(near ? 'far' : r.error); return; }
  closePlace(); toggleLayers(false); followYou(r.you);
  const ref = refNearYou(station, r.you, near.p); if (!S.home && S.focus) S.last = { ref: S.ref, focus: S.focus };
  setRef(ref, true); if (S.sheet === 'map') set({ sheet: 'partial' }); goTo(ref, mapPad());
  $('#said').textContent = `${ref.name}. ${ref.sub}`;
}
/** Why it did not work, over the map, which stays where it was. */
function showNote(why) {
  const n = $('#loc-note'); $('#said').textContent = ''; closePlace(); toggleLayers(false);
  n.innerHTML = noteHTML(why) + `<button class="x" data-a="close" aria-label="Close">${I.close}</button>`; n.hidden = false;
  if (S.sheet === 'partial' && innerWidth < 900 && n.getBoundingClientRect().top < 12) lowerForCard(); // no room for it above the sheet: the sheet lowers, as for the cards
  $('#in-note', n).focus({ preventScroll: true });
}
function closeNote(back = false) { const n = $('#loc-note'); if (n.hidden) return; n.hidden = true; n.innerHTML = ''; if (back) $('#c-ret').focus({ preventScroll: true }); if (sheetBefore) setTimeout(() => { if ($('#ov-place').hidden) closePlace(); }); } // a sheet lowered for it comes back up
$('#loc-note').onclick = (e) => {
  const a = e.target.closest('button')?.dataset.a; if (!a) return;
  if (a === 'how') { howTo(); return; } // the message stays under the steps
  closeNote(a !== 'enter'); if (a === 'locate') findMe(); else if (a === 'enter') openSearch();
};
/** Whether the map has been moved off what was tapped: past where the sheet starts to follow it (0.3 nmi), or so that it is no longer in view. A tap
 *  leaves the map where it is, so that is measured from where the map was at the tap. */
let tappedAt = null, tapped = null;
function checkOff() {
  const m = getMap(); if (S.focus !== tapped) { tapped = S.focus; const c = tapped && m && m.getCenter(); tappedAt = c ? { lat: c.lat, lon: c.lng } : null; }
  if (!S.focus || !m) { S.off = false; return; } if (m.isMoving() || (S.sheet === 'expanded' && innerWidth < 900)) return;
  const c = m.getCenter(), at = { lat: c.lat, lon: c.lng }; S.off = !inSight(S.focus) || (nm(at, S.focus) > 0.3 && !(tappedAt && nm(at, tappedAt) <= 0.3));
}
let retShown = '';
function renderRet() {
  const b = $('#c-ret'), back = !finding && leftMyPlace(), found = !back && !finding && S.you && S.ref.near && !isAway() && !S.unseen, key = finding ? 'busy' : back ? 'back' : found ? 'found' : 'find';
  if (key !== retShown) { retShown = key; b.innerHTML = (back ? I.ret : I.target) + (finding ? SPIN : ''); }
  b.dataset.state = back ? 'away' : 'at'; b.dataset.job = key; b.toggleAttribute('aria-busy', !!finding); if (finding) b.setAttribute('aria-busy', 'true');
  b.setAttribute('aria-label', finding ? 'Stop finding my location' : back ? `Return to ${myPlace().name}` : found ? 'Update my location' : 'Use my location'); b.title = b.getAttribute('aria-label');
}

// ---------- layers ----------
const LAYERS = [
  ['Environmental conditions', 'currents', 'Current arrows', 'NOAA current stations and the NOAA harbor model. Arrows grow with speed.'],
  ['Environmental conditions', 'data', 'Data stations', 'NOAA stations that measure conditions now: water level, wind, temperature and real-time current meters. Tap for the latest readings.'],
  ['Environmental conditions', 'tides', 'Tide height', 'NOAA tide prediction stations. Tap for Tide Height.'],
  ['Environmental conditions', 'spatial', 'Spatial currents', 'Small arrows showing the direction of the water between stations, from the NOAA harbor model.'],
  ['Places & access', 'launch', 'Launch & Landing', 'Places to start or finish a paddle.'],
  ['Places & access', 'landing', 'Shore Stops', 'Places to pause along the way. Street access varies.'],
];
// Map type pictures: fixed pictures that come with the page, so nothing is asked for when Layers opens (owner, Dec 29). All three
// show the same place and crop, taken from the app's own maps with tests/type_pictures.py.
const BASE_OPTS = [['standard', 'Standard'], ['satellite', 'Satellite'], ['chart', 'Nautical Chart']].map(([k, n]) => [k, n, `<img src="${TYPE_PICTURES[k]}" alt="">`]);
// Layer rows carry the same mark the map draws for that layer (decision, Dec 19)
function layerIcon(k) {
  if (k === 'currents') return arrowG;
  if (k === 'data') return `<span class="pmk data">${DATA_ICON}</span>`;
  if (k === 'tides') return tideSquare;
  if (k === 'spatial') return SPATIAL_ICON;
  return `<span class="pmk place ${k}"><i></i></span>`;
}
/** Open the expanded sheet at Data, Sources & Glossary, with the accordion open. */
function openGlossary() {
  if (asking()) { // no detailed conditions to open yet: the key and the terms by themselves
    const dlg = $('#dlg');
    dlg.innerHTML = `<div class="ovh"><h2 id="dialog-title">Map key and glossary</h2><button class="x" aria-label="Close">${I.close}</button></div>${glossaryHTML()}`;
    dlg.querySelector('.x').onclick = () => dlg.close(); dlg.showModal(); dlg.scrollTop = 0; return;
  }
  set({ sheet: 'expanded' });
  setTimeout(() => { const d = document.getElementById('srcacc'); if (d) { d.open = true; d.scrollIntoView({ block: 'start', behavior: 'smooth' }); d.querySelector('summary')?.focus({ preventScroll: true }); } }, 350);
}
function toggleLayers(open) {
  const ov = $('#ov-layers'), show = open ?? ov.hidden;
  ov.hidden = !show; $('#c-layers').setAttribute('aria-expanded', String(show));
  if (show) { closePlace(); renderLayers(); ov.querySelector('.x').focus(); }
}
function renderLayers() {
  const cats = [...new Set(LAYERS.map((l) => l[0]))];
  $('#ov-layers').innerHTML = `<div class="ovh"><h2>Layers</h2><button class="x" aria-label="Close layers">${I.close}</button></div>
    <div class="lcat">Map type</div><div class="bases" role="group" aria-label="Map type">${BASE_OPTS.map(([k, n, th]) => `<button data-base="${k}" aria-pressed="${S.base === k}"><span class="th">${th}</span><span class="bn">${n}</span></button>`).join('')}</div>${S.base === 'chart' && !chartMissing() ? `<p class="note" id="l-chart">${depthLine()[0]}</p>` : ''}
    ${cats.map((c) => `<div class="lcat">${c}</div>` + LAYERS.filter((l) => l[0] === c).map(([, k, n, d]) => `<button class="lrow" role="switch" aria-checked="${!!S.layers[k]}" data-layer="${k}"><span class="lic2" aria-hidden="true">${layerIcon(k)}</span><span class="t"><b>${n}</b><small>${d}</small></span><span class="sw" aria-hidden="true"></span></button>`).join('')).join('')}
    <button class="linkrow" id="l-key"><span>Map key and glossary</span>${I.chev}</button>
    <button class="btn" id="l-reset" style="margin-top:12px">Reset to defaults</button>`;
  const ov = $('#ov-layers');
  ov.querySelector('.x').onclick = () => toggleLayers(false);
  ov.querySelectorAll('[data-layer]').forEach((b) => (b.onclick = () => set({ layers: { ...S.layers, [b.dataset.layer]: !S.layers[b.dataset.layer] } })));
  ov.querySelectorAll('[data-base]').forEach((b) => (b.onclick = () => { set({ base: b.dataset.base }); toggleLayers(false); $('#c-layers').focus(); }));
  ov.querySelector('#l-reset').onclick = () => set({ layers: { ...DEFAULT_LAYER_STATE }, base: 'standard' });
  ov.querySelector('#l-key').onclick = () => { toggleLayers(false); openGlossary(); };
}

// ---------- data station overlay: latest Actual readings ----------
function openStation(o) {
  if (!o) return; toggleLayers(false); S.place = null; S.station = o; ensureObs(o); renderStation(); lowerForCard();
}
function renderStation() {
  const o = S.station, ov = $('#ov-place'); if (!o) return;
  const r = S.obsLatest[o.id], at = (t) => timeLabel(t);
  const rows = [];
  if (r && !r.error) {
    if (r.cur) rows.push(['Current (measured)', `${r.cur.kt.toFixed(1)} kt toward ${card(r.cur.dir)} ${Math.round(r.cur.dir)}°`, at(r.cur.t)]);
    if (r.wl) rows.push(['Water level', `${r.wl.ft.toFixed(1)} ft above MLLW`, at(r.wl.t)]);
    if (r.wind) { const u = windU(), k = (v) => Math.round(UNITS.wind === 'mph' ? v * 1.150779 : v); rows.push(['Wind', `${k(r.wind.kt)} ${u} from ${card(r.wind.dir)}${r.wind.gust != null ? ` · G${k(r.wind.gust)}` : ''}`, at(r.wind.t)]); }
    if (r.air) rows.push(['Air temp', `${Math.round(r.air.f)}°F`, at(r.air.t)]);
    if (r.water) rows.push(['Water temp', `${Math.round(r.water.f)}°F`, at(r.water.t)]);
  }
  const kinds = [o.wl && 'Water level', (o.wl || o.met) && 'Weather', o.cur && 'Real-time current meter'].filter(Boolean).join(' · ');
  ov.innerHTML = `<div class="ovh"><h2>${esc(shortName(o.name))}</h2><button class="x" aria-label="Close ${esc(shortName(o.name))}">${I.close}</button></div>
    <p class="meta">NOAA data station ${esc(o.id)} · ${kinds}</p>
    ${!r ? '<p class="sub">Loading the latest readings…</p>' : r.error ? '<p class="sub">The latest readings could not be loaded.</p>' : rows.length ? `<table class="obs"><tbody>${rows.map(([a, b, c]) => `<tr><th scope="row">${a}</th><td>${b}</td><td class="t">${c}</td></tr>`).join('')}</tbody></table>` : '<p class="sub">No reading in the last 3 hours.</p>'}
    <p class="sub" style="margin:8px 0 10px">Actual · Point · NOAA CO-OPS measurements, preliminary and not quality controlled. A missing value is not zero.</p>
    <div class="acts"><button class="btn" data-a="cond">Show conditions</button></div>`;
  ov.hidden = false;
  ov.querySelector('.x').onclick = closePlace;
  // one button, as on a place card (owner, Dec 29): the sheet it opens has the tide height with everything else
  ov.querySelector('[data-a=cond]').onclick = () => { closePlace(); set({ focus: { kind: 'water', id: o.id, name: shortName(o.name), sub: `NOAA data station ${o.id}`, lat: o.lat, lon: o.lon }, sheet: S.sheet === 'map' ? 'partial' : S.sheet }); };
}

// ---------- place overlay ----------
// Place cards carry no verification line for now (owner, Dec 29). The status stays in the data, and a place whose
// access has changed or closed still says so.
function verifyLine(p) {
  const v = VERIFY[p.id];
  return v && /changed|unavailable/i.test(v.status || '') ? `<div class="cond"><b>Changed or unavailable:</b> access may no longer be as described.</div>` : '';
}
// One card for everyone, whatever was picked on the first screen (owner, Dec 29): the kind of place, its water and borough,
// and one button. Nothing here sets a launch or measures from one; Route and Trip get their own flow, designed end to end.
function openPlace(p) {
  if (!p) return; toggleLayers(false); S.place = p; const ov = $('#ov-place');
  const tn = placeTypeName(p);
  ov.innerHTML = `<div class="ovh"><h2 id="ov-place-t">${esc(p.officialName || p.name)}</h2><button class="x" aria-label="Close ${esc(p.name)}">${I.close}</button></div>
    <p class="meta">${tn} · ${esc(p.waterway)} · ${esc(p.borough)}</p>
    ${verifyLine(p)}
    ${p.condition ? `<div class="cond"><b>Condition:</b> ${esc(p.condition)}</div>` : ''}
    ${p.access ? `<div class="cond"><b>Access:</b> ${esc(p.access)}</div>` : ''}
    <p class="desc">${esc(p.desc)}</p><p class="sub" style="margin:-4px 0 10px">${esc(p.manager ? 'Managed by ' + p.manager + '. ' : '')}Confirm access and conditions before you go.</p>
    <div class="acts"><button class="btn" data-a="cond">Show conditions</button></div>`;
  ov.hidden = false; set({ place: p }); lowerForCard();
  ov.querySelector('.x').onclick = closePlace;
  ov.querySelector('[data-a=cond]').onclick = () => { closePlace(); set({ focus: { kind: 'place', id: p.id, name: p.name, sub: `${p.waterway} · ${p.borough}`, lat: p.lat, lon: p.lon }, sheet: S.sheet === 'map' ? 'partial' : S.sheet }); };
  ov.querySelector('.x').focus();
}
// On a phone the sheet lowers to its smallest size while a place or station card is open, so the two never overlap,
// and returns to the size it had when the card closes (owner, Dec 28). Raising the sheet by hand closes the card.
let sheetBefore = null;
function lowerForCard() { if (innerWidth >= 900 || S.sheet === 'map') return; if (sheetBefore == null) sheetBefore = S.sheet; set({ sheet: 'map' }); }
function closePlace() {
  const back = sheetBefore; sheetBefore = null;
  $('#ov-place').hidden = true; S.station = null; if (S.place) set({ place: null });
  if (back && S.sheet === 'map') set({ sheet: back });
  viewSoon();
}

// ---------- date dialog: month by month, 12 months ahead (decision, Dec 18). NOAA publishes tide and current
// predictions a year out; NWS weather covers the next 7 days. ----------
const fMonth = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', month: 'long', year: 'numeric' });
function openDate(page) {
  const dlg = $('#dlg'), noon = (i) => dayStart(i) + 12 * HOUR;
  const mk = (i) => { const q = parts(noon(i)); return q.year * 12 + q.month - 1; };
  const first = mk(0), last = mk(DAYS_TIDE);
  if (page == null) page = mk(S.day);
  page = Math.max(first, Math.min(last, page));
  const days = []; for (let i = 0; i <= DAYS_TIDE; i++) if (mk(i) === page) days.push(i);
  const lead = (() => { const q = parts(noon(days[0])); return new Date(Date.UTC(q.year, q.month - 1, q.day)).getUTCDay(); })(); // weekday of the first shown day
  dlg.innerHTML = `<div class="ovh"><h2 id="dialog-title">Choose a date</h2><button class="x" aria-label="Close">${I.close}</button></div>
    <div class="calnav"><button class="mprev" aria-label="Previous month" ${page <= first ? 'disabled' : ''}>${I.down}</button><b>${fMonth.format(noon(days[0]))}</b><button class="mnext" aria-label="Next month" ${page >= last ? 'disabled' : ''}>${I.down}</button></div>
    <div class="calgrid">${['S', 'M', 'T', 'W', 'T', 'F', 'S'].map((x) => `<span class="w">${x}</span>`).join('')}${'<span></span>'.repeat(lead)}${days.map((i) => { const t = noon(i); return `<button data-d="${i}" aria-pressed="${S.day === i}" aria-label="${dateLong(t)}${i >= DAYS_WEATHER ? ', tides and currents only' : ''}">${parts(t).day}</button>`; }).join('')}</div>
    <p class="sub calnote">Tides and currents: 12 months ahead. Weather: next 7 days.</p>
    <button class="btn" id="cal-today" style="width:100%">Today</button>`;
  dlg.querySelector('.x').onclick = () => dlg.close();
  dlg.querySelector('.mprev').onclick = () => openDate(page - 1);
  dlg.querySelector('.mnext').onclick = () => openDate(page + 1);
  dlg.querySelector('#cal-today').onclick = () => { dlg.close(); set({ day: 0, t: null, exact: false }); };
  dlg.querySelectorAll('[data-d]').forEach((b) => { b.at = noon(+b.dataset.d); }); // the date itself: the calendar can stay open past midnight
  dlg.querySelectorAll('[data-d]').forEach((b) => (b.onclick = () => { dlg.close(); set({ day: dayOf(b.at), t: null, exact: false }); }));
  if (!dlg.open) dlg.showModal();
  (dlg.querySelector('[aria-pressed=true]') || dlg.querySelector('.calnav b'))?.focus?.({ focusVisible: false });
}
// ⓘ on each Explore section (decision, Dec 19): what the numbers are and where they come from; terms in the Glossary.
const SECTION_INFO = {
  tidal: ['About Tidal', [
    'Current: NOAA predictions for the current station named under the chart. Flood flows in from the sea, Ebb flows out, and Slack is the turn between them. Max Flood and Max Ebb are the strongest predicted flow of each flood and each ebb.',
    'Predictions come from the tide cycle alone. Wind, river flow and rain can shift the timing and speed on the day.',
    'Between stations, arrows show the NOAA harbor model. Near a station the two can differ in timing.',
    'Tide Height: NOAA predicted water level above MLLW, the average of the lower low tides.']],
  weather: ['About Weather', [
    'Wind: earlier hours of today are measured on the water at the nearest NOAA station that reports; later hours are the NWS forecast. Hours or gusts a station did not measure use the forecast.',
    'Feels like is the NWS apparent temperature: how cold or warm it feels with wind chill or humidity.',
    'Today\'s high and low cover the whole day: hours before the forecast begins use temperatures measured at the nearest NWS station.',
    'Wind is named by the direction it comes from. A gust is a short burst above the steady wind; G15 means gusts to 15 kt.',
    'Weather: the NWS forecast for this 2.5 km grid square. Day and night icons follow this place\'s sunrise and sunset.',
    'Precipitation: rain now is NOAA radar at this place. The next 36 hours are NOAA\'s hourly blend for each launch, and later hours the NWS forecast. A dash means no value, not zero.']],
  swell: ['About Swell & Waves', [
    'The NWS marine forecast is for the zone that covers this water, written by NWS forecasters in New York. It gives one range for the whole zone, so sheltered water near the shore is often calmer.',
    'Height is the significant wave height: the average of the highest third of waves. Some waves are taller.',
    'Ocean swell at the harbor entrance is the latest measurement at buoy 44065. It loses most of its height before it reaches sheltered water, so it is context, not conditions at your launch.',
    'Wave Energy (kJ) is the energy in one wavelength per metre of wave crest, from height and period. It is a deep-water figure, so in shallow harbor water it reads high. In the marine forecast it shows only where NWS gives a wave detail with a period; when it lists more than one wave train, their energy is added.']],
};
function sectionInfo(k) {
  const [t, ps] = SECTION_INFO[k] || []; if (!t) return;
  const dlg = $('#dlg');
  dlg.innerHTML = `<div class="ovh"><h2 id="dialog-title">${t}</h2><button class="x" aria-label="Close">${I.close}</button></div>${ps.map((x) => `<p class="sub">${esc(x)}</p>`).join('')}
    <button class="linkrow" id="i-gl"><span>Map key and glossary</span>${I.chev}</button>`;
  dlg.querySelector('.x').onclick = () => dlg.close();
  dlg.querySelector('#i-gl').onclick = () => { dlg.close(); openGlossary(); };
  dlg.showModal();
}
function marineInfo() {
  // What the ⓘ must explain (Marine Activity spec, Dec 19): sources, method, coverage, reporting delays, limitations.
  const dlg = $('#dlg');
  dlg.innerHTML = `<div class="ovh"><h2 id="dialog-title">About Marine Activity</h2><button class="x" aria-label="Close">${I.close}</button></div>
    <p class="sub"><b>In this test:</b> vessel numbers are sample values that show how the card works. They are not real reports. Notices nearby are real.</p>
    <p class="sub"><b>Vessels reported:</b> unique vessels reporting by AIS in the named waterway over the last 15 minutes. Ferries are a subset of that total, and the vessel types add up to it.</p>
    <p class="sub"><b>Coverage and delays:</b> AIS reaches the app with a delay of a few minutes, and coverage varies by waterway. Many small craft, including kayaks, do not carry AIS, and some vessels transmit only now and then.</p>
    <p class="sub"><b>Ferries:</b> counted from AIS reports. Published ferry schedules are planned service, not observed vessels, and are never counted as traffic.</p>
    <p class="sub"><b>Notices nearby:</b> NWS marine alerts for water within ${NEAR_MI} miles of this place, or for the nearest NWS marine zone where none is that close, and US Coast Guard notices within ${NEAR_MI} miles, in a straight line: safety zones, buoys and lights, and bridges. The Marine notices list it opens shows the same ones, says when each source was last checked, and holds the rest of the region.</p>
    <p class="sub">No reports does not mean no vessels. Counts are not a safety rating, and the app never predicts where vessels will be.</p>`;
  dlg.querySelector('.x').onclick = () => dlg.close(); dlg.showModal();
}


// ---------- map handlers ----------
onMap('station', (s) => { closePlace(); set({ focus: { kind: 'station', id: s.id, name: shortName(s.name), sub: `NOAA current station ${s.id}`, lat: s.lat, lon: s.lon }, sheet: S.sheet === 'map' ? 'partial' : S.sheet }); });
onMap('tide', (t) => { closePlace(); set({ focus: { kind: 'tide', id: t.id, name: shortName(t.name), sub: `NOAA tide station ${t.id}`, lat: t.lat, lon: t.lon }, sheet: S.sheet === 'map' ? 'partial' : S.sheet }); });
onMap('place', (p) => openPlace(p));
onMap('data', (o) => openStation(o));
/** Your place is only where the map starts (owner, Dec 27). With nothing tapped, the sheet follows the water in the middle of the map
 *  once it has stood still for a moment: its name, a launch or landing nearby, and its readings. Something tapped stays until something
 *  else is tapped or the arrow button is pressed. Near the reference the sheet is the reference's again. With no place chosen yet, the
 *  sheet follows only once the map is zoomed in, and asks again when it is zoomed out. */
onMap('view', (pt) => {
  if (S.focus || S.place || S.station) return;
  if (hasPlace() ? nm(pt, S.ref) <= 0.3 : getMap().getZoom() < FOLLOW_ZOOM) { if (S.view || S.unseen) set({ view: null, unseen: false }); return; }
  if (S.view && nm(pt, S.view) < 0.1) { if (S.unseen) set({ unseen: false }); return; } // the same water still: nothing to ask for again
  set({ unseen: false, view: { kind: 'view', id: 'v' + pt.lat.toFixed(4) + pt.lon.toFixed(4), ...nameWater(pt), lat: pt.lat, lon: pt.lon } });
});
const nearWater = (pt) => PLACES.filter((x) => x.type === 'launch' || x.type === 'landing').map((x) => ({ x, d: nm(pt, x) })).sort((a, b) => a.d - b.d)[0];
/** No water in the middle of the map to read, or not yet. The sheet keeps its place, and says so once that place is not on the map you see:
 *  its readings must never pass for the water in front of you (Alpine, Dec 28). */
onMap('noView', () => { if (S.focus || S.place || S.station || asking()) return; const unseen = !inSight(loc()); if (unseen !== S.unseen) set({ unseen }); });
/** The water's own name, the same whether you moved the map there or tapped it, in this order: a small named cove or inlet within
 *  0.2 nmi; the waterway of a launch or landing within 0.6 nmi; a river whose middle runs within 0.4 nmi; a larger bay on the map within
 *  2.5 nmi; a cove or inlet within 1.5 nmi; a river within 1 nmi; else "Open water". */
function waterName(pt, near) {
  const wn = waterNames(pt);
  return wn.small && wn.small.d <= 0.2 ? wn.small.name : near && near.d <= 0.6 ? near.x.waterway.split(',')[0] : wn.river && wn.river.d <= 0.4 ? wn.river.name : wn.large ? wn.large.name : wn.small && wn.small.d <= 1.5 ? wn.small.name : wn.river ? wn.river.name : 'Open water';
}
/** For the water in the middle of the map: its name, and the nearest launch or landing within 1 nmi, without the kind of dock or ramp it is. */
function nameWater(pt) {
  const near = nearWater(pt), name = waterName(pt, near);
  return { name, sub: near && near.d <= 1 ? 'Near ' + near.x.name.replace(/ (public access|rowing|kayak|canoe)?\s*(dock|launch|boat ramp|boat launch|boat landing)$/i, '') : coordLabel(pt.lat, pt.lon) };
}
onMap('water', (pt) => {
  if (!$('#loc-note').hidden) { closeNote(); return; } // a tap beside it puts it away, as for the cards
  if (!$('#ov-place').hidden || !$('#ov-layers').hidden) { closePlace(); toggleLayers(false); return; }
  if (!pt) return; // well inland: nothing is selected, and the sheet stays as it was
  // Named by place, not by station (decision, Dec 18): a launch or landing within 0.3 nmi ("Off Valentino Pier"), else the water's own
  // name. The coordinates always sit on the second line.
  const near = nearWater(pt), name = near && near.d <= 0.3 ? 'Off ' + near.x.name : waterName(pt, near);
  set({ focus: { kind: 'water', id: 'w' + pt.lat.toFixed(4) + pt.lon.toFixed(4), name, sub: `Area reading · ${coordLabel(pt.lat, pt.lon)}`, lat: pt.lat, lon: pt.lon, model: pt.model || null }, sheet: S.sheet === 'map' ? 'partial' : S.sheet });
});
onMap('rotate', (b) => { const n = $('#needle'); if (n) n.setAttribute('transform', `rotate(${-b} 16 16)`); });

// ---------- data for the inspected location and day ----------
let lastKey = '';
function loadForLoc() {
  if (asking()) { lastKey = ''; return; } // nothing is asked for a place nobody chose
  const p = loc(), key = `${p.lat},${p.lon},${dayStart()},${!!S.cst},${!!S.tst}`;
  if (key === lastKey) return; lastKey = key;
  ensureWx(p); ensureWaves(p);
  const st = primaryStation(p); if (st) ensureCurrent(st, dayStart());
  const nt = nearestTide(p); if (nt) ensureTide(nt.s.id, dayStart());
}

// ---------- connection status ----------
const net = closer(), DEPTH_SEEN = 'mwt14-depth-seen', NO_DEPTH_SEEN = 'mwt14-no-depth-seen';
/** What the chart's line says, by the middle of the map: outside the area our chart covers there are no depths, so it says that (owner, Dec 30). */
const depthLine = () => { const m = getMap(), c = m && m.getCenter(); return !c || inChart(c.lng, c.lat) ? ['Depths in feet at low water (MLLW)', DEPTH_SEEN] : ['No chart depths here yet', NO_DEPTH_SEEN]; };
function renderNet() {
  const n = S.net, t = n.lastOk ? timeLabel(n.lastOk) : null, T = viewT(), cr = currentReading(T), wr = wxReading(T), far = tidalOnly();
  const tiles = asking() ? [] : [['Current', cr.failed], ['Wind', !far && wr.failed], ['Tide Height', tideReading(T).failed], ['Weather', !far && wr.failed]].filter((x) => x[1]).map((x) => x[0]); // while the sheet asks where, no reading is on screen
  const here = failedInView(), noList = S.currentIndexFailed && !S.cst && S.layers.currents, old = far || asking() ? null : wxOldSince(loc());
  const lists = [...(noList ? ['stations'] : []), ...(old ? ['old forecast'] : [])], keys = [...tiles, ...lists, ...here.map((s) => s.id)];
  // weather alerts and Coast Guard notices are not on the map, so nothing there would say that they are missing (owner, Dec 28)
  const al = alertsOut(), cg = S.cg === false ? 'none' : S.cg?.missing ? 'part' : null, warn = [...(al ? ['alerts ' + al] : []), ...(cg ? ['cg ' + cg] : [])]; keys.unshift(...warn);
  let m = missingText(tiles, here.map((s) => shortName(s.name)), noList, old && timeLabel(old), { alerts: al, since: al === 'late' ? timeLabel(S.alertsAt) : null, cg });
  if (n.offline) m = t ? `No connection. Showing data loaded at ${t}.` : 'No connection. Conditions load when you reconnect.';
  const show = net.show([...(n.offline ? ['offline'] : []), ...warn, ...tiles, ...lists, ...(S.cst || []).filter(goneToday).map((s) => s.id)], n.offline ? ['offline'] : keys);
  const el = $('#net'), html = show ? `<i aria-hidden="true"></i><span>${esc(m)}</span><button class="tx" aria-label="Close this notice">${I.close}</button>` : '';
  if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; } // only when it changes: it is read out, and the button must stay under the finger
  el.hidden = !show;
  // the chart's one line, until it is closed once on this device; it stays in Layers. Never together with the notice, which goes first
  const [line, seen] = depthLine(), d = $('#depth span'); if (d.textContent !== line) d.textContent = line;
  $('#depth').hidden = show || S.base !== 'chart' || chartStatus() !== 'ok' || lsGet(seen, false);
}
function closeTop(e, done) { const b = e.target.closest('.tx'); if (!b) return; const had = document.activeElement === b; done(); renderNet(); if (had) $('#c-layers').focus({ preventScroll: true }); emit(); }
$('#net').onclick = (e) => closeTop(e, () => net.close());
$('#depth .tx').innerHTML = I.close; $('#depth').onclick = (e) => closeTop(e, () => lsSet(depthLine()[1], true)); // each of the two lines closes on its own
const topLines = () => [$('#net').hidden, $('#depth').hidden, $('#depth span').textContent].join('|');
onMap('moved', () => { const was = topLines(), off = S.off; checkOff(); renderNet(); if (topLines() !== was || S.off !== off) emit(); });

// ---------- render loop ----------
let lastSheet = null, lastAsk = null, lastSeen = '', notedAt = S.ref;
on(() => {
  document.body.dataset.sheet = S.sheet;
  const ask = asking(); if (ask) document.body.dataset.ask = ''; else delete document.body.dataset.ask;
  // on a phone a raised sheet would sit under an open place or station card, so the card closes (decision, Dec 28)
  if (lastSheet === 'map' && S.sheet !== 'map' && innerWidth < 900 && !$('#ov-place').hidden) { sheetBefore = null; setTimeout(closePlace); }
  if (S.sheet !== lastSheet || ask !== lastAsk) { place(S.sheet); lastSheet = S.sheet; lastAsk = ask; }
  if (S.focus !== tapped || S.ref !== notedAt) closeNote(); notedAt = S.ref; checkOff(); // another place is picked: the message is no longer about what is on screen
  loadForLoc();
  const st = primaryStation(); if (st && S.cev[st.id] === undefined) ensureCurrent(st, dayStart());
  // a new date, or a forecast that failed, changes the full sheet even when the place and its data are the same
  const seen = dayStart(0) + '|' + wxGone(loc()), anew = seen !== lastSeen; lastSeen = seen;
  renderDock(); renderNet(); renderExpanded(anew); renderMap(); applyBase();
  renderRet();
  const al = alertsNow().length + cgNear(bellPlace()).near.length; $('#c-bell').innerHTML = I.bell + (al ? `<span class="badge">${al}</span>` : ''); $('#c-bell').setAttribute('aria-label', `Notifications${al ? ', ' + al + ' active' : ''}${S.alerts === false || alertsGap() || S.cg === false || S.cg?.missing ? ', some could not be loaded' : ''}`);
  const lc = Object.values(S.layers).filter(Boolean).length; $('#c-layers').innerHTML = I.layers + `<span class="count">${lc}</span>`; $('#c-layers').setAttribute('aria-label', `Layers, ${lc} on`);
  if (!$('#ov-layers').hidden) renderLayers();
  if (S.station && !$('#ov-place').hidden) renderStation();
  if (location.hash === '#diag') route();
  if (/^#notifications(-marine)?$/.test(location.hash)) renderNotices(false);
});

// Zones start and end by the clock, and a list grows old, with no new data: look again every 30 seconds.
setInterval(() => { if (document.visibilityState === 'visible') emit(); }, 30e3);

// ---------- boot ----------
initDock(actions); initExpanded(actions);
initSheet((state, vis) => { setPadding(vis); document.documentElement.style.setProperty('--sheet-now', (state === 'expanded' ? 0 : vis) + 'px'); setTimeout(() => getMap() && getMap().resize(), 340); if (state === 'expanded') renderExpanded(true); });
initMap((msg) => { const s = $('#map-status'); s.hidden = !msg; if (msg) s.innerHTML = `<strong>Map unavailable</strong>${esc(msg)}`; });
route();
place(S.sheet, false);
const openRef = (ref) => { closePlace(); toggleLayers(false); setRef(ref); openAt(ref); loadForLoc(); };
initIntro({ choose: openRef, skip: () => openRef(SKIPPED) });
openIntro();
loadStations(); loadOnce();
// NWS could-not-be-loaded messages: Refresh on the notices screens, Try again in the sheet
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-retry="nws"]'); if (!b) return;
  if (b.closest('#screen')) sayRefresh(refreshAlerts(), '.nhead.nws span,.res.nws'); else retryNws();
});
setInterval(() => { if (S.t == null) emit(); }, 60e3); // keep "Now" current
emit();

// Escape closes the open panel: Layers, or a place or station card (audit, Dec 18)
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape' || e.defaultPrevented) return;
  if (!$('#loc-note').hidden) { if (!$('#dlg').open) closeNote(true); return; } // with the steps open over it, only those close
  if (!$('#ov-layers').hidden) { toggleLayers(false); $('#c-layers').focus(); return; }
  if (!$('#ov-place').hidden) closePlace();
});
