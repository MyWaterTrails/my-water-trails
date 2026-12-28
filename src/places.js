// Choosing where the app starts: the place search, the closest launch to a paddler, and the starting place kept on the phone.
// No DOM and no network here, so tests/places_test.mjs can check it alone.
import { nm } from './util.js';

const norm = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f.'’]/g, '');
const words = (s) => norm(s).split(/[^a-z0-9]+/).filter(Boolean);
/** Written both ways in the list or by paddlers: St and Street, Ave and Avenue, Fort and Ft. */
const ALSO = { st: 'street', street: 'st', ave: 'avenue', avenue: 'ave', fort: 'ft', west: 'w', east: 'e', north: 'n', south: 's' };
/** How well what was typed fits a name: 0 not at all, 1 every word begins a word of it, 2 the name starts that way, 3 whole words. */
function fit(q, name) {
  const w = words(name), all = [...w, ...w.map((x) => ALSO[x]).filter(Boolean)]; if (!q.length || !q.every((t) => all.some((x) => x.startsWith(t)))) return 0;
  return q.every((t) => all.includes(t)) ? 3 : w[0].startsWith(q[0]) ? 2 : 1;
}

/** The waterways the places are on, each with its places from north to south. */
export function waterways(places) {
  const by = new Map(); for (const p of places) by.set(p.waterway, [...(by.get(p.waterway) || []), p]);
  return [...by].map(([name, list]) => ({ name, list: list.sort((a, b) => b.lat - a.lat) })).sort((a, b) => a.name.localeCompare(b.name));
}

/** What the search shows, best first: {waterways, places}. With nothing typed, all of them. A waterway brings its places with it. */
export function searchPlaces(places, typed) {
  const q = words(typed), ws = waterways(places), az = (a, b) => a.name.localeCompare(b.name, 'en', { numeric: true });
  if (!q.length) return norm(typed).trim() ? { waterways: [], places: [] } : { waterways: ws, places: [...places].sort(az) };
  const w = ws.map((x) => ({ x, f: fit(q, x.name) })).filter((o) => o.f).sort((a, b) => b.f - a.f).map((o) => o.x);
  const named = places.map((x) => ({ x, f: fit(q, x.name) })).filter((o) => o.f).sort((a, b) => b.f - a.f || az(a.x, b.x)).map((o) => o.x), seen = new Set(named);
  const add = (list) => { const out = list.filter((p) => !seen.has(p)); out.forEach((p) => seen.add(p)); return out; };
  const onWater = add(w.flatMap((x) => x.list));
  const near = add(places.filter((p) => fit(q, p.borough) || fit(q, `${p.name} ${p.waterway} ${p.borough}`)).sort(az));
  return { waterways: w, places: [...named, ...onWater, ...near] };
}

/** A launch as the starting place. */
export const refOfPlace = (p) => ({ kind: 'place', id: p.id, name: p.name, sub: `${p.waterway} · ${p.borough}`, lat: p.lat, lon: p.lon });
/** A whole waterway as the starting place. Conditions differ along a river, so its readings are for one real launch, the one nearest
 *  the others, and the sheet names it. It carries that launch's id, so everything kept by launch (rain, alerts) is that launch's. */
export function refOfWaterway(w) {
  const pool = w.list.some((p) => p.type === 'launch') ? w.list.filter((p) => p.type === 'launch') : w.list;
  const p = pool.map((a) => ({ a, d: pool.reduce((s, b) => s + nm(a, b), 0) })).sort((x, y) => x.d - y.d)[0].a;
  return { kind: 'waterway', id: p.id, name: w.name, sub: `Near ${p.name}`, spot: p.name, lat: p.lat, lon: p.lon, zoom: 12 };
}
/** The intro screen not answered yet, as after a link straight to another screen: the whole harbor, with nobody's launch picked for them
 *  (owner, Dec 28: "Give users the choice"). The map opens on its middle, zoomed out, and the sheet asks where. It is never kept, and no
 *  reading is ever asked for or shown for it. */
export const HARBOR = { kind: 'harbor', id: 'harbor', name: 'New York City waters', sub: '', lat: 40.70, lon: -73.965, zoom: 10 };
/** Where Skip opens (owner, Dec 28: "choose a station not a land based location as default such as Brooklyn Bridge"): NOAA's current station
 *  on the water there, with its readings. A later visit with no place chosen opens there too (owner, Dec 28). The app picked it, not the user,
 *  so no launch is marked, it is never kept as their place, and the bell still covers all New York City waters. */
export const SKIPPED = { kind: 'station', id: 'NYH1920', name: 'Brooklyn Bridge', sub: 'NOAA current station NYH1920', lat: 40.7060, lon: -73.9977 };
/** Whether the user has chosen a starting place. */
export const isChosen = (r) => r !== HARBOR && r !== SKIPPED;
/** Zoomed in this far without a place chosen, the sheet follows the water in the middle of the map. */
export const FOLLOW_ZOOM = 12;
/** The launch the app found closest to the paddler. They chose their location, not this launch. */
export const refNearYou = (p) => ({ ...refOfPlace(p), near: true });
/** Whether this launch or landing is the one the user picked. The launch a whole waterway takes its readings from, and the one closest to
 *  the paddler, are not: they are never marked on the map (owner, Dec 28: "Do not mark a land based marker unless selected by the user"). */
export const isPicked = (r, p) => r.id === p.id && r.kind !== 'waterway' && !r.near;
/** The starting place as kept on the phone, and back. Only a name from the app's own list is ever kept, never a position. */
export const refKey = (r) => (r.kind === 'waterway' ? 'waterway:' + r.name : r.near ? 'near:' + r.id : r.id);
export function refFromKey(key, places) {
  const s = String(key || ''), p = places.find((x) => x.id === s); if (p) return refOfPlace(p);
  const n = s.startsWith('near:') && places.find((x) => x.id === s.slice(5)); if (n) return refNearYou(n);
  const w = s.startsWith('waterway:') && waterways(places).find((x) => x.name === s.slice(9));
  return w ? refOfWaterway(w) : null;
}
/** Where distances and "within 5 miles of" are measured from. */
export const spotName = (r) => r.spot || r.name;

/** Farther than this from the closest launch counts as outside the app's area (15 miles). */
export const AREA_NM = 15 / 1.15078;
/** The launch closest to a position, with its distance in nautical miles. Shore stops are not launches. */
export const closestLaunch = (places, at) => places.filter((p) => p.type === 'launch').map((p) => ({ p, d: nm(at, p) })).sort((a, b) => a.d - b.d)[0];
