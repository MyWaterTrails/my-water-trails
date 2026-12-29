// The intro screen (owner, Dec 27 and 28): "Where are you paddling?", answered with your location or a place you enter. It shows on the
// first visit only. After that the app opens around the area looked at last, with nothing selected (owner, Dec 29). The place's name on the sheet is plain text: opening the
// search from it was taken out (owner, Dec 28) until it works as it should, in a change of its own. Until then the search opens only while the sheet asks where.
// The app never picks a launch (owner, Dec 28: "Give users the choice"): Skip opens at a current station on the water, Brooklyn Bridge.
// One native dialog, so focus stays inside it, the page behind is out of reach, and Escape or the phone's Back button leaves it.
import { S, PLACES, placeCat, placeTypeName, asking, introDone, stationNear } from '../store.js';
import { searchPlaces, refOfPlace, refNearYou, refOfWaterway, closestLaunch, AREA_NM, refKey, isChosen } from '../places.js';
import { findYou, followYou } from '../you.js';
import { ART, LAND, artXY } from '../data/harborArt.js';
import { I } from '../icons.js';
import { $, esc, lsSet } from '../util.js';

const SEEN = 'mwt14-intro';
let dlg = null, act = null, step = 'ask', first = false, note = null, finding = null, typed = '';

// "for this site in your browser settings" is right while the app is a web page; a phone app needs its own words
const NOTES = {
  off: ['Location is off', 'To use it, allow location for this site in your browser settings.', 'targetOff'],
  lost: ['We couldn’t find you', 'Your phone didn’t give a clear location. You can also enter a place.', 'targetOff', true],
  far: ['You’re outside our area', 'My Water Trails covers New York City waters for now. Enter a place there to plan a trip.', 'target'],
};
const WAVES = '<svg viewBox="0 0 28 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M3 5.5c4-5 8-4 11-1s7 4 11-1M3 12.5c4-5 8-4 11-1s7 4 11-1M3 19.5c4-5 8-4 11-1s7 4 11-1"/></svg>';
const WATER = '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M2.5 9.5c3.4-4 6.4-3.2 9.5-.8s6.1 3.2 9.5-.8M2.5 16.5c3.4-4 6.4-3.2 9.5-.8s6.1 3.2 9.5-.8"/></svg>';
const art = () => `<svg class="art" viewBox="0 0 ${ART.w} ${ART.h}" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><path d="${LAND}"/>${PLACES.map(artXY).filter(([x, y]) => x > 0 && y > 0 && x < ART.w && y < ART.h).map(([x, y]) => `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.6"/>`).join('')}</svg>`;

export function initIntro(actions) {
  act = actions; dlg = $('#intro');
  dlg.addEventListener('cancel', (e) => { e.preventDefault(); back(); });
  dlg.addEventListener('close', () => { stop(); if (first) lsSet(SEEN, 1); first = false; });
  dlg.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.a === 'locate') locate();
    else if (b.dataset.a === 'enter') show('search');
    else if (b.dataset.a === 'back') back();
    else if (b.dataset.a === 'skip') skip();
    else if (b.dataset.a === 'clear') { typed = ''; const q = $('#in-q'); q.value = ''; list(); q.focus(); }
    else if (b.dataset.place) choose(refOfPlace(PLACES.find((p) => p.id === b.dataset.place)));
    else if (b.dataset.water) choose(refOfWaterway(searchPlaces(PLACES, '').waterways.find((w) => w.name === b.dataset.water)));
  });
}
/** On the first visit, over Explore. `?intro` in the address shows it again, for testing. A link to another screen goes there first. */
export function openIntro() {
  const again = new URLSearchParams(location.search).has('intro');
  if (!again && introDone()) return;
  if (!dlg.showModal || (location.hash && location.hash !== '#explore')) return;
  first = true; open('ask');
}
export function openSearch() { stop(); first = false; open('search'); }
function open(s) { note = null; typed = ''; step = s; if (!dlg.open) dlg.showModal(); show(s); }
function back() { stop(); if (step === 'search' && first) show('ask'); else if (step === 'ask') skip(); else dlg.close(); }
/** Leaving the question unanswered, with Skip, Escape or the phone's Back button: a current station on the water, not a launch. */
function skip() { stop(); dlg.close(); act.skip(); }
function stop() { if (finding) { const f = finding; finding = null; f.stop(); } }
function choose(ref) { stop(); act.choose(ref); if (dlg.open) dlg.close(); const h = $('#loc-h'); if (h.offsetParent) h.focus({ preventScroll: true, focusVisible: false }); } // the place's name, so a screen reader says where the app has opened

async function locate() {
  if (finding) return;
  note = null; const mine = finding = findYou(); draw(); const r = await near(await mine.done);
  if (finding !== mine) return; finding = null; // left while the phone was looking: nothing opens by itself
  if (arrived(r)) return;
  draw(); $('#in-note')?.focus();
}
/** "Use my location" on the sheet, while it asks. The question's own screen opens only to say why it did not work. */
export async function locateHere(busy) {
  if (finding) return;
  note = null; const mine = finding = findYou(); busy(true); const r = await near(await mine.done); busy(false);
  if (finding !== mine) return; finding = null;
  if (!asking() || arrived(r)) return; // a place was chosen meanwhile: it stays
  const why = note; first = true; open('ask'); note = why; draw(); $('#in-note')?.focus();
}
const near = async (r) => (r.you ? { ...r, station: await stationNear(r.you) } : r);
/** Opens at the station nearest to a position the phone gave, with no launch picked for the paddler. False when they are outside the app's
 *  area, with the message in `note`. */
