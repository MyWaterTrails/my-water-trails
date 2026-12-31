// What the app says when it can't use your location: one set of messages for the intro screen, the sheet and the map's button (owner, Dec 31).
// Short, in Apple's and Google's own words for their settings (Location Services, Precise Location, Use location).
// A web page can't tell whether location is off for the phone, the browser or this site: all three come back as the same "no". Nor can it open
// the phone's settings: only installed apps have a supported link for that. So the steps are shown here instead, for the phone in use.
import { I } from '../icons.js';
import { $ } from '../util.js';

/** Why it did not work: title, what to do, icon, and what can be tapped. */
const NOTES = {
  off: ['Location is off', 'Allow location for this site in settings.', 'targetOff', ['how', 'enter']], // his own words, Dec 31
  rough: ['Location is approximate', 'Turn on Precise Location in settings.', 'target', ['how', 'enter']],
  lost: ['Location unavailable', 'Try outdoors, or enter a place.', 'targetOff', ['locate', 'enter']],
  far: ['You’re outside our area', 'We cover New York City waters for now.', 'target', ['enter']],
};
const ACTS = { how: 'How to turn it on', locate: 'Use my location', enter: 'Enter a place' };
/** without: buttons that are already on the screen the message is on. */
export function noteHTML(why, without = []) {
  const [title, text, icon, acts] = NOTES[why], show = acts.filter((a) => !without.includes(a));
  return `<div class="in-note" id="in-note" tabindex="-1">${I[icon]}<div><b>${title}</b><p>${text}</p>${show.length ? `<div class="in-acts">${show.map((a) => `<button data-a="${a}">${ACTS[a]}</button>`).join('')}</div>` : ''}</div></div>`;
}

/** The phone and browser in use, as far as the browser says. Every iPhone browser says which one it is; an app from the Home Screen has no page menu. */
export function device(ua = navigator.userAgent, touch = navigator.maxTouchPoints, home = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches) {
  const pad = /iPad/.test(ua) || (/Macintosh/.test(ua) && touch > 1);
  if (pad || /iPhone|iPod/.test(ua)) return { kind: 'apple', name: pad ? 'iPad' : 'iPhone', home, browser: /CriOS/.test(ua) ? 'Chrome' : /FxiOS/.test(ua) ? 'Firefox' : /EdgiOS/.test(ua) ? 'Edge' : 'Safari' };
  if (/Android/.test(ua)) return { kind: 'android', name: 'Android', home, browser: /SamsungBrowser/.test(ua) ? 'Samsung Internet' : /Firefox/.test(ua) ? 'Firefox' : /EdgA/.test(ua) ? 'Edge' : /; wv\)/.test(ua) ? '' : 'Chrome' };
  return { kind: 'computer', name: 'this computer', home, browser: '' };
}
const b = (s) => `<b>${s}</b>`, path = (...x) => x.map(b).join(', then ');
/** The steps, from Apple's and Google's help pages (read Dec 31, 2026): Apple 102647, Location Services and Precise Location; Google Search Help 179386
 *  for iPhone, "Safari Websites" and Safari's Website Settings; Android Help 3467281 and 6179507; Chrome Help 114662. */
export function steps(d) {
  if (d.kind === 'apple') return [
    `Open ${path('Settings', 'Privacy &amp; Security', 'Location Services')}. Turn it on.`,
    `Tap ${b(d.browser === 'Safari' ? 'Safari Websites' : d.browser)}. Choose ${b('While Using the App')} and turn on ${b('Precise Location')}.`,
    ...(d.home ? ['Close My Water Trails and open it again.'] : d.browser === 'Safari' ? [`In Safari, tap the page menu beside the web address, then ${path('Website Settings', 'Location')}. Choose ${b('Allow')}.`] : []),
  ];
  if (d.kind === 'android') return [
    `Open ${path('Settings', 'Location')}. Turn on ${b('Use location')}.`,
    `Touch and hold the ${d.browser || 'browser'} icon. Tap ${path('App info', 'Permissions', 'Location')}. Choose ${b('Allow only while using the app')} and turn on ${b('Use precise location')}.`,
    d.browser === 'Chrome' && !d.home ? `In Chrome, tap ${b('More')} (three dots), then ${path('Site controls', 'Permissions', 'Location')}. Allow it.` : 'In your browser’s settings for this site, allow location.',
  ];
  return ['Turn on location in your computer’s privacy settings.', 'In your browser’s settings for this site, allow location.'];
}
/** The steps in a window of their own, over whatever is open. */
export function howTo() {
  const d = device(), dlg = $('#dlg'), from = document.activeElement;
  dlg.innerHTML = `<div class="ovh"><h2 id="dialog-title">How to turn on location</h2><button class="x" aria-label="Close">${I.close}</button></div>
    <p class="how-for">On ${d.name}${d.browser && !d.home ? `, in ${d.browser}` : ''}</p>
    <ol class="how">${[...steps(d), 'Come back here and tap <b>Use my location</b>.'].map((s) => `<li>${s}</li>`).join('')}</ol>
    ${d.kind === 'computer' ? '' : `<p class="how-for">If this page opened inside another app, open it in ${d.browser || 'your browser'} first.</p>`}`;
  const close = () => dlg.close(); dlg.querySelector('.x').onclick = close;
  dlg.addEventListener('close', () => { if (from && from.isConnected) from.focus({ preventScroll: true }); }, { once: true });
  dlg.showModal(); dlg.scrollTop = 0;
}
