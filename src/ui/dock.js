// The dock: location header (Return to Reference lives on the map controls and the Expanded header, not here),
// the time row (live time label, desktop Play, date button, Now), a compact slider (today: now to 24 hours
// ahead; other days: the whole day) in 15-minute steps, and the four readings. Sizes and words of the partial sheet:
// owner, Dec 30 (the styles are under "partial sheet" in styles.css).
import { S, set, loc, viewT, dayStart, pred, tidalOnly, placeById, asking } from '../store.js';
import { currentReading, tideReading, wxReading } from '../reading.js';
import { AREA_NM } from '../places.js';
import { STEP } from '../day.js'; // 15-minute steps
import { slackName } from '../data/noaa.js';
import { I, wxIcon } from '../icons.js';
import { place as placeSheet } from './sheet.js';
import { $, esc, timeLabel, dateLabel, card, clamp, HOUR, parts, wv, windU, nm, fmtDist, ft1 } from '../util.js';

let playTimer = null;
const dash = '—';
const KNOB = 10; // half the slider's knob, in px

const EV_NAME = { slack: 'Slack', flood: 'Max Flood', ebb: 'Max Ebb' };
const ordinal = (n) => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
export const dateShort = (t) => { const p = parts(t); return `${MONTHS[p.month - 1]} ${ordinal(p.day)}`; };
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function initDock(actions) {
  const d = $('#dock');
  d.innerHTML = `
  <div class="locrow"><div class="nm"><h1 id="loc-h" tabindex="-1"><span id="loc-name"></span><span id="loc-ask" hidden>Where are you paddling?</span></h1><p id="loc-sub"></p></div></div>
  <div class="timerow"><output id="t-label" class="num" aria-live="polite"></output><span id="t-place"></span><span class="grow"></span>
    <button class="pill" id="play" aria-label="Play through the day">${I.play}</button>
    <button class="pill" id="t-date" aria-haspopup="dialog"><span></span></button>
    <button class="pill" id="t-now">Now</button></div>
  <div class="scrub" id="scrub"><div class="track"></div><div class="fill"></div><div class="thumb"></div>
    <input type="range" id="t-range" min="0" max="95" step="1" aria-label="Time of day"></div>
  <div class="readings partial-only" id="readings">
    <button class="reading" data-go="current"></button><button class="reading" data-go="wind"></button>
    <button class="reading" data-go="tide"></button><button class="reading" data-go="weather"></button></div>
  <div class="readings asks partial-only" id="asks" hidden><button class="ask pri" id="ask-loc">${I.target}<span>Use my location</span></button><button class="ask" id="ask-enter">${I.explore}<span>Enter a place</span></button></div><p class="vh" role="status" id="ask-live"></p>`;
  $('#ask-loc').onclick = () => actions.locate(askBusy); $('#ask-enter').onclick = () => actions.choosePlace();
  $('#t-now').onclick = () => { stopPlay(); set({ t: null, exact: false, day: 0 }); };
  $('#t-date').onclick = () => actions.openDate();
  $('#play').onclick = () => (playTimer ? stopPlay() : startPlay());
  for (const b of d.querySelectorAll('[data-go]')) b.onclick = () => actions.expandTo(b.dataset.go);
  const range = $('#t-range');
  range.addEventListener('input', () => { stopPlay(); toTime(sliderSpan().a + +range.value * STEP); });
  const scrub = $('#scrub');
  let drag = false;
  const at = (e) => { const r = scrub.getBoundingClientRect(), f = clamp((e.clientX - r.left - KNOB) / (r.width - 2 * KNOB), 0, 1), w = sliderSpan(); toTime(w.a + f * (w.b - w.a)); };
  scrub.addEventListener('pointerdown', (e) => {
    drag = true; scrub.classList.add('drag'); scrub.setPointerCapture(e.pointerId); stopPlay(); at(e); e.preventDefault(); e.stopPropagation();
  });
  scrub.addEventListener('pointermove', (e) => { if (drag) at(e); });
  for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) scrub.addEventListener(n, () => { drag = false; scrub.classList.remove('drag'); });
  const refit = () => { nameOnMap(); nameOnSheet(); fitReadings(); };
  addEventListener('resize', refit); document.fonts?.ready.then(refit);
  const seen = new ResizeObserver(refit); for (const q of ['.locrow .nm', '#scrub', '#readings']) seen.observe(d.querySelector(q)); // a hidden row has no width to fit to
}

