// Which current arrows show their speed (owner, Dec 27; MWT-042). No map or page code here, so it can be tested alone.
// Rules, the same at every zoom and sheet size:
// 1. A NOAA station arrow is never hidden. With no room for its speed it is drawn small until there is room.
//    The selected arrow and the open place's station try every seat around them first (SEATS), and go small like any
//    other only when every seat would cover something.
// 2. Speeds go in a fixed order wherever they fit: the selected arrow, the open place's station, NOAA's main (harmonic)
//    stations, the other stations, then the harbor model; within each, the one with the strongest predicted current first,
//    so the same speeds stay while you scrub. A speed never covers another arrow, another speed, a pin or a button.
//    One exception: soft pins (launches without a name, zoomed far out), where the harbor's speeds matter more. The selected
//    arrow and the open place's station keep clear of those too if any seat allows it.
// 3. Only the part of the map you can see counts, so nothing is placed under the sheet.
// 4. A harbor model arrow (an estimate) gives way: where it would crowd a station it is left out.
export const SMALL = 18; // px, an arrow without room for its speed
export const SIDES = ['below', 'above', 'right', 'left'];
/** More seats around the arrow, in degrees from straight below, for the selected arrow and the open place's station. */
export const SEATS = [30, -30, 60, -60, 120, -120, 150, -150, 15, -15, 45, -45, 75, -75, 105, -105, 135, -135, 165, -165].map((a) => 'at' + a);
const GAP = 0.5, PAD = 4, CROWD = 34; // GAP: px between an arrow's outline and its speed (owner, Dec 27: touching, or 1 px at most)

/** How far a drawn shape reaches from its centre: pts in the -18..18 box, turned by rot degrees, drawn at size px. */
export function reach(pts, size, rot) {
  const a = (rot * Math.PI) / 180, k = size / 36;
  const xs = pts.map(([x, y]) => (x * Math.cos(a) - y * Math.sin(a)) * k), ys = pts.map(([x, y]) => (x * Math.sin(a) + y * Math.cos(a)) * k);
  return { l: Math.min(...xs), r: Math.max(...xs), t: Math.min(...ys), b: Math.max(...ys), pts: xs.map((x, i) => [x, ys[i]]), line: 0.8 * k };
}
const toSeg = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], u = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy); };
const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
const meet = (a, b, c, d) => cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0;
/** Clear space between the drawn shape's outline and a pill-shaped badge with its top-left corner at x, y. */
export function badgeGap(e, w, h, x, y) {
  const r = h / 2, p = [x + r, y + r], q = [x + w - r, y + r]; let d = Infinity;
  e.pts.forEach((a, i) => { const b = e.pts[(i + 1) % e.pts.length]; d = meet(a, b, p, q) ? 0 : Math.min(d, toSeg(a, p, q), toSeg(b, p, q), toSeg(p, a, b), toSeg(q, a, b)); });
  return d - r - e.line;
}
/** Top-left corner of a w × h speed badge on a side of the shape, from the shape's centre. It slides in until it all but touches
 *  the arrow itself: a turned arrow has empty corners, so stopping at its outer box would leave a gap. */
const seats = new Map();
export function badgeAt(e, w, h, side) {
  const key = [e.l, e.t, e.r, e.b, w, h].map((v) => v.toFixed(2)).join() + side; if (seats.has(key)) return seats.get(key);
  const deg = { below: 0, right: 90, above: 180, left: -90 }[side] ?? parseFloat(side.slice(2)), dx = -Math.sin((deg * Math.PI) / 180), dy = -Math.cos((deg * Math.PI) / 180);
  let x = -dx * 90 - w / 2, y = -dy * 90 - h / 2;
  for (let n = 0; n < 400 && badgeGap(e, w, h, x + dx / 4, y + dy / 4) >= GAP; n++) { x += dx / 4; y += dy / 4; }
  if (seats.size > 4000) seats.clear();
  const at = { x, y }; seats.set(key, at); return at;
}
const hit = (a, b, m) => a.l < b.r + m && a.r > b.l - m && a.t < b.b + m && a.b > b.t - m;

