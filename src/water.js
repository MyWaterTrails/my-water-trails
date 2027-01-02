// Distances over water (owner, Dec 29: "Build the fixes"). A straight line picks a station on the Hudson for the Harlem River, and one in the
// ocean for Jamaica Bay, because it runs over land. Here the way goes from water to water only, on a small picture of where the water is
// (data/waterGrid.js, one cell for every 85 m or so, made from the street map's own water areas by tests/water_grid.py).
// No DOM and no network, so tests/water_test.mjs can check it alone.
import { nm } from './util.js';
import { GRID, ROWS } from './data/waterGrid.js';
import { ZONES, ZONE_ROWS } from './data/marineZones.js';
import { NAMES, NAME_ROWS } from './data/waterNames.js';
import { spotOf } from './data/arrowSpots.js';

const { s, w, dy, dx, ny, nx } = GRID, CELL = dy * 60; // a cell's height in nautical miles; its width is the same here, to 2 percent
let bits = null;
/** One row is written as the lengths of its runs, land first, two characters each, in base 64. */
function wet(r, c) {
  if (!bits) {
    bits = new Uint8Array(ny * nx); const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    ROWS.split('.').forEach((row, j) => { let at = j * nx, on = 0; for (let i = 0; i < row.length; i += 2) { const n = A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); if (on) bits.fill(1, at, at + n); at += n; on ^= 1; } });
  }
  return r >= 0 && c >= 0 && r < ny && c < nx && bits[r * nx + c] === 1;
}
const rc = (p) => [Math.floor((p.lat - s) / dy), Math.floor((p.lon - w) / dx)], mid = (r, c) => ({ lat: s + (r + 0.5) * dy, lon: w + (c + 0.5) * dx });
const inside = (p) => { const [r, c] = rc(p); return r >= 0 && c >= 0 && r < ny && c < nx; };
const RAD = Math.PI / 180, REACH = 6; // cells: a launch, a pier or NOAA's rounded position is at most this far from its water, about 500 m

/** The water cells a point belongs to: the nearest one, and any other that is as near to within one cell. */
function shore(p) {
  const [r, c] = rc(p), near = [];
  for (let i = -REACH; i <= REACH; i++) for (let j = -REACH; j <= REACH; j++) if (wet(r + i, c + j)) near.push({ r: r + i, c: c + j, d: nm(p, mid(r + i, c + j)) });
  const d0 = Math.min(...near.map((x) => x.d)); return near.filter((x) => x.d <= d0 + CELL * 0.75);
}
const shores = new Map(); // stations and harbor model cells are asked for again and again, and never move
function shoreOf(p) { const k = p.lat + ',' + p.lon; let s = shores.get(k); if (!s) { if (shores.size > 5000) shores.clear(); shores.set(k, s = shore(p)); } return s; }
/** How far it is over water from p to other points, in nautical miles, up to maxNm: gives a function that answers a number, or null when the
 *  water does not lead there. Where the way can't be known, off the picture's edge or on a lake or a point inland that the harbor doesn't reach, it is
 *  null too, never the straight line: water whose way is unknown gets no station, no wave forecast and no harbor model (Dec 30). */
const ways = new Map(); // the last few askings: one place is asked about for its current, its tide and its waves
export function overWater(p, maxNm) {
  const key = p.lat + ',' + p.lon + ',' + maxNm, had = ways.get(key); if (had) return had;
  const from = new Map(), n = Math.ceil(maxNm / CELL), steps = Array.from({ length: n * 5 + 2 * REACH * 5 }, () => []);
  // the way out from p, in fifths of a cell: 5 along a side, 7 across a corner, and never between two land cells that meet at a corner
  const put = (r, c, k) => { const id = r * nx + c, o = from.get(id); if (k < steps.length && (o === undefined || k < o)) { from.set(id, k); steps[k].push([r, c]); } };
  const own = inside(p) ? shore(p) : []; // none: off the picture, on a lake, or well inland
  for (const x of own) put(x.r, x.c, Math.round((x.d / CELL) * 5));
  for (let k = 0; k < steps.length; k++) for (const [r, c] of steps[k]) {
    if (from.get(r * nx + c) !== k) continue;
    const N = wet(r + 1, c), S = wet(r - 1, c), E = wet(r, c + 1), W = wet(r, c - 1);
    if (N) put(r + 1, c, k + 5); if (S) put(r - 1, c, k + 5); if (E) put(r, c + 1, k + 5); if (W) put(r, c - 1, k + 5);
    if ((N || E) && wet(r + 1, c + 1)) put(r + 1, c + 1, k + 7); if ((N || W) && wet(r + 1, c - 1)) put(r + 1, c - 1, k + 7);
    if ((S || E) && wet(r - 1, c + 1)) put(r - 1, c + 1, k + 7); if ((S || W) && wet(r - 1, c - 1)) put(r - 1, c - 1, k + 7);
  }
  const to = (q) => {
    const straight = nm(p, q); if (straight > maxNm || !own.length || !inside(q)) return null;
    let best = null; for (const x of shoreOf(q)) { const k = from.get(x.r * nx + x.c); if (k !== undefined) { const d = (k / 5) * CELL + x.d; if (best === null || d < best) best = d; } }
    return best === null || best > maxNm ? null : Math.max(best, straight);
  };
  to.from = from;
  if (ways.size >= 8) ways.delete(ways.keys().next().value);
  ways.set(key, to); return to;
}
/** Whether a forecast cell stands for the water at p. A cell is one number for all the water in it, so two things must hold:
 *  - at least two thirds of its water is p's own, which p leads to over water. At Bay Breeze Park, on Jamaica Bay, NWS's cell is nearly all ocean off
 *    Rockaway, with waves of 4 ft (Dec 30). Where p leads to less than that, the cell may be about the other water;
 *  - its middle is on water that p leads to within maxNm. A cell whose middle is on land is too far to say, unless it is the one p itself is in (own),
 *    which is about p's shore wherever its middle falls.
 *  high, wide: the cell's size in nautical miles. Off the picture's edge none of this can be known, so the cell doesn't count. */
