// The paddler's own position, from the phone's GPS. Rules (owner, Dec 27 and 28):
// - asked for only after a tap on "Use my location", or on the map's button while it shows the target (owner, Dec 31);
// - kept only in this open page (S.you). It is never written to the phone's storage and never put in a request. The map opens on the
//   closest launch and every reading is asked for that launch;
// - the dot is shown only while the phone goes on giving a position.
import { S, emit } from './store.js';

const GOOD = 150, MOST = 1609, SETTLE = 6e3, WAIT = 20e3, SILENT = 40e3; // metres, milliseconds
const EVERY = 10e3, OLD = 60e3;
const read = (p) => ({ lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy || 0, at: Date.now() });

/** Asks the phone where the paddler is: {you}, or {error: 'off'} when location is off or declined, {error: 'rough'} when it was only good to a
 *  mile or worse, as with Precise Location off, {error: 'lost'} when no position came. The first answer is often rough, so a better one is given a
 *  few seconds to come. So is one after a first "not known": the phone goes on looking (Apple's advice). Some browsers never answer a question that
 *  was put away unanswered, so after SILENT the app stops waiting. */
export function findYou() {
  let stop = () => {};
  const done = new Promise((res) => {
    if (!navigator.geolocation) { res({ error: 'lost' }); return; }
    let best = null, timer = 0, over = false, id = null; const silent = setTimeout(() => settle(), SILENT);
    const end = (r) => { if (over) return; over = true; clearTimeout(timer); clearTimeout(silent); if (id != null) navigator.geolocation.clearWatch(id); res(r); };
    const settle = () => end(best && best.acc <= MOST ? { you: best } : { error: best ? 'rough' : 'lost' });
    stop = () => end({ error: 'stopped' });
    id = navigator.geolocation.watchPosition((p) => {
      const y = read(p); if (!best || y.acc <= best.acc) best = y;
      if (best.acc <= GOOD) settle(); else if (!timer) timer = setTimeout(settle, SETTLE);
    }, (e) => { if (e.code === 1) end({ error: 'off' }); else if (e.code === 3) settle(); else if (!timer) timer = setTimeout(settle, SETTLE); }, { enableHighAccuracy: true, timeout: WAIT, maximumAge: 30e3 });
    if (over) navigator.geolocation.clearWatch(id);
  });
  return { done, stop: () => stop() };
}

let on = false, timer = 0;
/** Keeps the dot where the paddler is while the app is in front. It goes away when the phone stops giving a position. */
export function followYou(you) { S.you = you; emit(); if (!on) { on = true; next(); } }
const lose = () => { if (S.you) { S.you = null; emit(); } };
function next(wait = EVERY) { clearTimeout(timer); if (on) timer = setTimeout(look, wait); }
function look() {
  if (!on || document.visibilityState !== 'visible') return; // goes on when the app is in front again
  navigator.geolocation.getCurrentPosition((p) => { const y = read(p); if (y.acc <= MOST) { S.you = y; emit(); } else if (!S.you || Date.now() - S.you.at > OLD) lose(); next(); },
    (e) => { if (e.code === 1) { on = false; lose(); return; } if (!S.you || Date.now() - S.you.at > OLD) lose(); next(); }, { enableHighAccuracy: true, timeout: WAIT, maximumAge: 5e3 });
}
document.addEventListener('visibilitychange', () => { if (!on || document.visibilityState !== 'visible') return; if (S.you && Date.now() - S.you.at > OLD) lose(); next(0); });