/** A name that is too long for its line ends after a whole word, with "…"; a screen reader still hears all of it. `wide` says whether it is still too long. */
function cutName(e, name, wide) {
  e.textContent = name; if (!wide()) return;
  for (const words = name.split(' '); words.length > 1 && wide();) { words.pop(); e.textContent = words.join(' ').replace(/[\s,/&·-]+$/, '') + '…'; }
  e.innerHTML = `<span aria-hidden="true">${esc(e.textContent)}</span><span class="vh">${esc(name)}</span>`;
}
/** The place's name on the full map, on one line beside More, 24 px before it. */
let named = '';
function nameOnMap(name = asking() ? '' : loc().name) {
  const e = $('#t-place'), phone = innerWidth < 900 && $('#sheet').dataset.state === 'map', key = [name, phone && innerWidth, document.fonts?.status].join('|');
  if (key === named) return; named = key;
  e.style.maxWidth = ''; e.textContent = name; if (!phone || !name) return;
  const room = Math.floor($('#s-more span').getBoundingClientRect().left - 24 - e.getBoundingClientRect().left), wide = () => e.scrollWidth > room; e.style.maxWidth = `${room}px`;
  cutName(e, name, wide);
}
/** The top line of the partial sheet: the name alone, on one line. Small beside it, only what the name does not say: that it is a station, which
 *  launch a whole waterway is read at, or that the water is no longer on the map. The position, the waterway and the distance are on the full sheet. */
function besideName(p) {
  if (S.unseen && p !== S.focus) return 'Not in view';
  return p.kind === 'station' ? 'Current station' : p.kind === 'tide' ? 'Tide station' : /^Near /.test(p.sub) ? p.sub : '';
}
let topLine = '';
function nameOnSheet() {
  const row = $('.locrow .nm'), e = $('#loc-name'), sub = $('#loc-sub'), ask = asking(), p = loc(), beside = ask ? 'Choose a place to see its current, wind and tide.' : besideName(p), room = row.clientWidth;
  const key = [p.name, beside, ask, room, room && getComputedStyle(e).fontSize, document.fonts?.status].join('|'); if (key === topLine) return; topLine = key;
  const away = beside === 'Not in view'; sub.classList.toggle('away', away); sub.hidden = !beside; sub.textContent = beside; e.textContent = p.name; if (ask || !room) return;
  const w = (x) => x.getBoundingClientRect().width, left = () => room - w(e) - 8;
  if (away) return cutName(e, p.name, () => w(sub) > left() + 0.5);
  cutName(e, p.name, () => w(e) > room + 0.5);
  if (!beside || w(sub) <= left() + 0.5) return;
  if (beside === p.sub) cutName(sub, beside, () => w(sub) > left() + 0.5); // the launch the readings are for, as much of its name as fits
  if (w(sub) > left() + 0.5) sub.hidden = true;
}

/** The slider's span. Today: from now (far left) to 24 hours ahead, so an evening look still reaches tomorrow
 *  morning (decision, Dec 17, option B). Other days: midnight to midnight. */
export function sliderSpan() {
  if (S.day === 0) { const a = Math.floor(Date.now() / STEP) * STEP; return { a, b: a + 24 * HOUR, today: true }; }
  const a = dayStart(); return { a, b: dayStart(S.day + 1) - STEP, today: false };
}
/** Move to time t (raw ms), on the 15-minute step. (Decision, Dec 16: no event marks or snapping on the slider.)
 *  On today's slider the far left is Now. */
function toTime(raw) {
  const { a, b, today } = sliderSpan();
  const t = clamp(Math.round((raw - a) / STEP) * STEP + a, a, b);
  if (today && t <= a) { if (S.t != null || S.exact) set({ t: null, exact: false }); return; }
  if (t !== S.t || S.exact) set({ t, exact: false });
}
function startPlay() {
  $('#play').innerHTML = I.pause;
  playTimer = setInterval(() => { const { a, b } = sliderSpan(), cur = viewT(), next = (Math.floor((cur - a) / STEP) + 1) * STEP + a; if (next > b) return stopPlay(); set({ t: next, exact: false }); }, 250);
}
function stopPlay() { clearInterval(playTimer); playTimer = null; const p = $('#play'); if (p) p.innerHTML = I.play; }