const MINE = 2 / 3;
export function cellFor(p, cell, maxNm, [high, wide], own = false) {
  if (!inside(cell)) return false;
  if (!own && (!wet(...rc(cell)) || overWater(p, maxNm)(cell) === null)) return false;
  const { from } = overWater(p, maxNm + Math.hypot(high, wide) / 2), [r, c] = rc(cell), h = Math.round(high / 2 / CELL), v = Math.round(wide / 2 / (dx * 60 * Math.cos(cell.lat * RAD)));
  let all = 0, mine = 0;
  for (let i = r - h; i <= r + h; i++) for (let j = c - v; j <= c + v; j++) if (wet(i, j)) { all++; if (from.has(i * nx + j)) mine++; }
  return all > 0 && mine >= all * MINE;
}
/** About where the middle of a neighboring forecast cell is: NWS's cells are 2.54 km on its own map of the country (Lambert, 95° W, 25° N), which near
 *  p is turned a few degrees and drawn a little too large. Good to about a tenth of a mile over two cells, and only used to leave out cells that can't
 *  count: the middle NWS gives with the forecast decides. */
const CONE = Math.sin(25 * RAD);
export function cellNear(p, dx, dy) {
  const turn = (p.lon + 95) * CONE * RAD, half = (lat) => Math.tan(Math.PI / 4 - (lat * RAD) / 2);
  const big = (Math.cos(25 * RAD) * (half(p.lat) / half(25)) ** CONE) / Math.cos(p.lat * RAD), nmi = 2.539703 / 1.852 / big;
  const east = (dx * Math.cos(turn) + dy * Math.sin(turn)) * nmi, north = (dy * Math.cos(turn) - dx * Math.sin(turn)) * nmi;
  return { lat: p.lat + north / 60, lon: p.lon + east / 60 / Math.cos(p.lat * RAD) };
}
/** The station nearest to p that p's own water leads to, over water, up to maxNm: {s, d}, or null. The one rule for tide stations everywhere. */
export function nearestByWater(stations, p, maxNm) {
  const near = (stations || []).filter((s) => nm(p, s) <= maxNm); if (!near.length) return null;
  const to = overWater(p, maxNm);
  return near.map((s) => ({ s, d: to(s) })).filter((x) => x.d !== null).sort((a, b) => a.d - b.d)[0] || null;
}
/** Current stations on the same water as p, nearest first: d is the distance over water, up to maxNm. NEAR_NM in a straight line is as far
 *  as a station speaks for a place, as before. A station stands where its arrow does. */