function arrived(r) {
  if (r.you) {
    const c = closestLaunch(PLACES, r.you);
    if (c.d <= AREA_NM) { followYou(r.you); choose(refNearYou(r.station, r.you, c.p)); return true; }
    note = 'far';
  } else note = r.error;
  return false;
}

const noteHTML = () => { const [t, text, icon, again] = NOTES[note]; return `<div class="in-note" id="in-note" tabindex="-1">${I[icon]}<div><b>${t}</b><p>${text}</p>${again ? '<button class="in-again" data-a="locate">Try again</button>' : ''}</div></div>`; };
/** The green button, or in its place the message about why it did not work. */
const locateHTML = (cls) => (note ? noteHTML() : `<button class="${cls}" data-a="locate" ${finding ? 'aria-disabled="true"' : ''}>${I.target}<span>${finding ? 'Finding you…' : 'Use my location'}</span></button>`);
function draw() {
  $('#in-live').textContent = finding ? 'Finding you…' : '';
  if (step === 'ask') { $('#in-loc').innerHTML = locateHTML('in-btn'); dlg.classList.toggle('noted', !!note); }
  else $('#in-loc').innerHTML = locateHTML('in-row loc');
}
function show(s) {
  step = s; dlg.dataset.step = s;
  if (s === 'ask') {
    dlg.innerHTML = `<div class="in-ask"><div class="in-art">${art()}</div><p class="in-brand">${WAVES}My Water Trails</p>
      <div class="in-body"><h1 id="in-t" tabindex="-1">Where are you <br>paddling?</h1><p class="in-sub">See the current, wind and tide there.</p>
      <div id="in-loc"></div><p class="vh" role="status" id="in-live"></p><button class="in-field" data-a="enter">${I.explore}<span>Enter a launch or waterway</span></button>
      <p class="in-priv">We don’t save or share your exact location.</p></div><button class="in-skip" data-a="skip">Skip to the map</button></div>`;
    draw(); $('#in-t').focus({ preventScroll: true });
  } else {
    dlg.innerHTML = `<div class="in-search"><h1 class="vh" id="in-t">Choose a place</h1><div class="in-bar"><button class="in-ic" data-a="back" aria-label="Back">${I.back}</button>
      <div class="in-q"><input id="in-q" type="text" inputmode="search" enterkeyhint="search" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="Enter a launch or waterway" aria-label="Enter a launch or waterway" aria-controls="in-list"><button class="in-ic" data-a="clear" aria-label="Clear" hidden>${I.clear}</button></div></div>
      <div class="in-scroll"><div id="in-loc"></div><p class="vh" role="status" id="in-live"></p><p class="vh" role="status" id="in-count"></p><div id="in-list"></div></div></div>`;
    const q = $('#in-q'); q.value = typed;
    q.addEventListener('input', () => { typed = q.value; list(); });
    // Search on the keyboard puts it away, to show the list. One result left is the one meant.
    q.addEventListener('keydown', (e) => {
      const rows = [...dlg.querySelectorAll('#in-list button')];
      if (e.key === 'Enter') { e.preventDefault(); if (typed.trim() && rows.length === 1) rows[0].click(); else q.blur(); }
      if (e.key === 'ArrowDown' && rows[0]) { e.preventDefault(); rows[0].focus(); }
    });
    draw(); list(); q.focus();
  }
}
function list() {
  const r = searchPlaces(PLACES, typed), n = r.waterways.length + r.places.length, now = isChosen(S.ref) && refKey(S.ref), cur = (k) => (k === now ? ' aria-current="true"' : '');
  $('#in-list').innerHTML = n ? `<ul>${r.waterways.map((w) => `<li><button class="in-row" data-water="${esc(w.name)}"${cur('waterway:' + w.name)}><span class="ri">${WATER}</span><span><b>${esc(w.name)}</b><small>Waterway · ${w.list.length} places</small></span></button></li>`).join('')}${r.places.map((p) => `<li><button class="in-row" data-place="${p.id}"${cur(p.id)}><span class="ri pmk place ${placeCat(p)}"><i></i></span><span><b>${esc(p.name)}</b><small>${placeTypeName(p)} · ${esc(p.borough)}</small></span></button></li>`).join('')}</ul>`
    : `<p class="in-none"><b>No match for “${esc(typed.trim())}”</b>Try the name of a launch, park or waterway in New York City. Street addresses don’t work here.</p>`;
  $('#in-count').textContent = typed.trim() ? (n ? `${n} result${n > 1 ? 's' : ''}` : 'No match') : '';
  dlg.querySelector('[data-a=clear]').hidden = !typed; dlg.querySelector('.in-scroll').scrollTop = 0;
}
// the phone's keyboard covers the end of the list: leave that much room under it
const kb = () => { const v = window.visualViewport; if (dlg) dlg.style.setProperty('--kb', Math.max(0, Math.round(innerHeight - v.height - v.offsetTop)) + 'px'); };
if (window.visualViewport) { visualViewport.addEventListener('resize', kb); visualViewport.addEventListener('scroll', kb); }
