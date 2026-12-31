// Water with no NOAA depth on the Nautical Chart (owner's pick, Dec 27): the shallow blue with pale stripes, leaning the other way
// from the chart's restricted-area hatch. It is the street map's water, drawn under the chart, so it shows only where the chart has
// no depth. Our chart file covers New York Harbor, the Hudson up to Newburgh and Beacon, and Long Island Sound to Stamford. Beyond it NOAA does have depths that the
// file does not hold, so stripes there would be wrong: the street map's water tiles are cut to the chart before they are drawn.
/** Where the chart file has a chart, as boxes: west, south, east, north. The first is the harbor. Then the 15 Hudson charts and, in the
 *  last three, the 15 of western Long Island Sound. Each box is as large as it can be: they overlap, so the stripes show no seam where two charts meet. */
export const CHART_BOXES = [[-74.325, 40.425, -73.725, 40.95], [-73.95, 40.425, -73.875, 41.475], [-73.95, 41.025, -73.8, 41.25],
  [-74.025, 41.175, -73.8, 41.25], [-74.025, 41.175, -73.875, 41.475], [-74.025, 41.175, -73.95, 41.55],
  [-74.325, 40.8, -73.425, 40.95], [-73.725, 40.8, -73.425, 41.025], [-73.65, 40.8, -73.425, 41.1]];
/** Whether a point is in the area the chart file covers. Outside it the app has no depths to show. */
export const inChart = (lon, lat) => CHART_BOXES.some(([w, s, e, n]) => lon >= w && lon <= e && lat >= s && lat <= n);
const OUTER = [-74.325, 40.425, -73.425, 41.55]; // all of them together, as in the chart file's own header
const PROTO = 'mwtwater';

// --- the few parts of the vector tile format that cutting needs (Mapbox Vector Tile 2.1, protocol buffers) ---
function* fields(b, i, end) {
  const varint = () => { let r = 0, s = 0, c; do { c = b[i++]; r += (c & 127) * 2 ** s; s += 7; } while (c > 127); return r; };
  while (i < end) {
    const from = i, tag = varint(), no = Math.floor(tag / 8), wire = tag & 7; let a = i, z;
    if (wire === 0) { const v = varint(); yield { no, v, from, to: i }; continue; }
    if (wire === 2) { const n = varint(); a = i; z = i + n; } else z = i + (wire === 1 ? 8 : 4);
    i = z; yield { no, a, z, from, to: z };
  }
}
const push = (o, v) => { while (v > 127) { o.push((v % 128) + 128); v = Math.floor(v / 128); } o.push(v); };
const block = (o, no, body) => { push(o, no * 8 + 2); push(o, body.length); for (const x of body) o.push(x); };
function rings(b, a, z) {
  const n = []; let v = 0, s = 0; for (let i = a; i < z; i++) { v += (b[i] & 127) * 2 ** s; if (b[i] > 127) s += 7; else { n.push(v); v = 0; s = 0; } }
  const out = []; let x = 0, y = 0, r = null; const zig = (q) => (q % 2 ? -(q + 1) / 2 : q / 2);
  for (let i = 0; i < n.length;) { const cmd = n[i] & 7, k = n[i++] >>> 3; if (cmd === 7) continue; for (let j = 0; j < k; j++) { x += zig(n[i++]); y += zig(n[i++]); if (cmd === 1) out.push(r = [[x, y]]); else r.push([x, y]); } }
  return out;
}
/** One ring cut to a rectangle, side by side (Sutherland and Hodgman). */
export function cutRing(r, [x0, y0, x1, y1]) {
  for (const [k, lim, sign] of [[0, x0, 1], [0, x1, -1], [1, y0, 1], [1, y1, -1]]) {
    const out = [], inside = (p) => (p[k] - lim) * sign >= 0;
    for (let i = 0; i < r.length; i++) { const p = r[(i + r.length - 1) % r.length], q = r[i], a = inside(p), b = inside(q); if (a !== b) { const f = (lim - p[k]) / (q[k] - p[k]), o = 1 - k, e = []; e[k] = lim; e[o] = Math.round(p[o] + f * (q[o] - p[o])); out.push(e); } if (b) out.push(q); }
    r = out; if (r.length < 3) return null;
  }
  return r;
}
function geometry(list) {
  const g = []; let x = 0, y = 0; const zag = (v) => (v < 0 ? -v * 2 - 1 : v * 2), to = (p) => { push(g, zag(p[0] - x)); push(g, zag(p[1] - y)); [x, y] = p; };
  for (const r of list) { push(g, 9); to(r[0]); push(g, (r.length - 1) * 8 + 2); for (const p of r.slice(1)) to(p); push(g, 15); }
  return g;
}
/** The water layer of a street map tile, cut to the chart's boxes. Everything else in the tile is left out. */
export function cutTile(b, z, x, y, boxes = CHART_BOXES) {
  const n = 2 ** z, X = (lon) => ((lon + 180) / 360) * n - x, Y = (lat) => { const s = Math.sin((lat * Math.PI) / 180); return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n - y; };
  const none = new Uint8Array(0), PAD = 0.1; // tiles carry a margin around their own square
  const on = boxes.map(([w, s, e, t]) => [X(w), Y(t), X(e), Y(s)]).filter(([w, t, e, s]) => e > 0 && w < 1 && s > 0 && t < 1); // west, top, east, bottom
  if (!on.length) return none;
  const name = new TextDecoder();
  for (const L of fields(b, 0, b.length)) {
    if (L.no !== 3) continue;
    const parts = [...fields(b, L.a, L.z)], id = parts.find((f) => f.no === 1); if (!id || name.decode(b.subarray(id.a, id.z)) !== 'water') continue;
    if (on.some(([w, t, e, s]) => w <= -PAD && e >= 1 + PAD && t <= -PAD && s >= 1 + PAD)) return b.slice(L.from, L.to); // wholly inside
    const ext = (parts.find((f) => f.no === 5) || { v: 4096 }).v, rects = on.map((q) => q.map((v) => Math.round(Math.max(-1, Math.min(2, v)) * ext))), body = [];
    for (const f of parts) {
      if (f.no !== 2) { for (let i = f.from; i < f.to; i++) body.push(b[i]); continue; }
      const feat = [...fields(b, f.a, f.z)], geo = feat.find((q) => q.no === 4); if (!geo || (feat.find((q) => q.no === 3) || {}).v !== 3) continue;
      const all = rings(b, geo.a, geo.z);
      for (const rect of rects) {
        const cut = all.map((r) => cutRing(r, rect)).filter(Boolean); if (!cut.length) continue;
        const o = []; for (const q of feat) if (q.no !== 4) for (let i = q.from; i < q.to; i++) o.push(b[i]);
        block(o, 4, geometry(cut)); block(body, 2, o);
      }
    }
    const out = []; block(out, 3, body); return Uint8Array.from(out);
  }
  return none;
}