export const NEAR_NM = 1.5;
export function sameWater(stations, p, maxNm = 2.5) {
  const near = (stations || []).filter((s) => nm(p, s) <= NEAR_NM); if (!near.length) return [];
  const to = overWater(p, maxNm);
  return near.map((s) => { const [lon, lat] = spotOf(s); return { s, d: to({ lat, lon }) }; }).filter((x) => x.d !== null).sort((a, b) => a.d - b.d);
}
/** Whether p is on water that is known to lead to the harbor or the Sound. */
export const onWater = (p) => overWater(p, 1)(p) !== null;
let zones = null;
/** The NWS marine zone of a water cell: its place in ZONES, from 1, or 0 for water in none, such as the rivers. */
function zoneOf(id) {
  if (!zones) {
    wet(0, 0); zones = new Uint8Array(ny * nx); const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    ZONE_ROWS.split('.').forEach((row, j) => { let at = j * nx; for (let i = 0; i < row.length; i += 3) for (let z = A.indexOf(row[i]), n = A.indexOf(row[i + 1]) * 64 + A.indexOf(row[i + 2]); n; at++) if (bits[at]) { zones[at] = z; n--; } });
  }
  return zones[id];
}
let called = null;
/** What each water cell is called, as its place in NAMES. */
function calls() {
  if (!called) { wet(0, 0);
    called = new Uint16Array(ny * nx); const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    NAME_ROWS.split('.').forEach((row, j) => { let at = j * nx; for (let i = 0; i < row.length;) { const k = A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); let n = A.indexOf(row[i + 2]); i += 3; if (n > 47) { n = (n - 48) * 4096 + A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); i += 2; } for (; n; at++) if (bits[at]) { called[at] = k; n--; } } });
  }
  return called;
}
/** The name of the water at p: of the nearest water cell, as NOAA's charts name the area it is in (data/waterNames.js). '' where NOAA has no name for it or
 *  anything near it on the same water; null off the water picture, on a lake or well inland. The one rule for the name of any water (Jan 1). */
export function nameAt(p) { const own = inside(p) ? shore(p).sort((a, b) => a.d - b.d)[0] : null; return own ? NAMES[calls()[own.r * nx + own.c]] : null; }
/** The name of the water in a forecast cell, which is one number for all the water in it: the one that most of that water has. */
export function nameOfCell(cell, [high, wide]) {
  const [r, c] = rc(cell), h = Math.round(high / 2 / CELL), v = Math.round(wide / 2 / (dx * 60 * Math.cos(cell.lat * RAD))), n = new Map(), all = calls();
  for (let i = r - h; i <= r + h; i++) for (let j = c - v; j <= c + v; j++) if (wet(i, j)) { const k = all[i * nx + j]; n.set(k, (n.get(k) || 0) + 1); }
  return n.size ? NAMES[[...n].sort((a, b) => b[1] - a[1])[0][0]] : '';
}
/** The NWS marine zone nearest to p over water, up to maxNm: {id, name, dist}, dist 0 for water in the zone itself; null where none is that near, or the way
 *  isn't known; undefined outside the water map. The one rule for the marine forecast everywhere (owner, Dec 30). */
export function marineZoneOf(p, maxNm) {
  if (!inside(p)) return undefined;
  let k = Infinity, z = 0; for (const [id, n] of overWater(p, maxNm).from) if (n < k && zoneOf(id)) { k = n; z = zoneOf(id); }
  const dist = (k / 5) * CELL; return dist <= maxNm ? { ...ZONES[z - 1], dist } : null;
}
/** The harbor's water nearest to a position anywhere, such as a paddler's own on the street: the middle of the closest water cell, or null when there
 *  is none within about 20 miles. Only this first step, to the shore, is a straight line. not: tells which cells to leave out. */
const WALK = 400; // cells
export function shoreNearest(p, not = () => false) {
  const [r, c] = rc(p); let best = null, d = Infinity;
  for (let k = 0, end = WALK; k <= end; k++) for (let i = -k; i <= k; i++) for (let j = -k; j <= k; j += Math.abs(i) === k ? 1 : 2 * k || 1) {
    if (!wet(r + i, c + j) || not((r + i) * nx + c + j)) continue; const m = mid(r + i, c + j), n = nm(p, m); if (n < d) { if (!best) end = Math.min(WALK, Math.ceil(k * 1.45) + 1); best = m; d = n; }
  }
  return best;
}
/** The station nearest to a paddler: from the water closest to them, over the water, never across land (owner, Dec 30: "Waterways are not straight
 *  lines"). From the ocean beach at Riis Park that is Rockaway Point, not the bridge behind it in the inlet. Water that leads to no station within
 *  PADDLER_NM, such as a creek far up in New Jersey, is passed over for the next nearest. A station that speaks for the water there (sameWater, as
 *  the sheet has it) goes first. null: no water with a station is near. */
const PADDLER_NM = 12, TRIES = 8;
export function stationByWater(stations, p) {
  const at = (stations || []).map((s) => { const [lon, lat] = spotOf(s); return { id: s.id, lat, lon, s }; }), seen = [];
  for (let k = 0; k < TRIES; k++) {
    const from = shoreNearest(p, (id) => seen.some((w) => w.has(id))); if (!from) return null;
    const best = sameWater(stations, from)[0]?.s || nearestByWater(at, from, PADDLER_NM)?.s.s; if (best) return best;
    seen.push(overWater(from, PADDLER_NM).from);
  }
  return null;
}