/** The line under the place's name on the full sheet. While the phone gives your position, the starting launch or station says how far it is from you, in a straight line. */
export function subOf(p) {
  const l = p.kind === 'place' ? placeById[p.id]?.waterway : p.kind === 'station' && p.sub, d = S.you && p === S.ref && l ? nm(S.you, p) : null;
  const sub = d != null && d <= AREA_NM ? `${l} · ${fmtDist(d)} from you` : p.sub || '';
  return S.unseen && p !== S.focus ? 'Not in view' + (sub ? ' · ' + sub : '') : sub; // the map has moved on and shows no water to read
}
/** The sheet's own "Use my location" while the phone looks for the paddler. */
function askBusy(on) {
  const b = $('#ask-loc'), t = on ? 'Finding you…' : 'Use my location'; b.toggleAttribute('aria-disabled', on); if (on) b.setAttribute('aria-disabled', 'true');
  b.querySelector('span').textContent = t; $('#ask-live').textContent = on ? t : '';
}
export function renderDock() {
  const p = loc(), T = viewT(), ask = asking();
  // no place chosen: the question and two ways to answer, in the room the name and the readings have (owner, Dec 28)
  $('#loc-name').hidden = ask; $('#loc-ask').hidden = !ask; $('#readings').hidden = ask; $('#asks').hidden = !ask;
  nameOnMap(ask ? '' : p.name); nameOnSheet();
  // time row: live time label, date button, Now
  const now = S.t == null && S.day === 0, ex = S.exact && EV_NAME[S.exact];
  $('#t-label').textContent = timeLabel(T); // the tile below says Flood, Ebb or Slack; a screen reader hears a published event with its time
  $('#t-label').setAttribute('aria-label', (now ? 'Now, ' : ex ? 'Published ' + ex + ', ' : 'Showing ') + timeLabel(T));
  $('#t-now').setAttribute('aria-pressed', String(now)); $('#t-now').setAttribute('aria-label', now ? 'Showing now' : 'Return to now');
  // the date button follows the time shown, so it reads Dec 18th once today's slider passes midnight
  const shownDay = S.day === 0 && T >= dayStart(1) ? dayStart(1) : dayStart();
  $('#t-date span').textContent = dateShort(shownDay + 12 * HOUR);
  $('#t-date').setAttribute('aria-label', 'Choose date, ' + (S.day === 0 && shownDay === dayStart() ? 'today, ' : '') + dateLabel(shownDay + 12 * HOUR));
  // slider: today from now to 24 hours ahead, other days midnight to midnight; 15-minute steps
  const w = sliderSpan(), steps = Math.round((w.b - w.a) / STEP), range = $('#t-range');
  range.max = String(steps);
  const atNow = w.today && S.t == null; // Now is always the far left of today's slider
  const frac = atNow ? 0 : clamp((T - w.a) / (w.b - w.a), 0, 1);
  range.value = atNow ? 0 : Math.round(clamp((T - w.a) / STEP, 0, steps));
  range.setAttribute('aria-valuetext', `${dateLabel(T)} ${timeLabel(T)}${ex ? ', published ' + ex : ''}`);
  // the knob stays inside the track: its left edge on the track's start, its right edge on the track's end
  $('#scrub .thumb').style.left = $('#scrub .fill').style.width = frac ? `calc(${KNOB}px + (100% - ${2 * KNOB}px) * ${frac})` : `${KNOB}px`;
  if (!ask) renderReadings(T);
}

const arrow = (to) => `<svg class="arr" viewBox="0 0 24 24" style="transform:rotate(${Math.round(to) % 360}deg)" aria-hidden="true"><path d="M12 21V4M5 11l7-7 7 7" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
/** One tile: its name, the number with its unit, and a line under it. Only Weather has an icon, because only that one says something (owner, Dec 30). */
const shown = {};
function tile(k, label, v, c, { icon = '', say } = {}) {
  const b = $(`#readings [data-go=${k}]`), html = `<span class="lb">${icon}${label}</span><span class="v">${v}</span><span class="c">${c}</span>`;
  if (shown[k] !== html) b.innerHTML = shown[k] = html;
  b.setAttribute('aria-label', `${label} ${say || `${b.querySelector('.v').textContent}, ${b.querySelector('.c').textContent}`}. Open details`);
}
/** Why a tile has no number: NOAA or NWS did not answer, the answer is still to come, or there is none for this water or date. */
const why = (r, none) => (r.failed ? 'Unavailable' : r.loading ? 'Loading' : none);
let wind = null; // the wind on the tile: { speed, gust, dir }