/** The rings of a tile's water layer, for the tests. */
export function waterRings(b) { const out = []; for (const L of fields(b, 0, b.length)) if (L.no === 3) for (const f of fields(b, L.a, L.z)) if (f.no === 2) for (const q of fields(b, f.a, f.z)) if (q.no === 4) out.push(...rings(b, q.a, q.z)); return out; }

/** Adds the source of cut water tiles. Returns its id, or null when the street map's own source is not there. */
export function noDepthSource(m) {
  const base = m.getSource('openmaptiles'), tpl = base && base.tiles && base.tiles[0]; if (!tpl) return null;
  if (!m.__mwtWater) {
    maplibregl.addProtocol(PROTO, async (p, ac) => {
      const url = p.url.slice(PROTO.length + 3), at = /\/(\d+)\/(\d+)\/(\d+)(?:\.\w+)?(?:\?.*)?$/.exec(url), r = await fetch(url, { signal: ac && ac.signal });
      if (!r.ok) throw new Error('street map water ' + r.status);
      return { data: cutTile(new Uint8Array(await r.arrayBuffer()), +at[1], +at[2], +at[3]).buffer };
    });
    m.__mwtWater = true;
  }
  if (!m.getSource('hc-water')) m.addSource('hc-water', { type: 'vector', tiles: [`${PROTO}://${tpl}`], minzoom: base.minzoom || 0, maxzoom: base.maxzoom || 14, bounds: OUTER });
  return 'hc-water';
}
/** The stripes wait until the chart around them has loaded, so deep water is never striped for a moment while you move the map. */
export function stripesAfterChart(m, layers, chartSource) {
  let shown = null;
  const look = () => { const on = !!m.getSource(chartSource) && m.isSourceLoaded(chartSource); if (on === shown) return; shown = on; for (const id of layers) if (m.getLayer(id)) m.setPaintProperty(id, 'fill-opacity', on ? 1 : 0); };
  for (const e of ['sourcedata', 'sourcedataloading', 'idle']) m.on(e, look);
  look();
}
/** Shallow blue with pale stripes from top left to bottom right. */
export function drawStripes(g, n) {
  g.fillStyle = '#7DB6E3'; g.fillRect(0, 0, n, n); g.strokeStyle = '#D3E8F6'; g.lineWidth = n * 0.2; g.beginPath();
  for (const k of [-1, 0, 1]) { g.moveTo(k * n - n, -n); g.lineTo(k * n + 2 * n, 2 * n); } g.stroke();
}
