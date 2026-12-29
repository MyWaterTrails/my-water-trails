// Distances over water (owner, Dec 29: "Build the fixes"). A straight line picks a station on the Hudson for the Harlem River, and one in the
// ocean for Jamaica Bay, because it runs over land. Here the way goes from water to water only, on a small picture of where the water is
// (data/waterGrid.js, one cell for every 85 m or so, made from the street map's own water areas by tests/water_grid.py).
// No DOM and no network, so tests/water_test.mjs can check it alone.
import { nm } from './util.js';
import { GRID, ROWS } from './data/waterGrid.js';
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
const REACH = 6; // cells: a launch, a pier or NOAA's rounded position is at most this far from its water, about 500 m

/** The water cells a point belongs to: the nearest one, and any other that is as near to within one cell. */
function shore(p) {
  const [r, c] = rc(p), near = [];
  for (let i = -REACH; i <= REACH; i++) for (let j = -REACH; j <= REACH; j++) if (wet(r + i, c + j)) near.push({ r: r + i, c: c + j, d: nm(p, mid(r + i, c + j)) });
  const d0 = Math.min(...near.map((x) => x.d)); return near.filter((x) => x.d <= d0 + CELL * 0.75);
}
const shores = new Map(); // stations and harbor model cells are asked for again and again, and never move
function shoreOf(p) { const k = p.lat + ',' + p.lon; let s = shores.get(k); if (!s) { if (shores.size > 5000) shores.clear(); shores.set(k, s = shore(p)); } return s; }
/** How far it is over water from p to other points, in nautical miles, up to maxNm: gives a function that answers a number, or null when the
 *  water does not lead there. Outside the picture's area, and from a point well inland, the straight line counts. */
let last = null;
export function overWater(p, maxNm) {
  if (last && last.lat === p.lat && last.lon === p.lon && last.max === maxNm) return last.to;
  const from = new Map(), n = Math.ceil(maxNm / CELL), steps = Array.from({ length: n * 5 + 2 * REACH * 5 }, () => []);
  // the way out from p, in fifths of a cell: 5 along a side, 7 across a corner, and never between two land cells that meet at a corner
  const put = (r, c, k) => { const id = r * nx + c, o = from.get(id); if (k < steps.length && (o === undefined || k < o)) { from.set(id, k); steps[k].push([r, c]); } };
  const own = inside(p) ? shore(p) : []; // none: well inland, as someone using their own location can be
  for (const x of own) put(x.r, x.c, Math.round((x.d / CELL) * 5));
  for (let k = 0; k < steps.length; k++) for (const [r, c] of steps[k]) {
    if (from.get(r * nx + c) !== k) continue;
    const N = wet(r + 1, c), S = wet(r - 1, c), E = wet(r, c + 1), W = wet(r, c - 1);
    if (N) put(r + 1, c, k + 5); if (S) put(r - 1, c, k + 5); if (E) put(r, c + 1, k + 5); if (W) put(r, c - 1, k + 5);
    if ((N || E) && wet(r + 1, c + 1)) put(r + 1, c + 1, k + 7); if ((N || W) && wet(r + 1, c - 1)) put(r + 1, c - 1, k + 7);
    if ((S || E) && wet(r - 1, c + 1)) put(r - 1, c + 1, k + 7); if ((S || W) && wet(r - 1, c - 1)) put(r - 1, c - 1, k + 7);
  }
  const to = (q) => {
    const straight = nm(p, q); if (straight > maxNm) return null;
    if (!own.length || !inside(q)) return straight;
    let best = null; for (const x of shoreOf(q)) { const k = from.get(x.r * nx + x.c); if (k !== undefined) { const d = (k / 5) * CELL + x.d; if (best === null || d < best) best = d; } }
    return best === null || best > maxNm ? null : Math.max(best, straight);
  };
  last = { lat: p.lat, lon: p.lon, max: maxNm, to }; return to;
}
/** Current stations on the same water as p, nearest first: d is the distance over water, up to maxNm. NEAR_NM in a straight line is as far
 *  as a station speaks for a place, as before. A station stands where its arrow does. */
export const NEAR_NM = 1.5;
export function sameWater(stations, p, maxNm = 2.5) {
  const near = (stations || []).filter((s) => nm(p, s) <= NEAR_NM); if (!near.length) return [];
  const to = overWater(p, maxNm);
  return near.map((s) => { const [lon, lat] = spotOf(s); return { s, d: to({ lat, lon }) }; }).filter((x) => x.d !== null).sort((a, b) => a.d - b.d);
}
