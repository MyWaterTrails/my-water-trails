// Choosing where the app starts: the place search, the station closest to a paddler, and the area kept on the phone.
// No DOM and no network here, so tests/places_test.mjs can check it alone.
import { nm, shortName } from './util.js';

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
/** A NOAA current station the app starts from by itself: it gives the readings, and nothing is selected (owner, Dec 29: "The nearest station
 *  provides data but is not selected"), so it has no ring and no launch is marked. */
export const refOfStation = (s) => ({ kind: 'station', id: s.id, name: shortName(s.name), sub: 'Nearest NOAA current station', lat: s.lat, lon: s.lon });
/** Where Skip opens (owner, Dec 28: "choose a station not a land based location as default such as Brooklyn Bridge"). A later visit with no
 *  area looked at before opens there too. The app picked it, not the user, so the bell still covers all New York City waters. */
export const SKIPPED = refOfStation({ id: 'NYH1920', name: 'Brooklyn Bridge', lat: 40.7060, lon: -73.9977 });
/** Whether the user has picked a launch, landing or waterway in this visit. It is never brought back on a later one (owner, Dec 29). */
export const isChosen = (r) => r.kind === 'place' || r.kind === 'waterway';
/** Zoomed in this far without a place chosen, the sheet follows the water in the middle of the map. */
export const FOLLOW_ZOOM = 12;
/** The station nearest a position, of those that have predictions; null while NOAA's list is not in. */
export const nearestStation = (stations, at, has = () => true) => (stations || []).filter(has).map((s) => ({ s, d: nm(at, s) })).sort((a, b) => a.d - b.d)[0]?.s || null;
/** Where "Use my location" opens: the nearest station, zoomed so that it and the paddler are both on the map. The map opens on the station,
 *  never on the paddler, so nothing that is asked for holds their position. Without NOAA's list: the water of the closest launch. */
export function refNearYou(station, you, launch) {
  if (!station) return { kind: 'area', id: 'area', name: launch.waterway.split(',')[0], sub: 'Near you', lat: launch.lat, lon: launch.lon };
  const fits = Math.log2((130 * 78271.5 * Math.cos((you.lat * Math.PI) / 180)) / Math.max(1, nm(you, station) * 1852));
  return { ...refOfStation(station), zoom: Math.max(10.5, Math.min(13.6, fits)) };
}
/** Whether this launch or landing is the one the user picked. The launch a whole waterway takes its readings from is not: it is never
 *  marked on the map (owner, Dec 28: "Do not mark a land based marker unless selected by the user"). */
export const isPicked = (r, p) => r.id === p.id && r.kind === 'place';
/** A picked place's own row in the search. */
export const refKey = (r) => (r.kind === 'waterway' ? 'waterway:' + r.name : r.id);
/** The area looked at last, as kept on the phone, and back: NOAA's own station nearest to it, never a position, a launch or a tap. */
export const areaOf = (s) => ({ id: s.id, name: s.name, lat: s.lat, lon: s.lon });
export const refOfArea = (a) => (a && typeof a.id === 'string' && typeof a.name === 'string' && a.name && Number.isFinite(a.lat) && Number.isFinite(a.lon) ? refOfStation(a) : null);
/** Where distances and "within 5 miles of" are measured from. */
export const spotName = (r) => r.spot || r.name;

/** Farther than this from the closest launch counts as outside the app's area (15 miles). */
export const AREA_NM = 15 / 1.15078;
/** The launch closest to a position, with its distance in nautical miles. Shore stops are not launches. */
export const closestLaunch = (places, at) => places.filter((p) => p.type === 'launch').map((p) => ({ p, d: nm(at, p) })).sort((a, b) => a.d - b.d)[0];
