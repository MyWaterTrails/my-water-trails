// Shared helpers. All display times are New York local time (the NYC Harbor region), DST handled by Intl.
export const TZ = 'America/New_York';
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const HOUR = 3600e3, DAY = 864e5;

const fmt = (o) => new Intl.DateTimeFormat('en-US', { timeZone: TZ, ...o });
const fTime = fmt({ hour: 'numeric', minute: '2-digit' });
const fHour = fmt({ hour: 'numeric' });
const fWday = fmt({ weekday: 'short' });
const fWdayLong = fmt({ weekday: 'long', month: 'long', day: 'numeric' });
const fDate = fmt({ weekday: 'short', month: 'short', day: 'numeric' });
const fParts = fmt({ year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
export const timeLabel = (t) => fTime.format(t);
export const hourLabel = (t) => fHour.format(t).replace(' ', ' ');
export const weekday = (t) => fWday.format(t);
export const dateLabel = (t) => fDate.format(t);
export const dateLong = (t) => fWdayLong.format(t);
export function parts(t) { const o = {}; for (const p of fParts.formatToParts(t)) o[p.type] = +p.value || p.value; o.hour = o.hour % 24; return o; }
/** UTC ms of local midnight for the NY calendar day containing t, plus `addDays`. DST-safe. */
const tzOffset = (t) => { const p = parts(t); return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - Math.floor(t / 60e3) * 60e3; };
export function localMidnight(t, addDays = 0) {
  const p = parts(t);
  const wall = Date.UTC(p.year, p.month - 1, p.day + addDays);
  let u = wall - tzOffset(wall);
  u = wall - tzOffset(u);
  return u;
}
/** How long ago, in words: 12 min, 3 hr, 3 hr 20 min, 2 days. */
export function agoText(ms) {
  const m = Math.max(0, Math.round(ms / 60e3)), h = Math.floor(m / 60), d = Math.floor(h / 24);
  return d > 1 ? `${d} days` : h ? `${h} hr${m % 60 ? ` ${m % 60} min` : ''}` : `${m} min`;
}
export const floorHour = (t) => Math.floor(t / HOUR) * HOUR;

export const CARD = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
/** Feet with one decimal. A hair under the datum is 0.0, never -0.0. */
export const ft1 = (v) => (Math.abs(v) < 0.05 ? 0 : v).toFixed(1);
export const card = (d) => (d == null || !Number.isFinite(d) ? '' : CARD[Math.round((((d % 360) + 360) % 360) / 22.5) % 16]);
export const deg3 = (d) => String(Math.round(((d % 360) + 360) % 360)).padStart(3, '0') + '°';

/** nautical miles between {lat,lon} points */
export function nm(a, b) {
  const R = 3440.065, r = Math.PI / 180, dl = (b.lat - a.lat) * r, dn = (b.lon - a.lon) * r;
  const h = Math.sin(dl / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dn / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}
export const miles = (n) => n * 1.15078;
// Units: wind in knots by default (mph option); distance in miles by default (nautical miles or kilometers options). Saved per device.
export const UNITS = { wind: lsGet('mwt14-u-wind', 'kt'), dist: lsGet('mwt14-u-dist', 'mi') };
export function setUnits(k, v) { UNITS[k] = v; lsSet('mwt14-u-' + k, v); }
export const windU = () => (UNITS.wind === 'mph' ? 'mph' : 'kt');
/** Wind speed in the chosen unit from mph (NWS values are converted to mph on load). */
export const wv = (mph) => (mph == null ? null : UNITS.wind === 'mph' ? mph : mph / 1.150779);
export const distU = () => ({ mi: 'mi', nmi: 'nmi', km: 'km' }[UNITS.dist] || 'mi');
/** Distance in the chosen unit from nautical miles. */
export const dv = (n) => (UNITS.dist === 'nmi' ? n : UNITS.dist === 'km' ? n * 1.852 : miles(n));
export const fmtDist = (n) => (dv(n) < 0.1 ? 'under 0.1 ' + distU() : dv(n).toFixed(1) + ' ' + distU());
/** Visibility (NWS statute miles) in the chosen distance unit. */
export const visV = (mi) => (mi == null ? null : dv(mi / 1.15078));

/** Fetch JSON. opts.retries (default 0): try again after 1.5 s, then 4 s, when the request times out, the network
 *  drops or the server answers 429 or 5xx (NWS returns brief 500 and 503 errors under heavy load). A 4xx answer fails at once.
 *  opts.timeout (default 20 s) stops a request that hangs. Other opts pass to fetch. */
export async function getJSON(url, opts = {}) {
  const { retries = 0, timeout = 20e3, ...init } = opts, waits = [1500, 4000];
  for (let i = 0; ; i++) {
    const ac = new AbortController(), timer = setTimeout(() => ac.abort(), timeout);
    let r = null, err = null;
    try { r = await fetch(url, { ...init, signal: ac.signal }); } catch (e) { err = e; } finally { clearTimeout(timer); }
    if (r && r.ok) return r.json();
    const again = !r || r.status === 429 || r.status >= 500;
    if (!again || i >= retries) throw err || new Error(`${r.status} ${url.split('?')[0]}`);
    await new Promise((res) => setTimeout(res, waits[Math.min(i, waits.length - 1)]));
  }
}
/** sessionStorage cache with max age */
export function cached(key, maxMs, fn) {
  try { const c = JSON.parse(sessionStorage.getItem(key) || 'null'); if (c && Date.now() - c.at < maxMs) return Promise.resolve(c.d); } catch (e) {}
  return fn().then((d) => { try { sessionStorage.setItem(key, JSON.stringify({ at: Date.now(), d })); } catch (e) {} return d; });
}
/** The same for answers worth having when the app is opened again within their age: NOAA's predictions and the harbor model. They stay
 *  on the phone (IndexedDB, which has room for them), are read once at the start, and are thrown away when too old. Where the browser
 *  gives no such storage, or is slow to open it, `cached` does the work. */
const MAX_KEPT = 6 * HOUR;
let room = null; // Promise of {db, had} or null
function openRoom() {
  if (room) return room;
  return room = new Promise((done) => {
    if (typeof indexedDB === 'undefined') { done(null); return; }
    const slow = setTimeout(() => done(null), 700), no = () => { clearTimeout(slow); done(null); };
    try {
      const q = indexedDB.open('mwt14', 1);
      q.onupgradeneeded = () => q.result.createObjectStore('kept'); q.onerror = no; q.onblocked = no;
      q.onsuccess = () => { try {
        const db = q.result, had = new Map(), cur = db.transaction('kept', 'readwrite').objectStore('kept').openCursor();
        cur.onerror = no;
        cur.onsuccess = () => { const c = cur.result; if (!c) { clearTimeout(slow); done({ db, had }); return; } if (Date.now() - c.value.at < MAX_KEPT) had.set(c.key, c.value); else c.delete(); c.continue(); };
      } catch (e) { no(); } };
    } catch (e) { no(); }
  });
}
export async function kept(key, maxMs, fn) {
  const r = await openRoom(); if (!r) return cached(key, maxMs, fn);
  const c = r.had.get(key); if (c && Date.now() - c.at < maxMs) return c.d;
  const d = await fn(), v = { at: Date.now(), d }; if (Array.isArray(d) && !d.length) return d; // an empty answer is asked for again
  r.had.set(key, v);
  try { r.db.transaction('kept', 'readwrite').objectStore('kept').put(v, key); } catch (e) {}
  return d;
}
export function lsGet(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }
export function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

/** Short station name for labels: NOAA names like "Brooklyn Bridge, 0.1 mi SE of" or "The Narrows (depth 20 ft)" become "Brooklyn Bridge", "The Narrows". */
export function shortName(n) {
  let s = String(n || '').replace(/\s*\((?:depth|bin|\d)[^)]*\)\s*$/i, '').trim();
  const i = s.indexOf(',');
  if (i > 0 && /\d|\bmi(les?)?\b|\bnmi\b|\bof\b|\boff\b|\bentrance\b|\bnear\b/i.test(s.slice(i))) s = s.slice(0, i);
  return s.trim();
}
export const coordLabel = (lat, lon) => `${Math.abs(lat).toFixed(4)}° ${lat >= 0 ? 'N' : 'S'}, ${Math.abs(lon).toFixed(4)}° ${lon < 0 ? 'W' : 'E'}`;