/** items, already in order: {id, model, top, full: {x, y}, small: {x, y}, ext: reach(), w, h}, positions in screen px.
 *  view: {l, t, r, b}, the visible map. blocked: rectangles speeds and arrows keep clear of (buttons, pins, notes).
 *  hold, while the slider or the zoom is moving: a small arrow stays small, and a speed (had: its side) stays on its side if it can.
 *  dry(rect): how much of a badge would sit off the water, 0 to 1. Returns a Map of id -> {full, off, side, seen}. */
export function planSpeeds({ items, view, blocked = [], dry = () => 0, hold = false }) {
  const out = new Map(), soft = blocked.filter((q) => q.soft), taken = blocked.filter((q) => !q.soft), inView = (o, p) => p.x + o.ext.r > view.l && p.x + o.ext.l < view.r && p.y + o.ext.b > view.t && p.y + o.ext.t < view.b;
  const seen = items.filter((o) => inView(o, o.full) || inView(o, o.small)), stations = seen.filter((o) => !o.model);
  const box = (o) => ({ l: o.full.x + o.ext.l, r: o.full.x + o.ext.r, t: o.full.y + o.ext.t, b: o.full.y + o.ext.b }), tops = seen.filter((o) => o.top); for (const o of tops) o.box = box(o);
  const tucked = [], small = (o) => { const off = crowded(o); if (o.model && !off) tucked.push(o); out.set(o.id, { full: false, off, side: 'below', seen: true }); }; // small model arrows still on the map
  const crowded = (o) => { const p = o.small; return !!o.model && !o.top && (taken.some((q) => p.x > q.l - 12 && p.x < q.r + 12 && p.y > q.t - 12 && p.y < q.b + 12) || stations.some((q) => { const at = (out.get(q.id) || {}).full ? q.full : q.small; return Math.hypot(at.x - p.x, at.y - p.y) < CROWD; })); };
  for (const o of items) {
    if (!seen.includes(o)) { const far = o.full.x < view.l - 70 || o.full.x > view.r + 70 || o.full.y < view.t - 70 || o.full.y > view.b + 70; out.set(o.id, { full: far, off: false, side: 'below', seen: false }); continue; } // just outside: small, so no part of a speed is left at the edge
    const c = o.full, arrow = box(o);
    const others = stations.filter((q) => q !== o && !(out.get(q.id) || {}).full);
    const covers = (r) => [...others, ...tucked].some((q) => q.small.x > r.l - SMALL / 2 && q.small.x < r.r + SMALL / 2 && q.small.y > r.t - SMALL / 2 && q.small.y < r.b + SMALL / 2);
    if (hold && !o.had && !o.top) { small(o); continue; }
    const look = (list, clear) => list.map((side, i) => {
      const at = badgeAt(o.ext, o.w, o.h, side), r = { l: c.x + at.x, r: c.x + at.x + o.w, t: c.y + at.y, b: c.y + at.y + o.h };
      const inside = r.l >= view.l && r.r <= view.r && r.t >= view.t && r.b <= view.b, free = !taken.some((q) => hit(r, q, PAD)) && !(clear && soft.some((q) => hit(r, q, PAD))) && !covers(r) && !tops.some((q) => q !== o && hit(r, q.box, PAD));
      return { side, r, fits: inside && free, keep: hold && side === o.had };
    }).sort((a, z) => z.keep - a.keep);
    // of the sides that fit, the one with the most water under it
    const fit = (list, clear = false) => { let best = null, land = 2; for (const s of look(list, clear)) if (s.fits && land > 0) { const d = dry(s.r); if (d < land) { best = s; land = d; } } return best; };
    const whole = arrow.l >= view.l - 4 && arrow.r <= view.r + 4 && arrow.t >= view.t - 4 && arrow.b <= view.b;
    // a station too close to share the space is never put under this arrow
    const buried = others.some((q) => Math.hypot(q.small.x - c.x, q.small.y - c.y) < SMALL / 2);
    const room = whole && !buried && !taken.some((q) => hit(arrow, q, PAD)) && !tops.some((q) => q !== o && hit(arrow, q.box, PAD));
    // the selected arrow stays where it is even beside a pin, so only its speed has to find room
    const at = o.top ? c.x > view.l && c.x < view.r && c.y > view.t && c.y < view.b && (fit(SIDES, true) || fit(SEATS, true) || fit(SIDES) || fit(SEATS)) : room && fit(SIDES);
    if (at) { taken.push(arrow, at.r); out.set(o.id, { full: true, off: false, side: at.side, seen: true }); continue; }
    small(o);
  }
  return out;
}
