// Which current arrows show their speed (owner, Dec 27; MWT-042). No map or page code here, so it can be tested alone.
// Rules, the same at every zoom and sheet size:
// 1. A NOAA station arrow is never hidden. With no room for its speed it is drawn small until there is room.
// 2. Speeds go in a fixed order wherever they fit: the selected arrow, the open place's station, NOAA's main (harmonic)
//    stations, the other stations, then the harbor model; within each, the one with the strongest predicted current first,
//    so the same speeds stay while you scrub. A speed never covers another arrow, another speed, a pin or a button.
// 3. Only the part of the map you can see counts, so nothing is placed under the sheet.
// 4. A harbor model arrow (an estimate) gives way: where it would crowd a station it is left out.
export const SMALL = 18; // px, an arrow without room for its speed
export const SIDES = ['below', 'above', 'right', 'left'];
const GAP = 3, PAD = 4, CROWD = 34;

/** How far a drawn shape reaches from its centre: pts in the -18..18 box, turned by rot degrees, drawn at size px. */
export function reach(pts, size, rot) {
  const a = (rot * Math.PI) / 180, k = size / 36;
  const xs = pts.map(([x, y]) => (x * Math.cos(a) - y * Math.sin(a)) * k), ys = pts.map(([x, y]) => (x * Math.sin(a) + y * Math.cos(a)) * k);
  return { l: Math.min(...xs), r: Math.max(...xs), t: Math.min(...ys), b: Math.max(...ys) };
}
/** Top-left corner of a w × h speed badge on a side of the shape, from the shape's centre. */
export function badgeAt(e, w, h, side) {
  if (side === 'above') return { x: -w / 2, y: e.t - GAP - h };
  if (side === 'right') return { x: e.r + GAP + 1, y: -h / 2 };
  if (side === 'left') return { x: e.l - GAP - 1 - w, y: -h / 2 };
  return { x: -w / 2, y: e.b + GAP };
}
const hit = (a, b, m) => a.l < b.r + m && a.r > b.l - m && a.t < b.b + m && a.b > b.t - m;

/** items, already in order: {id, model, top, full: {x, y}, small: {x, y}, ext: reach(), w, h}, positions in screen px.
 *  view: {l, t, r, b}, the visible map. blocked: rectangles speeds and arrows keep clear of (buttons, pins, notes).
 *  dry(rect): how much of a badge would sit off the water, 0 to 1. Returns a Map of id -> {full, off, side, seen}. */
export function planSpeeds({ items, view, blocked = [], dry = () => 0 }) {
  const out = new Map(), taken = [...blocked], inView = (p) => p.x > view.l && p.x < view.r && p.y > view.t && p.y < view.b;
  const seen = items.filter((o) => inView(o.full) || inView(o.small)), stations = seen.filter((o) => !o.model);
  for (const o of items) {
    if (!seen.includes(o)) { out.set(o.id, { full: true, off: false, side: 'below', seen: false }); continue; }
    const c = o.full, arrow = { l: c.x + o.ext.l, r: c.x + o.ext.r, t: c.y + o.ext.t, b: c.y + o.ext.b };
    const others = stations.filter((q) => q !== o && !(out.get(q.id) || {}).full);
    const covers = (r) => others.some((q) => q.small.x > r.l - SMALL / 2 && q.small.x < r.r + SMALL / 2 && q.small.y > r.t - SMALL / 2 && q.small.y < r.b + SMALL / 2);
    const sides = SIDES.map((side, i) => {
      const at = badgeAt(o.ext, o.w, o.h, side), r = { l: c.x + at.x, r: c.x + at.x + o.w, t: c.y + at.y, b: c.y + at.y + o.h };
      const inside = r.l >= view.l && r.r <= view.r && r.t >= view.t && r.b <= view.b, free = !taken.some((q) => hit(r, q, PAD)) && !covers(r);
      return { side, r, fits: inside && free, cost: (inside ? 0 : 4) + (free ? 0 : 2) + i / 100 };
    }).sort((a, z) => a.cost - z.cost);
    let best = null, land = 2; // of the sides that fit, the one with the most water under it
    const fit = () => { for (const s of sides) if (s.fits && land > 0) { const d = dry(s.r); if (d < land) { best = s; land = d; } } return best; };
    const whole = arrow.l >= view.l - 4 && arrow.r <= view.r + 4 && arrow.t >= view.t - 4 && arrow.b <= view.b;
    const room = whole && !taken.some((q) => hit(arrow, q, PAD)) && !stations.some((q) => q !== o && !out.has(q.id) && q.top && hit(arrow, { l: q.full.x + q.ext.l, r: q.full.x + q.ext.r, t: q.full.y + q.ext.t, b: q.full.y + q.ext.b }, PAD));
    if (o.top || (room && fit())) { // the selected arrow and the open place's station always show their speed
      const s = best || fit() || sides[0]; taken.push(arrow, s.r); out.set(o.id, { full: true, off: false, side: s.side, seen: true }); continue;
    }
    const p = o.small, crowded = o.model && (taken.some((q) => p.x > q.l - 12 && p.x < q.r + 12 && p.y > q.t - 12 && p.y < q.b + 12) || stations.some((q) => { const at = (out.get(q.id) || {}).full ? q.full : q.small; return Math.hypot(at.x - p.x, at.y - p.y) < CROWD; }));
    out.set(o.id, { full: false, off: !!crowded, side: 'below', seen: true });
  }
  return out;
}