function renderReadings(T) {
  const cr = currentReading(T), tr = tideReading(T), wr = wxReading(T), far = tidalOnly();
  // Current
  const c = cr.primary;
  if (c) {
    const slack = c.type === 'slack', v = slack ? '0' : c.kt < 0.05 ? '&lt;0.1' : c.kt.toFixed(1), name = slack ? slackName(cr.pred && cr.pred.events, c.event) : c.type ? (c.type === 'flood' ? 'Flood' : 'Ebb') : '';
    const modeled = c.src.kind === 'model' ? ', harbor model' : '';
    tile('current', 'Current', `${v}<small> kt</small>`, (slack || !Number.isFinite(c.dir) ? '' : arrow(c.dir)) + name, { say: `${slack ? '0' : c.kt < 0.05 ? 'less than 0.1' : v} kt, ${slack ? name : [name, Number.isFinite(c.dir) && `toward ${card(c.dir)}`].filter(Boolean).join(' ')}${modeled}` });
  } else tile('current', 'Current', dash, why(cr, 'No prediction'));
  // Wind
  wind = !far && wr.wind != null ? { speed: String(Math.round(wv(wr.wind))), gust: wr.gust != null && wr.gust > wr.wind + 1 ? `G${Math.round(wv(wr.gust))}` : '', dir: wr.dir } : null;
  if (!wind) tile('wind', 'Wind', dash, far ? 'Forecast to 7 days' : why(wr, 'No forecast'));
  // Tide Height
  if (tr.v) tile('tide', 'Tide Height', `${ft1(tr.v.h)}<small> ft</small>`, tr.v.rising ? 'Rising' : 'Falling');
  else tile('tide', 'Tide Height', dash, why(tr, 'No prediction'));
  // Weather: the icon is the forecast's words, and the line under the temperature the chance of rain or snow
  if (!far && wr.temp != null) {
    const chance = wr.pop == null ? '' : `${Math.round(wr.pop)}% precip`;
    tile('weather', 'Weather', `${Math.round(wr.temp)}°<small> F</small>`, chance || esc(wr.text || ''), { icon: wxIcon(wr.text, wr.day), say: [`${Math.round(wr.temp)}° F`, wr.text, chance && `${Math.round(wr.pop)}% chance of precipitation`].filter(Boolean).join(', ') });
  } else tile('weather', 'Weather', dash, far ? 'Forecast to 7 days' : why(wr, 'No forecast'));
  fitReadings();
}

/** Everything stays inside its tile, whatever the width, the text size or the reading:
 *  four tiles across, and two by two where the longest words do not fit four across;
 *  the wind's letters stay while the longest, "WNW 300°", fits, else its degrees alone;
 *  a gust that does not fit beside the speed stands under it, in place of the letters;
 *  a line too long for the tile takes two lines. */
const ruler = document.createElement('canvas').getContext('2d'), ICON = 19; // the weather icon with the space after it, in px
ruler.textRendering = 'geometricPrecision'; // parts of a pixel count here
function fitReadings() {
  const box = $('#readings'), W = $('#scrub').clientWidth, b = box.firstElementChild; if (!b.firstElementChild) return;
  const css = getComputedStyle(b), pad = parseFloat(css.paddingLeft) + parseFloat(css.paddingRight), fonts = { c: getComputedStyle(b.querySelector('.c')), v: getComputedStyle(b.querySelector('.v')) };
  const long = (t, f = 'c', weight) => { ruler.font = `${weight || fonts[f].fontWeight} ${fonts[f].fontSize} ${fonts[f].fontFamily}`; return ruler.measureText(t).width + 0.1; };
  const inner = (n) => (W ? (W - 2 - (n - 1)) / n - pad : Infinity), two = Math.max(long('Tide Height'), long('Unavailable'), long('100% precip'), long('Weather') + ICON) > inner(4), room = inner(two ? 2 : 4); // under the full sheet there is no width to fit to
  const ARROW = innerWidth < 390 ? 11 : 12; // with the space after it, in px
  if (W && box.classList.contains('two') !== two) { box.classList.toggle('two', two); if (S.sheet === 'partial') placeSheet('partial', false); } // the sheet is as high as its tiles
  if (wind) {
    const { speed, gust, dir } = wind, unit = ` ${windU()}`, beside = !gust || long(speed, 'v') + long(unit) + long(` ${gust}`, 'c', 600) <= room, known = Number.isFinite(dir), deg = known ? `${Math.round(dir) % 360}°` : '';
    const letters = known && beside && ARROW + long('WNW 300°') <= room ? card(dir) + ' ' : '';
    tile('wind', 'Wind', `${speed}<small>${unit}</small>${beside && gust ? `<b> ${gust}</b>` : ''}`, [known ? `<span class="wdir">${arrow(dir + 180)}${letters}${deg}</span>` : '', beside ? '' : gust].filter(Boolean).join(' '),
      { say: `${speed} ${windU()}${gust ? `, gusts ${gust.slice(1)}` : ''}${known ? `, from ${card(dir)}, ${Math.round(dir) % 360} degrees` : ''}` });
  }
  for (const t of box.children) { const e = t.querySelector('.c'); t.classList.toggle('long', long(e.textContent) + (e.querySelector('.arr') ? ARROW : 0) > room); }
}
