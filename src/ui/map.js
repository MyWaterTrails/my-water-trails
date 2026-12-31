// MapLibre map: OpenFreeMap basemap restyled to the MWT marine palette, current arrows (Option C), Slack markers,
// event-only station squares, tide stations, places by type, the reference, a tapped water point, spatial currents
// (harbor model vectors, a symbol layer).
import { S, emit, placeCat, placeTypeName, set, PLACES, pred, ensureCurrent, needsCurrent, awaiting, goneToday, noPredictions, loadState, viewT, primaryStation, dayStart } from '../store.js';
import { currentAt, slackName } from '../data/noaa.js';
import { modelAt } from '../data/model.js';
import { arrowG, slackBar, tideSquare, ARROW_PTS, BAR_PTS } from '../icons.js';
import { esc, card, nm, shortName } from '../util.js';
import { isPicked } from '../places.js';
import { cellsOnLand, spotOf, onIslet } from '../data/arrowSpots.js';
import { showChart } from './hybrid.js';
import { planSpeeds, reach, badgeAt, SMALL } from './speeds.js';

let map = null, ready = false, userMoved = false;
const markers = { model: new Map(), cur: new Map(), tide: new Map(), data: new Map(), place: new Map(), water: null, you: null };
const handlers = {};
export const getMap = () => map;
export const onMap = (name, fn) => { handlers[name] = fn; };

/** The street map in our colors, put into its style before anything is drawn, so its own colors never show, not even for a moment
 *  (owner, Dec 29: "an underlying map loaded first"). With Nautical Chart as the saved map, the wait for the chart looks like the chart's
 *  own street map, pale water and all; once the chart is there, or can't come, the street map underneath gets its Standard colors. */
const LOOK = {
  standard: { land: '#E5EAE5', water: '#306686', stream: '#306686', building: '#D0D9D7', edge: '#C3CFCC', park: '#C4D9C0', road: '#FFFFFF', casing: '#C3CECA', name: '#4F636B', halo: '#F7F7F2' },
  chart: { land: '#DAD9CA', water: '#D3E8F6', stream: '#A9CCE6', building: '#CBCABC', edge: '#BDBCAE', road: '#EEEDE6', casing: '#C3C2B4', name: '#2A2F32', halo: '#FFFFFF' },
};
function colored(style, look) {
  const c = LOOK[look], chart = look === 'chart';
  return { ...style, layers: style.layers.map((l) => {
    const src = l['source-layer'] || '', id = l.id.toLowerCase(), paint = {}, layout = {};
    if (l.type === 'background') paint['background-color'] = c.land;
    if (l.type === 'fill' && src === 'water') paint['fill-color'] = c.water;
    if (l.type === 'line' && src === 'waterway') paint['line-color'] = c.stream;
    if (l.type === 'fill' && src === 'building') { paint['fill-color'] = c.building; paint['fill-outline-color'] = c.edge; }
    if (l.type === 'fill-extrusion') layout.visibility = 'none';
    if (c.park && l.type === 'fill' && (src === 'park' || (src === 'landcover' && /grass|wood|forest|park/.test(id)))) paint['fill-color'] = c.park;
    if (l.type === 'line' && src === 'transportation' && /road|bridge|street|highway/.test(id)) paint['line-color'] = /casing|outline/.test(id) ? c.casing : c.road;
    if (l.type === 'symbol') {
      if (src === 'poi' || src === 'housenumber') layout.visibility = 'none';
      // water names sit on the water colour itself, so a light halo reads as a stroke; keep the halo the water colour
      if (src === 'water_name' || src === 'waterway') { if (chart) layout.visibility = 'none'; else { paint['text-color'] = '#E4F1F5'; paint['text-halo-color'] = c.water; paint['text-halo-width'] = 1; paint['text-halo-blur'] = 0; } }
      else if (src === 'place' || src === 'transportation_name') { if (chart && src !== 'place') layout.visibility = 'none'; paint['text-color'] = c.name; paint['text-halo-color'] = c.halo; paint['text-halo-width'] = 1.1; }
    }
    return { ...l, paint: { ...l.paint, ...paint }, layout: { ...l.layout, ...layout } };
  }) };
}
let waitLook = null; // the street map as it looks while the chart is on its way, and as it should look: [now, standard]
function ownColors(style) {
  try { const own = colored(style, 'standard'); waitLook = S.base === 'chart' ? [colored(style, 'chart'), own] : null; return waitLook ? waitLook[0] : own; } catch (e) { waitLook = null; return style; } // a map in other colors is better than no map
}
/** Gives the street map its Standard colors back after a start with Nautical Chart. */
function standardColors() {
  if (!waitLook || !map || !ready) return; const [now, own] = waitLook; waitLook = null;
  now.layers.forEach((l, i) => { const o = own.layers[i]; for (const [part, setIt] of [['paint', 'setPaintProperty'], ['layout', 'setLayoutProperty']]) for (const k of new Set([...Object.keys(l[part]), ...Object.keys(o[part])])) if (l[part][k] !== o[part][k]) try { map[setIt](l.id, k, o[part][k] ?? (k === 'visibility' ? 'visible' : undefined)); } catch (e) {} });
}

/** Spatial arrow image (decisions, Dec 18): thin open arrow, soft 0.9 px blur, drawn once at 2x.
 *  The blur is drawn as a shadow of an off-canvas copy, which every browser supports. */
function supArrowImage() {
  const c = document.createElement('canvas'), n = 40, k = 2; c.width = c.height = n; const x = c.getContext('2d');
  const OFF = 1000; x.shadowColor = '#F3F7F8'; x.shadowBlur = 0.9 * 2 * k; x.shadowOffsetX = OFF;
  x.strokeStyle = '#F3F7F8'; x.lineWidth = 1.4 * k; x.lineCap = 'round'; x.lineJoin = 'round';
  x.beginPath(); x.moveTo(20 - OFF, 33); x.lineTo(20 - OFF, 7); x.moveTo(13 - OFF, 15); x.lineTo(20 - OFF, 7); x.lineTo(27 - OFF, 15); x.stroke();
  return x.getImageData(0, 0, n, n);
}


/* Map selection (approved, Dec 21). One base map at a time; the Standard vector map stays loaded underneath,
 *  so water checks and arrow placement keep using its water geometry. Overlays sit above the imagery. */
// Each map type is one or more raster layers, drawn in order.
// Satellite, zoomed out (below zoom 13): one even photo, made by the European satellite Sentinel-2 on Sep 3, 2024, with no gaps and no seams, from
// north of Beacon to the ocean south of Sandy Hook to Bridgeport (EVEN). The federal aerial photos have none of the open water, and seams where days meet
// (owner, Dec 29: "The satellite images are buggy"). Beyond the even photo, or without it, the aerial photos show there as before ('far').
// Up close: USGS aerial photos everywhere (to source zoom 16), the even photo below them where they have a gap, and pieces of it above them ('patch'):
// over open water, with a soft edge around the gaps, and where the federal photo near Stamford is tinted blue. New York State's latest orthoimagery (about 12 inch pixels) on top where the state covers; 'jpgpng' is JPEG, and PNG only where part is clear, at 40% of the size.
// Nautical Chart: the MWT hybrid chart (NOAA ENC vector over a muted street map, src/ui/hybrid.js), not a raster.
export const EVEN_URL = 'https://pub-014c34f45785447d8ad5e16580431bc5.r2.dev/mwt-even-photo-nyc-hudson-sound-v1.pmtiles';
const EVEN = [-74.531, 40.179, -73.125, 41.508], CLOSE = 13, CREDIT = 'Contains modified Copernicus Sentinel data 2024';
export const BASES = {
  satellite: [
    { id: 'even', tiles: [`pmtiles://${EVEN_URL}/{z}/{x}/{y}`], maxzoom: 13, bounds: EVEN, attribution: CREDIT },
    { id: 'usgs', from: CLOSE, tiles: ['https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}'], maxzoom: 16 },
    ...[[-73.8, 40.86, -73.126, 41.25], [-74.31, 40.18, -73.126, 40.62]].map((bounds, i) => ({ id: `patch${i}`, from: CLOSE, tiles: [`pmtiles://${EVEN_URL}/{z}/{x}/{y}`], minzoom: 14, maxzoom: 14, bounds })), // the Sound; Lower Bay and the ocean
    { id: 'nys', from: CLOSE, tiles: ['https://orthos.its.ny.gov/arcgis/rest/services/wms/Latest/MapServer/export?bbox={bbox-epsg-3857}&bboxSR=3857&imageSR=3857&size=512,512&format=jpgpng&transparent=true&f=image'], tileSize: 512, minzoom: 13, maxzoom: 20 },
  ],
};
function addBase(k, b, before) {
  const id = `base-${k}-${b.id}`, { id: _, from, ...src } = b;
  map.addSource(id, { type: 'raster', tileSize: 256, ...src });
  map.addLayer({ id, type: 'raster', source: id, ...(from ? { minzoom: from } : {}), layout: { visibility: 'none' } }, before);
}
function addBases() {
  if (window.pmtiles && !map.__mwtPmt) maplibregl.addProtocol('pmtiles', (map.__mwtPmt = new pmtiles.Protocol()).tile);
  for (const [k, list] of Object.entries(BASES)) for (const b of list) addBase(k, b, 'sup');
  map.addLayer({ id: 'base-satellite-far', type: 'raster', source: 'base-satellite-usgs', maxzoom: CLOSE, layout: { visibility: 'none' } }, EVEN_ID);
  map.on('move', far);
  map.on('error', (e) => { if (e.sourceId === EVEN_ID && !evenAgain) { evenLost = true; far(); evenAgain = setTimeout(retryEven, 15e3); } });
  map.on('sourcedata', (e) => { if (evenLost && e.sourceId === EVEN_ID && e.tile && e.tile.state === 'loaded') { evenLost = false; far(); } });
  applyBase();
}
const EVEN_ID = 'base-satellite-even'; let evenLost = false, evenAgain = 0;
/** The aerial photos below zoom 13: only where the view reaches past the even photo, or while the even photo can't be loaded. */
function far() {
  if (!map.getLayer('base-satellite-far')) return; const b = map.getBounds(), [w, s, e, n] = EVEN;
  const want = S.base === 'satellite' && (evenLost || b.getWest() < w || b.getSouth() < s || b.getEast() > e || b.getNorth() > n) ? 'visible' : 'none';
  if (map.getLayoutProperty('base-satellite-far', 'visibility') !== want) map.setLayoutProperty('base-satellite-far', 'visibility', want);
}
/** The photo library remembers a failed start for good, so it is forgotten first; then both layers of the photo are made anew. */
function retryEven() {
  evenAgain = 0; if (!map || !evenLost) return; if (S.base !== 'satellite') { evenAgain = setTimeout(retryEven, 15e3); return; }
  map.__mwtPmt && map.__mwtPmt.tiles.delete(EVEN_URL); const list = BASES.satellite;
  list.forEach((b, i) => { if (!/^(even|patch)/.test(b.id)) return; const id = `base-satellite-${b.id}`; map.removeLayer(id); map.removeSource(id); addBase('satellite', b, `base-satellite-${list[i + 1].id}`); });
  applyBase();
}
export function applyBase() {
  if (!map || !ready) return; far();
  for (const [k, list] of Object.entries(BASES)) for (const b of list) { const id = `base-${k}-${b.id}`; if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', S.base === k ? 'visible' : 'none'); }
  if (S.base !== 'chart') standardColors();
  if ((S.base === 'chart' || chartBuilt) && !(chartMissing() && Date.now() < chartRetry)) showChart(map, S.base === 'chart', 'sup', () => { standardColors(); probeMemo = null; drawSoon(); }).then((n) => { chartBuilt = chartBuilt || n > 0; if (chartState !== 'ok') { chartState = 'ok'; emit(); } }, (e) => { standardColors(); chartState = String(e && e.message || e); chartRetry = Date.now() + 30e3; emit(); }); // tried again after 30 seconds
}
let chartBuilt = false, chartState = 'not loaded', chartRetry = 0;
export const chartStatus = () => chartState;
/** True when the chart could not be loaded. The Standard map shows instead, and the chart note, which speaks of depths, is hidden. */
export const chartMissing = () => chartState !== 'ok' && chartState !== 'not loaded';

/** Nautical Chart and Satellite: every step of a drag draws the whole screen again, dot by dot, and a phone has three dots to a pixel each way. While a finger
 *  drags or zooms, the map is drawn with two thirds of them each way, and with all of them as soon as it rests (owner, Dec 29: "A bit slow").
 *  Only the drawing gets lighter: what is shown, and where, stays the same. setPixelRatio itself would stop the drag, so its two steps are taken here. */
function lighten() {
  const full = () => window.devicePixelRatio || 1; let now = 0, rest = 0;
  const draw = (r) => {
    if (now === r || !map.painter || !map._resizeCanvas) return; now = r; map._overridePixelRatio = r || undefined;
    const c = map.getContainer(), w = c.clientWidth, h = c.clientHeight, k = map._getClampedPixelRatio(w, h); map._resizeCanvas(w, h, k); map.painter.resize(w, h, k); map.triggerRepaint();
  };
  const go = (e) => { clearTimeout(rest); if (e && e.originalEvent && S.base !== 'standard' && full() > 1.5) draw(full() * 2 / 3); };
  const stop = () => { if (!now) return; clearTimeout(rest); rest = setTimeout(() => { if (!map.isMoving()) draw(0); }, 160); };
  map.on('dragstart', go); map.on('zoomstart', go); map.on('moveend', stop);
}

const STREET = 'https://tiles.openfreemap.org/styles/liberty', RETRY = [2e3, 6e3, 15e3, 30e3];
/** Starts the map. "Map unavailable" shows only when the street map really fails: twice in a row it was refused, or nothing of it
 *  came for 30 seconds. A map that is still loading says nothing, one lost tile says nothing, and the message goes away as soon as
 *  the map draws. The app keeps trying by itself (owner, Dec 27: "The map has to work or the app fails"). */
export function initMap(status, fails = 0) {
  let came = 0, seen = -1, lost = 0, over = false, watch = 0;
  const fail = () => {
    if (over || ready) return; over = true; clearInterval(watch);
    const old = map; map = null; if (old) setTimeout(() => { try { old.remove(); } catch (e) {} }, 0);
    if (fails > 0) status('Map tiles could not be retrieved. Check the connection; conditions below still work.');
    setTimeout(() => initMap(status, fails + 1), RETRY[Math.min(fails, RETRY.length - 1)]);
  };
  const r = S.ref;
  try {
    map = new maplibregl.Map({ container: 'map', center: [r.lon, r.lat], zoom: r.zoom || 13.6, minZoom: 10, maxZoom: 18, attributionControl: { compact: true }, pitchWithRotate: false, touchPitch: false });
  } catch (e) { map = null; status('This browser could not draw the map. Conditions below still work.'); return; }
  if (fails) map.setPadding(padFor(sheetPad)); // a new try: the sheet has already taken its place
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 72, unit: 'nautical' }), 'bottom-left');
  watch = setInterval(() => { if (came === seen || came === 0) fail(); seen = came; }, 30e3); // came: how much of the map has arrived
  map.on('styledata', () => { came++; }); map.on('sourcedata', (e) => { if (e.tile && e.tile.state === 'loaded') { came++; lost = -1; } else if (e.sourceDataType === 'metadata') came++; });
  // a lost tile redraws nothing, and the library reports "load" only while drawing, so it is asked to draw
  map.on('error', (e) => { if (ready || over) return; if (e.tile) { if (lost >= 0) lost++; map.triggerRepaint(); } else if (!map.getStyle() || e.sourceId === 'openmaptiles') fail(); });
  map.on('load', () => {
    if (over) return; if (lost > 0) { fail(); return; } // every tile of the street map was lost: not a map
    clearInterval(watch); ready = true; status(null);
    map.addImage('mwt-sup', supArrowImage(), { pixelRatio: 2 });
    map.addSource('sup', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
    map.addLayer({ id: 'sup', type: 'symbol', source: 'sup', layout: { 'icon-image': 'mwt-sup', 'icon-rotate': ['get', 'dir'], 'icon-rotation-alignment': 'map', 'icon-allow-overlap': true, 'icon-size': ['coalesce', ['get', 's'], 0.8] }, paint: { 'icon-opacity': ['coalesce', ['get', 'op'], 0.6] } });
    addBases();
    renderMap(); loadVisible();
  });
  map.setStyle(STREET, { transformStyle: (_, style) => ownColors(style) });
  map.on('rotate', () => { orient(); handlers.rotate && handlers.rotate(map.getBearing()); });
  // a plain drag moves every marker alike, so who covers whom only has to be worked out again when the zoom or the turn changes
  let view = ''; map.on('move', () => { probeMemo = null; const v = map.getZoom() + '|' + map.getBearing() + '|' + map.getPitch(); if (v !== view) { view = v; declutter(); } });
  // while the zoom changes arrows close in on each other: speeds that would overlap are put away as it happens
  map.on('zoom', () => { sizeYou(); const n = performance.now(); if (n - zoomT > 80) { zoomT = n; layoutSpeeds(true); } });
  let recheck = 0;
  map.on('idle', () => {
    if (!ready) return;
    probeMemo = null; placeOnWater(); layoutSpeeds(); declutter(); supSoon();
    // a second look once the last tiles can be queried: arrows placed against coarser tiles are judged again
    clearTimeout(recheck); recheck = setTimeout(() => { if (map.isMoving() || !streetDrawn()) return; probeMemo = null; placeOnWater(); layoutSpeeds(); declutter(); }, 900);
  }); // tiles drawn: put stations on the water
  lighten();
  map.on('dragstart', () => { userMoved = true; }); map.on('movestart', (e) => { if (e.originalEvent) userMoved = true; }); map.on('zoomstart', (e) => { if (e.originalEvent) userMoved = true; });
  map.on('moveend', () => { handlers.moved && handlers.moved(); viewSoon(); loadVisible(); stale = true; movedAt = Date.now(); clearTimeout(dueT); dueT = 0; drawSoon(); });
  map.on('data', (e) => { if (e.tile && e.sourceId === 'openmaptiles') fresh = true; });
  map.on('render', () => { stale = false; if (fresh) { fresh = false; probeMemo = null; } if (due && !map.isMoving() && streetDrawn()) drawNow(); });
  map.on('click', (e) => { if (!e.originalEvent.__mk) tapped(e.lngLat); }); map.on('movestart', () => clearTimeout(tapT));
}

/** Load the shown day's predictions for current stations in view, nearest the center first, 30 at a time. `more` goes on with
 *  the next 30 and leaves out stations that already failed, which are tried again when the map moves. */
function loadVisible(more = false) {
  if (!map || !S.cst || !S.layers.currents) return;
  const b = map.getBounds(), c = map.getCenter(), at = { lat: c.lat, lon: c.lng };
  queue = S.cst.filter((s) => b.contains([s.lon, s.lat]) && needsCurrent(s) && !(more && loadState('c', s.id, dayStart()))).sort((a, z) => nm(at, a) - nm(at, z)).slice(0, 30); pump();
}
// As in the earlier Explorer: at most 4 NOAA requests in flight, nearest the centre first.
// Firing them all at once let NOAA / the browser drop most of them, so only one station appeared.
let queue = [], active = 0;
function pump() {
  while (active < 4 && queue.length) {
    const s = queue.shift(); if (!needsCurrent(s)) continue;
    active++; ensureCurrent(s, dayStart(), false).finally(() => { active--; if (queue.length) pump(); else if (!active) loadVisible(true); });
  }
}
let loadedFor = '';
/** Arrows whose values are already here are drawn as soon as the map stops, or their data arrives. They wait only for the street
 *  map's own shapes in view, which say where the shore is, not for the chart, photos and labels (Dec 27: on the Hudson every arrow
 *  waited for the whole map). If those shapes take longer than DRAW_MAX, arrows well off the shore are drawn on their own spots and stay there.
 *  An arrow new to the view is kept back until it has its spot (class `wait`), so it never shows in one place and then moves. */
const DRAW_MAX = 1200, SHORE_MAX = 10e3;
let due = 0, dueT = 0, fresh = false, stale = true, movedAt = Date.now(); // stale: the map has moved and not been drawn since, so what it says about its shapes is out of date
const streetDrawn = () => { try { return !map.getSource('openmaptiles') || map.isSourceLoaded('openmaptiles'); } catch (e) { return true; } };
function drawSoon() {
  if (!map || !ready) return; due = 1;
  if (streetDrawn() && !map.isMoving() && !stale) { clearTimeout(dueT); dueT = setTimeout(() => { if (due && !map.isMoving()) drawNow(); }, 0); return; }
  if (!dueT) dueT = setTimeout(() => { dueT = 0; if (due && !map.isMoving()) drawNow(); }, DRAW_MAX);
  map.triggerRepaint();
}
/** Tells the app which water is in the middle of the map, once the map has stood still for 0.7 s after you moved it. A quick look
 *  around asks for one place's readings, not for every place passed on the way. */
let viewT0 = 0, viewTimer = 0;
export function viewSoon() { if (!map || !userMoved) return; clearTimeout(viewTimer); viewT0 = Date.now(); viewTimer = setTimeout(viewNow, 700); }
function viewNow() {
  if (map.isMoving() || (S.sheet === 'expanded' && innerWidth < 900)) return; // its own stop, or the sheet going down again, starts this again
  const early = !streetDrawn() || stale; // names and shores come with the street map
  const pt = early && Date.now() - viewT0 < 8000 ? null : middleWater();
  if (pt) handlers.view && handlers.view(pt); else if (!early || Date.now() - viewT0 > 1500) handlers.noView && handlers.noView();
  if (early) viewTimer = setTimeout(viewNow, pt ? 1000 : 300); // on a slow connection the water can come later still: look until it is all there
}
/** Whether a place is on the part of the map you can see, above the sheet. */
export function inSight(p) {
  if (!map) return true;
  const c = map.getContainer(), q = map.project([p.lon, p.lat]), left = innerWidth >= 900 ? 450 : 0;
  return q.x >= left && q.y >= 0 && q.x <= c.clientWidth && q.y <= c.clientHeight - (innerWidth >= 900 ? 0 : sheetPad);
}
/** Which of the street map's water areas a boat can be on. It files the Hudson from Riverdale to Hastings as one big lake (found Dec 28), so a
 *  "lake" with a named river running through it counts as that river, on every piece of the map: the river's line is not on each of them. */
const STILL = /^(lake|pond|swimming_pool)$/, riverLakes = new Map([[18451353, 'Hudson River']]); // the lake's own number, as OpenStreetMap has it, and the river
const inRing = (P, x, y) => { let k = false; for (const r of P) for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > y) !== (r[j][1] > y) && x < ((r[j][0] - r[i][0]) * (y - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) k = !k; return k; };
const riverLines = () => { try { return map.querySourceFeatures('openmaptiles', { sourceLayer: 'waterway' }).filter((r) => r.properties.class === 'river' && r.properties.name && r.properties.brunnel !== 'tunnel'); } catch (e) { return []; } };
function riverLake(f, rivers) {
  if (f.id == null) return null; if (riverLakes.has(f.id)) return riverLakes.get(f.id);
  const parts = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
  const r = rivers().find((g) => (g.geometry.type === 'LineString' ? [g.geometry.coordinates] : g.geometry.coordinates).some((l) => l.some((v, i) => parts.some((P) => inRing(P, v[0], v[1]) || (i && inRing(P, (v[0] + l[i - 1][0]) / 2, (v[1] + l[i - 1][1]) / 2))))));
  if (r) riverLakes.set(f.id, r.properties['name:en'] || r.properties['name:latin'] || r.properties.name); return riverLakes.get(f.id) || null;
}
const openWater = () => { let r = null; const rivers = () => (r ||= riverLines()); return (f) => !STILL.test(f.properties.class || '') || !!riverLake(f, rivers); };
/** The water a boat can be on nearest the middle of the map you can see: rivers, bays and the sea, not a lake or pond in a park. With the
 *  middle on land it is the nearest such water on screen; null with none on screen. */
function middleWater() {
  const W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, q = map.project(map.getCenter()), left = innerWidth >= 900 ? 450 : 0, low = H - (innerWidth >= 900 ? 0 : sheetPad);
  const wet = waterMask(W, H, openWater()); if (!wet) return null;
  const open = (x, y) => x >= left + 4 && y >= 4 && x <= W - 4 && y <= low - 4 && [[0, 0], [5, 0], [-5, 0], [0, 5], [0, -5]].every(([a, b]) => wet(x + a, y + b));
  for (let r = 0; r <= Math.hypot(W, H); r += 4) for (let k = 0, n = r ? Math.max(12, Math.round(r / 2)) : 1; k < n; k++) {
    const a = (k / n) * 2 * Math.PI, x = q.x + r * Math.cos(a), y = q.y + r * Math.sin(a); if (open(x, y)) { const g = r ? map.unproject([x, y]) : map.getCenter(); return { lat: g.lat, lon: g.lng }; }
  }
  return null;
}
/** What a tap means (owner, Dec 28: Downtown Brooklyn read "Upper New York Bay"). On open water it is that very spot, under a bridge too. On land or a
 *  pier by the shore it is the nearest open water you can see, within a finger's width of the tap (TAP_PX) but never less than 150 m or more
 *  than 500 m away. Farther inland, or on a park's lake, it is no water at all: null. A tap made before the street map is there waits for it. */
const TAP_PX = 24, TAP_M = [150, 500], TAP_WAIT = 8000;
let tapT = 0;
function tapped(at, t0 = Date.now()) {
  clearTimeout(tapT);
  if ((!streetDrawn() || stale) && Date.now() - t0 < TAP_WAIT) { tapT = setTimeout(() => tapped(at, t0), 150); return; }
  handlers.water && handlers.water(tapWater(at));
}
function tapWater(at) {
  const here = { lat: at.lat, lon: at.lng }, W = map.getContainer().clientWidth, H = map.getContainer().clientHeight;
  const wet = waterMask(W, H, openWater()); if (!wet || !anyStreet()) return here; // no street map to say where the shore is
  // only what is drawn on top of the water, as either map draws it: piers, docks, buildings. A riverside park reaches far out under the Hudson
  const ls = map.getStyle().layers || [], over = ls.map((l) => l['source-layer'] === 'water' && l.type === 'fill' && !l.id.startsWith('hc-')).lastIndexOf(true), land = new Set(landIds());
  const top = ls.filter((l, i) => (land.has(l.id) && i > over && !l.id.startsWith('hc-')) || /^hc-pmt-(struct|pontoon|fdock|hulk|pylona)$/.test(l.id)).map((l) => l.id);
  const open = (x, y) => wet(x, y) && !(top.length && map.queryRenderedFeatures([x, y], { layers: top }).some((f) => f.properties.class !== 'bridge' && f.properties.brunnel !== 'bridge')); // a boat passes under a bridge
  const q = map.project(at); if (open(q.x, q.y)) return here;
  const left = innerWidth >= 900 ? 450 : 0, low = H - (innerWidth >= 900 ? 0 : sheetPad), mpp = (78271.5 * Math.cos((at.lat * Math.PI) / 180)) / 2 ** map.getZoom();
  const far = Math.min(TAP_M[1], Math.max(TAP_M[0], TAP_PX * mpp)) / mpp;
  const room = (x, y, m) => [[m, 0], [-m, 0], [0, m], [0, -m]].every(([i, j]) => open(x + i, y + j));
  // the picture of the water skips a pier or slip thinner than a pixel; the map itself, asked for the one spot, does not
  const ids = waterIds(), sure = (x, y) => !ids.length || map.queryRenderedFeatures([x, y], { layers: ids }).length > 0;
  let best = null, had = 0, end = far; // the first water met, kept unless there is some with more room around it just beyond
  for (let r = 2; r <= end; r += 2) for (let k = 0, n = Math.max(12, Math.round(r)); k < n; k++) {
    const a = (k / n) * 2 * Math.PI, x = q.x + r * Math.cos(a), y = q.y + r * Math.sin(a);
    if (x < left + 6 || y < 6 || x > W - 6 || y > low - 6 || !open(x, y)) continue;
    const k5 = room(x, y, 5), k2 = k5 || room(x, y, 2), g = map.unproject([x, y]), pt = { lat: g.lat, lon: g.lng };
    if (!(k5 || !best || (k2 && had < 2)) || !sure(x, y)) continue; if (k5) return pt;
    if (!best) end = Math.min(far, r + 10); best = pt; had = k2 ? 2 : 1;
  }
  return best;
}
/** Whether any of the street map came at all: with none of it, every spot would look like land. */
const anyStreet = () => { try { return ['water', 'transportation', 'landcover', 'landuse'].some((l) => map.querySourceFeatures('openmaptiles', { sourceLayer: l }).length); } catch (e) { return false; } };
function drawNow() { due = streetDrawn() ? 0 : 1; // arrows near the shore are still to come
  clearTimeout(dueT); dueT = 0; placeStations(); drawModelArrows(); layoutSpeeds(); declutter(); }

function mk(cls, html, label, onClick) {
  const el = document.createElement('button');
  el.type = 'button'; el.className = 'mk ' + cls; el.innerHTML = html; el.setAttribute('aria-label', label);
  el.addEventListener('click', (e) => { e.stopPropagation(); onClick && onClick(); });
  el.addEventListener('pointerdown', (e) => { e.stopPropagation(); });
  return el;
}
function upsert(store, key, lngLat, build) {
  let m = store.get(key);
  if (!m) { m = new maplibregl.Marker({ element: build(), anchor: 'center', rotationAlignment: 'viewport', pitchAlignment: 'viewport' }).setLngLat(lngLat).addTo(map); m._orig = lngLat; store.set(key, m); }
  return m;
}
function drop(store, keep) { for (const [k, m] of store) if (!keep.has(k)) { m.remove(); store.delete(k); } }

export function renderMap() {
  const lk = (S.cst ? S.cst.length : 0) + '|' + dayStart(); if (map && S.cst && lk !== loadedFor) { loadedFor = lk; loadVisible(); }
  if (!map || !ready) return;
  const T = viewT(), L = S.layers, focusSt = primaryStation(), sel = S.focus; // only what was tapped has a ring: the station the app starts from gives the readings and is not selected (owner, Dec 29)
  // current stations
  const keepC = new Set();
  if (L.currents && S.cst) for (const s of S.cst) {
    const p = pred(s), nmS = shortName(s.name);
    if (!p) continue; // shown once NOAA's prediction has loaded (a loading/unavailable marker is a proposal awaiting review)
    const c = currentAt(s, p, T);
    if (c && c.source === 'table3' && s.type === 'H' && awaiting(s)) continue; // its own values for this day are on their way
    if (!c) continue; // no speed for this time: nothing shown, never a placeholder (decision, Dec 17)
    keepC.add(s.id);
    const m = upsert(markers.cur, s.id, spotOf(s), () => mk('cur wait', '', nmS, () => handlers.station && handlers.station(s)));
    const el = m.getElement();
    let html, label, size = 32;
    if (c.type === 'slack') {
      size = 32;
      html = `<span class="arw" data-dir="${c.dir ?? 0}" data-shape="bar">${slackBar}</span><span class="lbl">Slack</span>`;
      label = `${nmS}: ${slackName(p.events, c.event)}${c.event ? ', NOAA published time' : ', modeled'}`;
    } else {
      size = Math.round(32 + 14 * Math.min(1, c.kt / 3.5)); // 32 px at slack-ish speeds up to 46 px at 3.5 kt and over (decision, Dec 17)
      const sp = (c.kt < 0.05 ? '<0.1' : c.kt.toFixed(1)) + ' kt';
      html = `<span class="arw" data-dir="${c.dir}" data-shape="arrow">${arrowG}</span><span class="lbl">${sp}</span>`;
      label = `${nmS}: ${c.type ? c.type + ' ' : ''}${c.estimated ? 'about ' : ''}${c.kt.toFixed(1)} knots toward ${card(c.dir)}, ${c.source === 'table3' ? 'modeled between NOAA published times' : 'NOAA prediction'}${c.ownDir ? ', direction the reverse of its Flood' : ''}`;
    }
    setSize(el, size);
    if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
    // classList, never className: MapLibre's own marker classes position the element (replacing them stacked every
    // arrow after the first off screen, the cause of "only one arrow")
    el.classList.toggle('sel', !!(sel && sel.kind === 'station' && sel.id === s.id));
    el.dataset.id = s.id; el.dataset.h = s.type === 'H' ? 1 : 0; el.dataset.peak = peakOf(p.events); el.dataset.focus = focusSt && focusSt.id === s.id ? 1 : 0;
    el.setAttribute('aria-label', label);
  }
  drop(markers.cur, keepC);
  // tide stations
  const keepT = new Set(), obsIds = new Set(L.data && S.obs ? S.obs.map((o) => o.id) : []);
  if (L.tides && S.tst) for (const t of S.tst) {
    if (obsIds.has(t.id)) continue; // the data station marker covers this location; its details link to Tide Height
    keepT.add(t.id);
    upsert(markers.tide, t.id, [t.lon, t.lat], () => mk('tide', tideSquare, `NOAA tide station ${t.name}. Tide Height`, () => handlers.tide && handlers.tide(t)));
  }
  drop(markers.tide, keepT);
  // NOAA observation (data) stations: Actual readings
  const keepD = new Set();
  if (L.data && S.obs) for (const o of S.obs) {
    keepD.add(o.id);
    const kinds = [o.wl && 'water level', (o.wl || o.met) && 'weather', o.cur && 'measured current'].filter(Boolean).join(', ');
    upsert(markers.data, o.id, [o.lon, o.lat], () => mk('data', '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.2" fill="currentColor"/><path d="M6.5 6.5a7.8 7.8 0 0 0 0 11M17.5 6.5a7.8 7.8 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>', `NOAA data station ${o.name}: ${kinds}. Latest readings`, () => handlers.data && handlers.data(o)));
  }
  drop(markers.data, keepD);
  // places: by layer, plus the picked place always
  const keepP = new Set();
  for (const p of PLACES) {
    const isRef = isPicked(S.ref, p);
    if (!isRef && !L[placeCat(p)]) continue;
    keepP.add(p.id);
    const typeName = placeTypeName(p);
    const m = upsert(markers.place, p.id, [p.lon, p.lat], () => mk('place ' + placeCat(p), `<i></i><span class="lbl">${esc(p.name)}</span>`, `${p.name}, ${typeName}`, () => handlers.place && handlers.place(p)));
    const el = m.getElement();
    el.classList.toggle('ref', isRef);
    el.querySelector('.lbl').hidden = !isRef && !(S.place && S.place.id === p.id) && map.getZoom() < 14.5;
    // the picked place is marked for a screen reader the way the first screen's list marks it, with no words of its own
    el.setAttribute('aria-label', `${p.name}, ${typeName}`); isRef ? el.setAttribute('aria-current', 'true') : el.removeAttribute('aria-current');
  }
  drop(markers.place, keepP);
  // tapped water point
  syncWaterRing(); syncYou();
  refreshModelValues();
  // a new selection or place gets its speed at once. While you scrub or play, the same arrows keep theirs, and a speed that
  // would come to cover something moves to another side or is put away; new ones appear when the slider rests
  const lay = [sel && sel.id, focusSt && focusSt.id, markers.cur.size, S.you && S.you.lat.toFixed(4) + S.you.lon.toFixed(4), topNote()].join('|'); if (lay !== laidFor) { laidFor = lay; layoutSpeeds(); } else if (T !== laidT) layoutSpeeds(true);
  laidT = T;
  const have = markers.cur.size + (S.model && S.cst ? 1e4 : 0); if (have !== drawnFor) { drawnFor = have; drawSoon(); } // new arrows find their place at once
  orient(); declutter(); supSoon();
}
let supT = null, laidFor = '', laidT = null, zoomT = 0;
let drawnFor = 0;
const supSoon = () => { clearTimeout(supT); supT = setTimeout(() => { if (!ready) return; if (map.isMoving() || !streetDrawn()) { drawSoon(); return; } placeOnWater(); drawModelArrows(); layoutSpeeds(); declutter(); drawSpatial(); }, 250); };
/** An arrow's full size, by speed. It is drawn smaller while there is no room for its speed. */
const setSize = (el, size) => { el.dataset.size = size; el.style.setProperty('--s', (el.classList.contains('compact') ? SMALL : size) + 'px'); };

/** Harbor model arrows (decision, Dec 17): where NOAA has no current station within 0.75 nmi (Buttermilk
 *  Channel, the Brooklyn piers), or a station failed to load after a retry, an arrow from NOAA's harbor model
 *  (NYOFS) fills the gap. Same arrow as a station's: one style on the map (owner, Dec 27). Tapped, the sheet's
 *  Current tile and its details say harbor model.
 *  Spaced about 110 px apart on screen, none at under 0.1 kt, none outside the model run's time range. */
/** A tapped model arrow carries the ring itself; open water, or a model arrow no longer drawn after a pan, gets a ring
 *  of its own (decision, Dec 18: one ring for all). */
function syncWaterRing() {
  const sel = S.focus;
  if (sel && sel.kind === 'water' && !(sel.model && markers.model.has(sel.model))) {
    if (!markers.water) markers.water = new maplibregl.Marker({ element: mk('water', '<i></i>', 'Selected water point', null), anchor: 'center' }).setLngLat([sel.lon, sel.lat]).addTo(map);
    else markers.water.setLngLat([sel.lon, sel.lat]);
  } else if (markers.water) { markers.water.remove(); markers.water = null; }
}
/** The paddler's own position: a blue dot that always says You, so it is never taken for a launch, a station or the middle of the map
 *  (owner, Dec 27). The pale ring is how sure the phone is. A tap on the dot does nothing, so that spot is never sent anywhere as a tapped place. */
function syncYou() {
  const y = S.you;
  if (!y) { if (markers.you) { markers.you.remove(); markers.you = null; } return; }
  if (!markers.you) {
    const el = document.createElement('div'); el.className = 'mk you'; el.setAttribute('role', 'img'); el.setAttribute('aria-label', 'You are here');
    el.innerHTML = '<span class="halo"></span><i></i><span class="lbl">You</span>'; el.addEventListener('click', (e) => e.stopPropagation());
    markers.you = new maplibregl.Marker({ element: el, anchor: 'center' }).setLngLat([y.lon, y.lat]).addTo(map);
  } else markers.you.setLngLat([y.lon, y.lat]);
  sizeYou();
}
function sizeYou() {
  if (!markers.you || !S.you) return; const mpp = (40075016.686 * Math.cos((S.you.lat * Math.PI) / 180)) / (512 * 2 ** map.getZoom());
  markers.you.getElement().style.setProperty('--r', Math.round(Math.max(26, Math.min(400, S.you.acc / mpp))) + 'px');
}
/** Model arrows sit on a fixed, nested grid of NOAA harbor model cells (feedback, Dec 18: arrows jumped or
 *  vanished on zoom). Level 0 = squares of about 1.5 km (about 105 px at zoom 12); each level halves the square. A cell
 *  picked at a level stays picked at every closer zoom, so an arrow never moves when zooming in, it only gains
 *  neighbours. Cells within 0.75 nmi of a live NOAA current station are left to the station. */
const MODEL_LEVEL0_M = 1520, MODEL_LEVELS = 6;
let modelRank = null, modelRankKey = '';
/** A model cell is about 300 by 390 m, and the middle of some lies on the shore. Those are never drawn; a neighbour on water is. */
function rankModel(M, live) {
  const key = M.cells.length + '|' + live.map((s) => s.id).join(',');
  if (modelRank && modelRankKey === key) return modelRank;
  const kx = 111320 * Math.cos((40.7 * Math.PI) / 180), ky = 111320, rank = new Uint8Array(M.cells.length).fill(255);
  const land = cellsOnLand(M.g), ok = M.cells.map((c) => !land.has(c.r * M.g.nx + c.c) && !live.some((st) => Math.abs(st.lat - c.lat) < 0.02 && nm(st, c) < 0.75));
  const picked = []; // [x, y] in metres of cells already chosen at this or a coarser level
  for (let L = 0; L < MODEL_LEVELS; L++) {
    const size = MODEL_LEVEL0_M / 2 ** L, minGap = size * 0.75, sq = new Map();
    M.cells.forEach((c, i) => {
      if (!ok[i]) return;
      const x = c.lon * kx, y = c.lat * ky, k = Math.floor(x / size) + ':' + Math.floor(y / size);
      const d = Math.hypot(x - (Math.floor(x / size) + 0.5) * size, y - (Math.floor(y / size) + 0.5) * size);
      const o = sq.get(k) || { has: false, cand: [] }; sq.set(k, o);
      if (rank[i] <= L) o.has = true; else o.cand.push({ i, x, y, d });
    });
    // one cell per square, nearest its centre, but never closer than 3/4 of a square to an arrow already placed
    for (const o of sq.values()) {
      if (o.has) continue;
      for (const c of o.cand.sort((a, b) => a.d - b.d)) {
        if (picked.some(([px, py]) => Math.hypot(px - c.x, py - c.y) < minGap)) continue;
        rank[c.i] = L; picked.push([c.x, c.y]); break;
      }
    }
  }
  modelRank = rank; modelRankKey = key; return rank;
}
/** Arrow, badge and label for one model arrow at the slider time; under 0.1 kt it rests hidden until the flow returns. */
function paintModel(m, i, T) {
  const el = m.getElement(), v = modelAt(S.model, i, T), id = 'm' + i;
  el.classList.toggle('still', !v || v.kt < 0.1); if (!v || v.kt < 0.1) return;
  const size = Math.round(32 + 14 * Math.min(1, v.kt / 3.5));
  const html = `<span class="arw" data-dir="${v.dir}" data-shape="arrow">${arrowG}</span><span class="lbl">${v.kt.toFixed(1)} kt</span>`;
  setSize(el, size); el.classList.toggle('sel', !!(S.focus && S.focus.model === id));
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
  el.setAttribute('aria-label', `NOAA harbor model: about ${v.kt.toFixed(1)} knots toward ${card(v.dir)}, estimate`);
}
/** Live while scrubbing: model arrows and spatial arrows follow the slider without waiting for the map to settle. */
function refreshModelValues() {
  if (!map || !S.model) return;
  const T = viewT();
  for (const [id, m] of markers.model) paintModel(m, +id.slice(1), T);
  refreshSpatial(T);
  orient();
}
function drawModelArrows() {
  const keep = new Set();
  if (map && S.layers.currents && S.model && S.cst) {
    const T = viewT(), W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, z = map.getZoom();
    const rank = rankModel(S.model, S.cst.filter((st) => !goneToday(st)));
    const level = Math.max(0, Math.min(MODEL_LEVELS - 1, Math.round(z - 12)));
    S.model.cells.forEach((cell, i) => {
      if (rank[i] > level) return;
      const q = map.project([cell.lon, cell.lat]); if (q.x < -40 || q.y < -40 || q.x > W + 40 || q.y > H + 40) return;
      const id = 'm' + i; keep.add(id);
      const m = upsert(markers.model, id, [cell.lon, cell.lat], () => mk('cur model wait', '', 'NOAA harbor model', () => handlers.water && handlers.water({ lat: cell.lat, lon: cell.lon, model: id })));
      const el = m.getElement(); el.dataset.mid = id; m._orig = [cell.lon, cell.lat];
      paintModel(m, i, T); // drawn first, so its placement measures the real arrow and badge
    });
  }
  drop(markers.model, keep);
  if (map && S.model) { orient(); placeArrows([...markers.model.values()], waterProbe(), true); }
  if (map) syncWaterRing();
}

/** Spatial currents (decisions, Dec 18): direction-only arrows, textural and subtle, filling open water. Not tied
 *  to speed. Formula:
 *  1. Zoomed out (below 12.5): none; the primary arrows carry the picture.
 *  2. Organic spacing: one arrow per cell of a grid fixed to the map (not the screen), jittered inside its cell by a
 *     fixed hash, so the pattern is irregular but even, and does not move or shimmer when panning. Cells are 32 px at
 *     12.5 to 14 and 28 px from 14, measured at the start of each zoom step, so spacing grows up to 2x until the next step.
 *  3. Kept clear of primary arrows and their badges (60 px, 40 px from zoom 14), 26 px from pins and stations, and
 *     out from under the map buttons; at most 140.
 *  4. A point is used only if it and 4 points 8 px around it are water on the basemap (tested at the exact point).
 *  5. Direction is blended from the surrounding NOAA harbor model cells (bilinear); at least 2 of the 4 must have data,
 *     so nothing is drawn beyond the model's coverage. None under 0.1 kt (no real direction).
 *  6. Look: soft 0.9 px blur, thin open arrow; length varies slightly (fixed per point) for texture. Size is not tied
 *     to speed; opacity is: 5 to 7% near slack, rising on a gentle curve (power 1.5) to 36% from 1.5 kt (max flood or ebb), so
 *     almost-still water reads as almost still and the arrows never compete with the station arrows. */
const SPATIAL = { minZoom: 12.5, mid: { cell: 32, clear: 60 }, near: { cell: 28, clear: 40 }, op: 0.36, opSlack: 0.05, opFullKt: 1.5, opCurve: 1.5, ring: 8, minKt: 0.1, clearPin: 26, max: 140 };
const spatialOp = (kt) => SPATIAL.opSlack + (SPATIAL.op - SPATIAL.opSlack) * Math.min(1, Math.max(0, (kt - SPATIAL.minKt) / (SPATIAL.opFullKt - SPATIAL.minKt))) ** SPATIAL.opCurve;
const hash01 = (i, j, k) => { let h = (i * 374761393 + j * 668265263 + k * 2147483647) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; };
function modelBlend(M, lat, lon, T) {
  const g = M.g, fr = (lat - g.oy) / g.dy, fc = (lon - g.ox) / g.dx, r0 = Math.floor(fr), c0 = Math.floor(fc);
  let u = 0, v = 0, w = 0, n = 0;
  for (const [dr, dc] of [[0, 0], [0, 1], [1, 0], [1, 1]]) {
    const i = M.idx.get((r0 + dr) * g.nx + (c0 + dc)); if (i == null) continue;
    const m = modelAt(M, i, T); if (!m) continue;
    const wt = (dr ? fr - r0 : 1 - (fr - r0)) * (dc ? fc - c0 : 1 - (fc - c0)) + 1e-6, a = (m.dir * Math.PI) / 180;
    u += wt * m.kt * Math.sin(a); v += wt * m.kt * Math.cos(a); w += wt; n++;
  }
  if (n < 2) return null;
  u /= w; v /= w; return { kt: Math.hypot(u, v), dir: ((Math.atan2(u, v) * 180) / Math.PI + 360) % 360 };
}
let spatialCount = 0, spatialSig = '', spatialPts = [];
function refreshSpatial(T) {
  const src = map && map.getSource('sup'); if (!src || !spatialPts.length || !S.layers.spatial) return;
  const feats = [];
  for (const p of spatialPts) { const v = modelBlend(S.model, p.lat, p.lng, T); if (v && v.kt >= SPATIAL.minKt) feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [p.lng, p.lat] }, properties: { dir: v.dir, op: spatialOp(v.kt), s: p.s } }); }
  spatialCount = feats.length; spatialSig = ''; src.setData({ type: 'FeatureCollection', features: feats });
}
function drawSpatial() {
  const src = map && map.getSource('sup'); if (!src) return;
  const feats = [], pts = [];
  if (S.layers.spatial && S.model && map.getZoom() >= SPATIAL.minZoom) {
    const ids = waterIds(), T = viewT(), W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, z = map.getZoom();
    const tier = z >= 14 ? SPATIAL.near : SPATIAL.mid, L = Math.floor(z), wc = tier.cell; // cell size in world px at zoom L
    const wetAt = (x, y) => { try { return map.queryRenderedFeatures([x, y], { layers: ids }).length > 0; } catch (e) { return false; } };
    const arrows = [], pins = [];
    for (const m of [...markers.cur.values(), ...markers.model.values()]) { const e = m.getElement(); if (e.classList.contains('off') || e.classList.contains('still')) continue; const p = map.project(m.getLngLat()); const l = e.querySelector('.lbl'); arrows.push({ p, badge: l && !e.classList.contains('compact') ? l.getBoundingClientRect() : null }); }
    for (const st of [markers.tide, markers.data, markers.place]) for (const m of st.values()) { if (m.getElement().classList.contains('yield')) continue; pins.push(map.project(m.getLngLat())); }
    const box = map.getContainer().getBoundingClientRect();
    // world pixel space at zoom L (Web Mercator, 512 px tiles), so cells stay fixed to the map
    const WS = 512 * 2 ** L, toW = (ll) => { const s2 = Math.sin((ll.lat * Math.PI) / 180); return [((ll.lng + 180) / 360) * WS, (0.5 - Math.log((1 + s2) / (1 - s2)) / (4 * Math.PI)) * WS]; };
    const fromW = (wx, wy) => { const lng = (wx / WS) * 360 - 180, n = Math.PI - (2 * Math.PI * wy) / WS; return { lng, lat: (180 / Math.PI) * Math.atan(Math.sinh(n)) }; };
    const c0 = toW(map.unproject([0, 0])), c1 = toW(map.unproject([W, H]));
    const i0 = Math.floor(Math.min(c0[0], c1[0]) / wc), i1 = Math.ceil(Math.max(c0[0], c1[0]) / wc), j0 = Math.floor(Math.min(c0[1], c1[1]) / wc), j1 = Math.ceil(Math.max(c0[1], c1[1]) / wc);
    for (let j = j0; j <= j1 && feats.length < SPATIAL.max; j++) for (let i = i0; i <= i1 && feats.length < SPATIAL.max; i++) {
      const wx = (i + 0.15 + 0.7 * hash01(i, j, L)) * wc, wy = (j + 0.15 + 0.7 * hash01(j, i, L + 7)) * wc, ll = fromW(wx, wy), q = map.project([ll.lng, ll.lat]), x = q.x, y = q.y;
      if (x < 4 || y < 4 || x > W - 4 || y > H - 4) continue;
      if (x > W - 64 && y < 230) continue; // under the map buttons
      if (arrows.some((a) => Math.hypot(a.p.x - x, a.p.y - y) < tier.clear || (a.badge && x > a.badge.left - box.left - 10 && x < a.badge.right - box.left + 10 && y > a.badge.top - box.top - 10 && y < a.badge.bottom - box.top + 10))) continue;
      if (pins.some((p2) => Math.hypot(p2.x - x, p2.y - y) < SPATIAL.clearPin)) continue;
      const R = SPATIAL.ring; if (!wetAt(x, y) || !wetAt(x + R, y) || !wetAt(x - R, y) || !wetAt(x, y + R) || !wetAt(x, y - R)) continue;
      const v = modelBlend(S.model, ll.lat, ll.lng, T); if (!v) continue;
      const sz = 0.82 + 0.18 * hash01(i + 11, j + 5, L); // slight, fixed length variation for texture
      pts.push({ lng: ll.lng, lat: ll.lat, s: sz }); if (v.kt < SPATIAL.minKt) continue;
      feats.push({ type: 'Feature', geometry: { type: 'Point', coordinates: [ll.lng, ll.lat] }, properties: { dir: v.dir, op: spatialOp(v.kt), s: sz } });
    }
  }
  spatialPts = pts;
  spatialCount = feats.length;
  const sig = feats.map((f) => f.geometry.coordinates.map((n) => n.toFixed(5)).join(',') + ':' + Math.round(f.properties.dir)).join('|');
  if (sig !== spatialSig) { spatialSig = sig; src.setData({ type: 'FeatureCollection', features: feats }); } // no redraw loop on idle
}

let waterState = 'not run yet';
export const markerCount = (k) => [...(markers[k] || new Map()).values()].filter((m) => !m.getElement().classList.contains('off')).length;
export const markerShown = (id) => { const m = markers.cur.get(id); return !!m && !m.getElement().classList.contains('off'); };
export const waterCheck = () => `${waterState} · spatial arrows ${spatialCount}`;

/** Arrows point TO the flow direction relative to geographic north while the map rotates. */
function orient() {
  const b = map ? map.getBearing() : 0;
  // every speed is measured first and moved after, so the page is laid out once and not once an arrow
  const all = [...markers.cur.values(), ...markers.model.values()].map((m) => { const el = m.getElement(), l = el.querySelector('.lbl'); return { el, a: el.querySelector('.arw'), l, s: l && badgeSize(l) }; });
  for (const { el, a, l, s } of all) {
    if (!a) continue;
    const r = +a.dataset.dir - b, size = parseFloat(el.style.getPropertyValue('--s')) || 32;
    a.style.transform = `rotate(${r}deg)`;
    // the badge sits against the rotated shape, half a pixel off (owner, Dec 27: touching, or 1 px at most)
    if (!l) continue;
    const at = badgeAt(reach(shapeOf(a), size, r), s.w, s.h, el.dataset.bside || 'below'), o = { x: size / 2 + at.x, y: size / 2 + at.y };
    l.style.left = `${o.x}px`; l.style.top = `${o.y}px`; l.style.transform = 'none';
  }
}

const shapeOf = (a) => (a && a.dataset.shape === 'bar' ? BAR_PTS : ARROW_PTS);
/** The strongest predicted Flood or Ebb a station has: it does not change with the slider, so neither does the order. */
const peaks = new WeakMap();
function peakOf(ev) { if (!peaks.has(ev)) peaks.set(ev, Math.max(0, ...ev.map((e) => Math.abs(e.v))).toFixed(2)); return peaks.get(ev); }
/** The order speeds are given out in: selected, then the open place's station, then NOAA's main (harmonic) stations, and
 *  among equals the strongest current first. */
const byPriority = (a, z) => (z.classList.contains('sel') - a.classList.contains('sel')) || (+z.dataset.focus - +a.dataset.focus) || (+z.dataset.h - +a.dataset.h) || (+z.dataset.peak - +a.dataset.peak || 0);
/** Gives each arrow its full size and speed where they fit, and draws it small where they don't (rules in speeds.js). */
let sheetPad = 0;
const topNote = () => ['#net', '#depth'].map((q) => +!document.querySelector(q).hidden).join('') + document.querySelector('#depth span').textContent; // the line's length changes the room beside it
/** Current stations on screen, above the sheet, whose shown day failed to load: the harbor model or nothing stands in for their arrow. */
export function failedInView() {
  if (!map || !S.cst || !S.layers.currents) return [];
  const c = map.getContainer(), h = c.clientHeight - (innerWidth < 900 ? sheetPad : 0);
  return S.cst.filter((s) => { if (!goneToday(s) || noPredictions(s.id)) return false; const p = map.project([s.lon, s.lat]); return p.x >= 0 && p.x <= c.clientWidth && p.y >= 0 && p.y <= h; });
}
function layoutSpeeds(hold = false) {
  if (!map || !ready) return;
  const box = map.getContainer().getBoundingClientRect(), b = map.getBearing(), probe = hold ? null : waterProbe();
  const rect = (e, m = 0) => { const r = e.getBoundingClientRect(); return { l: r.left - box.left - m, r: r.right - box.left + m, t: r.top - box.top - m, b: r.bottom - box.top + m }; };
  const far = map.getZoom() < 12, shown = (e) => e && !e.hidden && e.offsetParent !== null, blocked = [];
  for (const e of [...document.querySelectorAll('.ctrls .ctrl'), document.querySelector('#net'), document.querySelector('#depth'), innerWidth >= 900 ? document.querySelector('#sheet') : null, innerWidth >= 900 ? document.querySelector('#nav') : null]) if (shown(e)) blocked.push(rect(e));
  for (const m of markers.place.values()) { const e = m.getElement(), l = e.querySelector('.lbl'); blocked.push({ ...rect(e.querySelector('i') || e), soft: far && !e.classList.contains('ref') && !(l && !l.hidden) }); if (l && !l.hidden) blocked.push(rect(l)); }
  if (markers.you) for (const e of markers.you.getElement().querySelectorAll('i, .lbl')) blocked.push(rect(e));
  const item = (id, m, model) => {
    const el = m.getElement(), a = el.querySelector('.arw'), l = el.querySelector('.lbl'); if (!a || !l) return null;
    const size = +el.dataset.size || 32, at = (ll) => { const p = map.project(ll || m._orig); return { x: p.x, y: p.y }; };
    return { id, m, model, had: el.dataset.bside && !el.classList.contains('compact') ? el.dataset.bside : null, top: el.classList.contains('sel') || el.dataset.focus === '1', full: at(m._full), small: at(m._small), ext: reach(shapeOf(a), size, +a.dataset.dir - b), ...badgeSize(l) };
  };
  const st = [...markers.cur].sort((x, y) => byPriority(x[1].getElement(), y[1].getElement())).map(([id, m]) => item(id, m, false));
  const md = [...markers.model].filter(([, m]) => !m.getElement().classList.contains('still') && m.getElement().dataset.dry !== '1').sort((x, y) => byPriority(x[1].getElement(), y[1].getElement())).map(([id, m]) => item(id, m, true));
  const items = [...st, ...md].filter(Boolean), H = box.height, W = box.width;
  const dry = (r) => { let n = 0; for (const x of [r.l, (r.l + r.r) / 2, r.r]) for (const y of [r.t, r.b]) if (probe(x, y) === false) n++; return n / 6; };
  const plan = planSpeeds({ hold, items, view: { l: 4, t: 4, r: W - 4, b: H - sheetPad - 4 }, blocked, ...(hold ? {} : { dry }) });
  for (const o of items) {
    const p = plan.get(o.id), el = o.m.getElement();
    el.classList.toggle('compact', !p.full); if (o.model) el.classList.toggle('off', p.off || el.dataset.dry === '1');
    setSize(el, +el.dataset.size || 32); el.dataset.bside = p.side;
    const ll = p.full ? o.m._full : o.m._small; if (ll) o.m.setLngLat(ll);
  }
  orient();
}
/** Width and height of a speed badge. A hidden one has no size on the page, so sizes are remembered by text length. */
const badgeSizes = {};
function badgeSize(l) {
  const n = l.textContent.length; if (l.offsetWidth) badgeSizes[n] = { w: l.offsetWidth, h: l.offsetHeight };
  return badgeSizes[n] || { w: 18 + 7.4 * n, h: 22 };
}

/** Drawing order for current markers, and room made for them by tide and data markers. */
function declutter() {
  if (!map) return;
  const placed = [], list = [...markers.cur.values()].map((m) => ({ m, el: m.getElement(), p: map.project(m.getLngLat()) }));
  list.sort((a, z) => byPriority(a.el, z.el));
  // Station arrows are never hidden (decision, Dec 18). One without room for its speed is small and draws under the others.
  list.forEach((o, i) => { const small = o.el.classList.contains('compact'); o.el.classList.remove('off'); o.el.style.zIndex = String(small ? 1 : 100 - Math.min(i, 98)); placed.push({ x: o.p.x, y: o.p.y, ...(small ? { w: 24, h: 24 } : { w: 64, h: 76 }) }); });
  // tide and data markers give way where they would cover a current arrow or its speed badge
  for (const set of [markers.tide, markers.data]) for (const [, m] of set) {
    const el = m.getElement(); if (el.classList.contains('sel')) continue;
    const off = m.getOffset ? m.getOffset() : { x: 0, y: 0 }, p = map.project(m.getLngLat()), x = p.x + (off.x || 0), y = p.y + (off.y || 0);
    const hit = placed.some((q) => Math.abs(q.x - x) < (q.w + 24) / 2 && y > q.y - q.h / 2 - 12 && y < q.y + q.h / 2 + 12);
    el.classList.toggle('yield', hit);
  }
}

/** Tide and data stations measure water, but NOAA lists many with rounded coordinates or on a pier or seawall, which
 *  falls on land at this map's detail. Each one is drawn on the nearest water the map shows; it is never hidden
 *  (decision, Dec 17). The search is in metres on the ground, so a station stays put across zoom levels, and
 *  only stations on screen are judged (the map can only test water it has drawn). Data always uses NOAA's position. */
const waterIds = () => (map.getStyle().layers || []).filter((l) => (l['source-layer'] === 'water' || l['source-layer'] === 'waterway') && l.type !== 'symbol').map((l) => l.id);
const placeStations = () => placeArrows([...markers.cur.values()], waterProbe(), false);
function placeOnWater() {
  if (!map) return;
  const ids = waterIds(); if (!ids.length) { waterState = 'no water layer in the basemap: stations at NOAA positions'; return; }
  const W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, z = map.getZoom();
  const wet = (x, y) => { if (x < 3 || y < 3 || x > W - 3 || y > H - 3) return null; try { return map.queryRenderedFeatures([[x - 2, y - 2], [x + 2, y + 2]], { layers: ids }).length > 0; } catch (e) { return true; } };
  // the whole marker must sit on water: current arrows check the arrow and their speed badge (decision, Dec 18)
  const dryAt = (x, y, el) => { for (const [dx, dy] of footprint(el)) if (wet(x + dx, y + dy) === false) return true; return false; };
  let moved = 0, kept = 0, same = 0;
  const cur = placeStations();
  same += cur.same; moved += cur.moved; kept += cur.kept;
  for (const m of [...markers.tide.values(), ...markers.data.values()]) {
    const el = m.getElement(), orig = m._orig; if (!orig) continue;
    const shape = (el.style.getPropertyValue('--s') || '') + (el.querySelector('[data-shape]') || { dataset: {} }).dataset.shape;
    if (el.dataset.wz && Math.abs(z - +el.dataset.wz) < 0.75 && el.dataset.ws === shape) continue; // placed at this zoom, size and shape already
    const p = map.project(orig); if (p.x < 0 || p.y < 0 || p.x > W || p.y > H) continue; // judged once it is on screen
    const mpp = (40075016.686 * Math.cos((orig[1] * Math.PI) / 180)) / (512 * 2 ** z); // metres per screen pixel
    let at = !dryAt(p.x, p.y, el) ? orig : null;
    if (at) same++;
    else outer: for (let r = 15; r <= 2000; r += r < 200 ? 15 : 50) {
      const px = r / mpp; if (px > Math.max(W, H)) break;
      for (let k = 0; k < 24; k++) { const a = (k / 24) * 2 * Math.PI, x = p.x + px * Math.cos(a), y = p.y + px * Math.sin(a); if (wet(x, y) && !dryAt(x, y, el)) { const ll = map.unproject([x, y]); at = [ll.lng, ll.lat]; moved++; break outer; } }
    }
    if (!at) { at = orig; kept++; } // no clear water found nearby: NOAA's own position, never hidden
    m.setLngLat(at); el.dataset.wz = z.toFixed(2); el.dataset.ws = shape;
  }
  waterState = `on screen this pass: ${same} already on water, ${moved} moved to the nearest water, ${kept} at NOAA position (no water found)`;
}
/* ---------- Current arrow and speed badge placement (section 04 prototype, Dec 23; pending review) ----------
 * Fixed rules: an indicator keeps its station's (or model cell's) waterway. It is never moved across land, a pier or an
 * island: every move must follow a straight line over open water from its own water point. Then, in order:
 * 1. Clear land and waterfront structures: piers, buildings, sand and wetland count as land, not only the shore.
 * 2. The speed badge is placed on its own: below, above, right or left of the arrow, wherever it sits on water.
 * 3. Density: arrows are never hidden. Speeds show at every zoom where there is room (speeds.js; owner, Dec 27).
 * 4. Where the water is narrower than the arrow, the arrow stays on its water point and may overlap the shore.
 * Tolerance: from zoom FAR_Z an arrow moves at most MOVE_SIZES of its own drawn size. Zoomed out, where a few pixels are
 * hundreds of metres, at most FAR_PX, so it stays by its station and may overlap the shore. */
const MOVE_SIZES = 1.5, SHORE_PX = 6, FAR_Z = 13, FAR_PX = 14;
/** Land drawn over the water: piers (transportation areas), buildings, sand, wetland and airport areas. */
const landIds = () => (map.getStyle().layers || []).filter((l) => l.type !== 'symbol' && (l['source-layer'] === 'building' || l['source-layer'] === 'aeroway' || l['source-layer'] === 'landcover' || (l['source-layer'] === 'transportation' && l.type === 'fill'))).map((l) => l.id);
/** Nautical Chart draws NOAA's own shore, which zoomed out can differ from the street map's by a few dots. Its layers for water and for what stands on it,
 *  or null while another map shows or the chart's shapes in view are not in yet. */
let chartLs = null;
function chartLayers() {
  if (S.base !== 'chart' || chartState !== 'ok') return null;
  try {
    if (!map.getLayer('hc-pmt-depth') || !map.isSourceLoaded('hc-pmt')) return null;
    const ls = (map.getStyle().layers || []).filter((l) => l.type === 'fill' && l.id.startsWith('hc-')), id = (l) => l.id;
    return chartLs ||= { wet: ls.filter((l) => /^hc-(pmt-(depth|dredged|unsurv)$|nodepth)/.test(l.id) || l['source-layer'] === 'water').map(id), dry: ls.filter((l) => /^hc-pmt-(struct|pontoon|fdock|hulk|pylona)$/.test(l.id)).map(id) };
  } catch (e) { return null; }
}
/** The street map's water areas in view as one picture, to look points up in. Asking the map point by point meant reading the whole
 *  harbor's outline again for each of thousands of points, which held the app up for seconds zoomed out (measured Dec 27). null when the
 *  map is tilted or has no such picture to give: the points are then asked for one by one. */
let maskCtx = null;
function waterMask(W, H, only = null) {
  return areaMask(W, H, (map.getStyle().layers || []).filter((l) => l['source-layer'] === 'water' && l.type === 'fill').map((l) => l.id), only);
}
/** The areas that some layers fill in view, as one picture: whether a point is inside them, or with a cut of 0 whether they touch its pixel at all. */
function areaMask(W, H, ids, only = null, cut = 127) {
  if (map.getPitch() > 0.01 || !W || !H || !ids.length) return null;
  try {
    const fs = map.queryRenderedFeatures({ layers: ids });
    // without a tilt the map is one straight stretch, turn and shift of Web Mercator, so three points give it
    const mx = (lng) => (lng + 180) / 360, my = (lat) => 0.5 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / (2 * Math.PI);
    const c = map.getCenter(), D = 0.01, o = map.project(c), e = map.project([c.lng + D, c.lat]), n = map.project([c.lng, c.lat + D]), X0 = mx(c.lng), Y0 = my(c.lat), dx = mx(c.lng + D) - X0, dy = my(c.lat + D) - Y0;
    maskCtx ||= document.createElement('canvas').getContext('2d', { willReadFrequently: true }); if (!maskCtx) return null;
    maskCtx.canvas.width = W; maskCtx.canvas.height = H; maskCtx.fillStyle = '#000';
    for (const f of only ? fs.filter(only) : fs) for (const poly of f.geometry.type === 'MultiPolygon' ? f.geometry.coordinates : f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : []) {
      maskCtx.beginPath();
      for (const ring of poly) { ring.forEach(([lng, lat], i) => { const a = (mx(lng) - X0) / dx, b = (my(lat) - Y0) / dy, x = o.x + a * (e.x - o.x) + b * (n.x - o.x), y = o.y + a * (e.y - o.y) + b * (n.y - o.y); i ? maskCtx.lineTo(x, y) : maskCtx.moveTo(x, y); }); maskCtx.closePath(); }
      maskCtx.fill('evenodd');
    }
    const px = maskCtx.getImageData(0, 0, W, H).data; return (x, y) => px[((y | 0) * W + (x | 0)) * 4 + 3] > cut;
  } catch (e) { return null; }
}
/** One pass of water tests: true where the map shows water with nothing on top, false on land, null off screen. */
let probeMemo = null; // answers for the view as it stands; dropped when the map moves or draws new tiles
function waterProbe() {
  if (probeMemo) return probeMemo;
  const wIds = waterIds(), lIds = landIds(), ids = [...wIds, ...lIds], W = map.getContainer().clientWidth, H = map.getContainer().clientHeight, memo = new Map(), wet = new Set(wIds);
  if (!wIds.length) return () => true;
  // on the chart, when that is the map that shows, an arrow keeps to the water that the chart draws as well
  const chart = chartLayers(), street = waterMask(W, H), cw = street && chart && areaMask(W, H, chart.wet), cd = cw && areaMask(W, H, chart.dry, null, 0);
  const mask = cw ? (x, y) => street(x, y) && cw(x, y) && !(cd && cd(x, y)) : street, land = (x, y, m) => lIds.length > 0 && map.queryRenderedFeatures(m ? [[x - m, y - m], [x + m, y + m]] : [x, y], { layers: lIds }).length > 0;
  const probe = (x, y) => {
    if (x < 2 || y < 2 || x > W - 2 || y > H - 2) return null;
    const k = ((x / 2) | 0) * 100000 + ((y / 2) | 0); if (memo.has(k)) return memo.get(k);
    let r; try { if (mask) { r = mask(x, y) && !land(x, y, 0); memo.set(k, r); return r; } const fs = map.queryRenderedFeatures([x, y], { layers: ids }); r = fs.some((f) => wet.has(f.layer.id)) && !fs.some((f) => !wet.has(f.layer.id)); } catch (e) { r = true; }
    memo.set(k, r); return r;
  };
  // for the middle of an arrow: nothing drawn over the water within 1.5 px either, such as a narrow pier or bridge
  probe.map = S.base !== 'chart' ? 'street' : chart ? 'chart' : 'street only';
  const charted = (x, y) => !chart || (map.queryRenderedFeatures([x, y], { layers: chart.wet }).length > 0 && !(chart.dry.length && map.queryRenderedFeatures([[x - 1.5, y - 1.5], [x + 1.5, y + 1.5]], { layers: chart.dry }).length));
  probe.sure = (x, y) => { try { const g = map.unproject([x, y]); if (onIslet({ lat: g.lat, lon: g.lng }) || !charted(x, y)) return false; return !mask || (mask(x, y) && !land(x, y, 1.5)); } catch (e) { return true; } };
  // a first look in the picture alone: whether these points can be open water at all. It costs nothing, and in a narrow channel it settles most of them
  probe.might = (pts, x, y) => !mask || pts.every(([dx, dy]) => { const a = x + dx, b = y + dy; return a < 2 || b < 2 || a > W - 2 || b > H - 2 || mask(a, b); });
  return probeMemo = probe;
}
const clearPts = (probe, pts, x, y) => (!probe.might || probe.might(pts, x, y)) && pts.every(([dx, dy]) => probe(x + dx, y + dy) !== false);
/** The arrow as drawn, as a disc since it rotates, with a margin of clear water. */
function arrowPts(s, margin) {
  const rad = s * 0.42 + margin, out = [[0, 0]];
  for (const f of [0.5, 1]) for (let k = 0; k < 12; k++) { const a = (k / 12) * 2 * Math.PI; out.push([rad * f * Math.cos(a), rad * f * Math.sin(a)]); }
  return out;
}
/** Screen points of the badge on a side, relative to the marker centre, with a margin. */
function badgePts(el, side, margin) {
  const l = el.querySelector('.lbl'); if (!l || el.classList.contains('compact')) return [];
  const size = parseFloat(el.style.getPropertyValue('--s')) || 32, a = el.querySelector('.arw'), rot = a ? +a.dataset.dir - map.getBearing() : 0;
  const w = l.offsetWidth || 44, h = l.offsetHeight || 22, o = badgeAt(reach(shapeOf(a), size, rot), w, h, side);
  const x0 = o.x - margin, y0 = o.y - margin, x1 = x0 + w + 2 * margin, y1 = y0 + h + 2 * margin, out = [];
  for (let i = 0; i <= 3; i++) for (let j = 0; j <= 6; j++) out.push([x0 + ((x1 - x0) * j) / 6, y0 + ((y1 - y0) * i) / 3]);
  return out;
}
/** True if a straight line from a to b stays on open water (the fixed rule: no move across a barrier). */
function overWater(probe, a, b) {
  const n = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 3);
  for (let i = 1; i <= n; i++) if (probe(a.x + ((b.x - a.x) * i) / n, a.y + ((b.y - a.y) * i) / n) === false) return false;
  return true;
}
/** The water point an arrow belongs to: its own position, or the nearest water if that falls on land. It has water 2 px around it too, so
 *  an arrow's middle never sits on the shoreline itself. Where there is only a thread of water, a point on that, marked thin. */
const AROUND = [[2, 0], [-2, 0], [0, 2], [0, -2]];
function waterPoint(probe, q, maxPx) {
  const clear = (x, y) => AROUND.every(([a, b]) => probe(x + a, y + b) !== false) && (!probe.sure || probe.sure(x, y));
  let thin = null;
  if (probe(q.x, q.y) !== false) { if (clear(q.x, q.y)) return q; thin = q; }
  for (let r = 3; r <= maxPx; r += 3) {
    const n = Math.max(12, Math.round(r));
    for (let k = 0; k < n; k++) { const a = (k / n) * 2 * Math.PI, x = q.x + r * Math.cos(a), y = q.y + r * Math.sin(a); if (probe(x, y) !== true) continue; if (clear(x, y)) return { x, y }; thin ||= { x, y }; }
  }
  return thin && { x: thin.x, y: thin.y, thin: true };
}
/** The spot for an arrow of a size: nearest to its water point, reachable over open water, where it fits; tier says how well. */
function spot(probe, q, size, maxPx, free) {
  const home = waterPoint(probe, q, maxPx); if (!home || home.thin) return { pt: home || q, tier: 3 };
  for (const margin of [SHORE_PX, 0]) {
    const pts = arrowPts(size, margin);
    if (clearPts(probe, pts, home.x, home.y) && free(home.x, home.y)) return { pt: home, tier: margin ? 0 : 1 };
    for (let r = 4; r <= maxPx; r += 4) {
      const n = Math.max(16, Math.round(r / 2));
      for (let k = 0; k < n; k++) {
        const a = (k / n) * 2 * Math.PI, c = { x: home.x + r * Math.cos(a), y: home.y + r * Math.sin(a) };
        if (clearPts(probe, pts, c.x, c.y) && probe(c.x, c.y) === true && free(c.x, c.y) && overWater(probe, home, c) && (!probe.sure || probe.sure(c.x, c.y))) return { pt: c, tier: margin ? 0 : 1 };
      }
    }
  }
  return { pt: home, tier: 2 }; // narrow water: stays on its water point and may overlap the shore (rule 4)
}
/** Water all round for 300 m or more: the harbor model has flow in all nine cells around the point, none of them on land. */
function offShore([lon, lat]) {
  const M = S.model; if (!M) return false;
  const g = M.g, r = Math.round((lat - g.oy) / g.dy), c = Math.round((lon - g.ox) / g.dx), land = cellsOnLand(g);
  for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) { const k = (r + i) * g.nx + c + j; if (!M.idx.has(k) || land.has(k)) return false; }
  return true;
}
/** Find each arrow's spot at full size and as a small arrow. Done once per zoom step, with the street map's shapes in; which of
 *  the two is drawn, and where the speed goes, is settled in layoutSpeeds. An arrow that has its spot keeps it until the zoom changes. */
function placeArrows(list, probe, isModel) {
  const drawn = streetDrawn(), z = map.getZoom(), taken = [], out = { same: 0, moved: 0, kept: 0 }, any = () => true;
  const free = (x, y) => !isModel || !taken.some((o) => Math.abs(o.x - x) < 48 && Math.abs(o.y - y) < 48);
  for (const m of list) {
    const el = m.getElement(), orig = m._orig; if (!orig) continue;
    const size = +el.dataset.size || 32, shape = size + (el.querySelector('[data-shape]') || { dataset: {} }).dataset.shape;
    if (el.dataset.wz && Math.abs(z - +el.dataset.wz) < 0.75 && el.dataset.ws === shape && z >= FAR_Z === +el.dataset.wz >= FAR_Z && stillGood(m, el, probe, size)) { taken.push(map.project(m._full || m.getLngLat())); continue; }
    const q = map.project(orig), W = map.getContainer().clientWidth, H = map.getContainer().clientHeight;
    if (q.x < 0 || q.y < 0 || q.x > W || q.y > H) continue; // judged once it is on screen
    const cap = (s) => (z < FAR_Z ? FAR_PX : s * MOVE_SIZES), ll = (pt) => { if (pt === q) return orig; const u = map.unproject([pt.x, pt.y]); return [u.lng, u.lat]; };
    // the shore is not known here yet: an arrow well off it is drawn on its own checked spot, and stays until the zoom changes. One
    // near the shore waits for the street map, which zoomed out draws the shore a little off where it is, for up to SHORE_MAX
    if (!drawn && Date.now() - movedAt < SHORE_MAX && !offShore(orig)) continue;
    const own = { pt: q, tier: 1 }, full = drawn ? spot(probe, q, size, cap(size), free) : own, small = drawn ? spot(probe, q, SMALL, cap(SMALL), any) : own;
    if (small.tier === 3 && full.tier !== 3) small.pt = full.pt; // within a small arrow's reach there is no water, within the full one's there is
    if (full.tier === 3) out.kept++; else if (full.pt === q) out.same++; else out.moved++;
    m._full = ll(full.pt); m._small = ll(small.pt); m.setLngLat(el.classList.contains('compact') ? m._small : m._full); taken.push(full.pt);
    el.dataset.tier = full.tier; if (isModel) { el.dataset.dry = full.tier === 3 ? 1 : ''; if (full.tier === 3) el.classList.add('off'); } // no water near it: a model arrow is left out, never drawn on land
    el.dataset.wz = z.toFixed(2); el.dataset.ws = shape; el.dataset.seen = seen(probe, m, size); el.classList.remove('wait');
  }
  return out;
}
/** What an arrow's spot was judged by: which map showed, and whether all of the arrow was in the picture. Beyond its edge nothing is known about the shore. */
function seen(probe, m, size) {
  const p = map.project(m._full || m.getLngLat()), c = map.getContainer(), e = size * 0.42 + 2;
  return probe.map + (p.x < e || p.y < e || p.x > c.clientWidth - e || p.y > c.clientHeight - e ? ', partly' : ', whole');
}
/** An arrow keeps its spot until the zoom changes, unless more of the map can be seen than when it was chosen, and the arrow turns out to stand on land or had found no spot clear of the shore. */
function stillGood(m, el, probe, size) {
  if (!streetDrawn() || el.dataset.seen === undefined || probe.map === 'street only') return true;
  const now = seen(probe, m, size); if (now === el.dataset.seen || now.endsWith('partly') && el.dataset.seen.startsWith(probe.map)) return true;
  const p = map.project(m.getLngLat()), c = map.getContainer(); if (p.x < 2 || p.y < 2 || p.x > c.clientWidth - 2 || p.y > c.clientHeight - 2) return true;
  if (!(+el.dataset.tier > 1) && (!probe.sure || probe.sure(p.x, p.y))) { el.dataset.seen = now; return true; }
  return false;
}
/** Test hook (section 04 audit): for every arrow on screen, how far it moved, whether the move crossed land, and how
 *  much of the arrow and its badge, as drawn, sits off water. */
export function arrowAudit() {
  if (!map) return [];
  const probe = waterProbe(), z = map.getZoom(), rows = [];
  for (const [kind, set] of [['station', markers.cur], ['model', markers.model]]) for (const [id, m] of set) {
    const el = m.getElement(); if (el.classList.contains('off') || el.classList.contains('still') || !m._orig) continue;
    const p = map.project(m.getLngLat()), o = map.project(m._orig), W = map.getContainer().clientWidth, H = map.getContainer().clientHeight;
    if (p.x < 0 || p.y < 0 || p.x > W || p.y > H) continue;
    const mpp = (40075016.686 * Math.cos((m._orig[1] * Math.PI) / 180)) / (512 * 2 ** z);
    const home = waterPoint(probe, o, 200) || o;
    const arrowDry = arrowPts(parseFloat(el.style.getPropertyValue('--s')) || 32, 0).filter(([dx, dy]) => probe(p.x + dx, p.y + dy) === false).length;
    const side = el.dataset.bside || 'below', bp = badgePts(el, side, 0), badgeDry = bp.filter(([dx, dy]) => probe(p.x + dx, p.y + dy) === false).length;
    rows.push({ kind, id, name: el.getAttribute('aria-label') || '', movedM: Math.round(Math.hypot(p.x - o.x, p.y - o.y) * mpp), movedPx: Math.round(Math.hypot(p.x - o.x, p.y - o.y)),
      crossed: !overWater(probe, home, p), arrowDry, arrowPts: 25, badgeDry, badgePts: bp.length, side, tier: +(el.dataset.tier || 0), badge: !el.classList.contains('compact') });
  }
  return rows;
}
/** Screen offsets that must be water for a marker: centre, arrow tips, and the speed badge for current arrows. */
function footprint(el) {
  if (!el.classList.contains('cur')) return [[0, 0]];
  const s = parseFloat(el.style.getPropertyValue('--s')) || 32, r = s * 0.42, by = s / 2 + 14;
  return [[0, 0], [r, 0], [-r, 0], [0, r], [0, -r], [0, by], [-26, by], [26, by]];
}

/** The map at a new starting place, at once: it was behind the search, so there is nothing to follow. */
export function openAt(p) {
  if (!map) return; userMoved = false; aim = null; clearTimeout(viewTimer);
  map.jumpTo({ center: [p.lon, p.lat], zoom: p.zoom || 13.6, bearing: 0, padding: padFor(sheetPad) });
}
export function flyTo(p, padBottom) {
  if (!map) return; aim = null;
  map.easeTo({ center: [p.lon, p.lat], zoom: Math.max(map.getZoom(), p.zoom || 13.6), padding: padFor(padBottom), duration: 500 });
}
/** The map goes to a starting place as openAt does, but seen to move, because it was in view. The sheet can take its new size on the way: the
 *  zoom the map is going to is kept for that (setPadding). */
let aim = null;
export function goTo(p, padBottom) {
  if (!map) return; userMoved = false; clearTimeout(viewTimer); aim = { zoom: p.zoom || 13.6 };
  map.easeTo({ center: [p.lon, p.lat], zoom: aim.zoom, padding: padFor(padBottom), duration: 700 });
}
/** Keep the map's centre in the visible area above the sheet; until the user moves the map, keep the reference centred there. */
const padFor = (bottom) => ({ top: 0, left: innerWidth >= 900 ? 450 : 0, right: 0, bottom: bottom || 0 });
export function setPadding(bottom) {
  if (!map) return;
  if (bottom !== sheetPad) { sheetPad = bottom; supSoon(); } // the visible part of the map changed: give the speeds out again
  const padding = padFor(bottom);
  if (!userMoved && !S.focus && !S.view) map.easeTo({ center: [S.ref.lon, S.ref.lat], padding, duration: 300, ...aim }); else map.setPadding(padding);
}

/** The harbors of western Long Island Sound, by NOAA's chart: the street map leaves most of them without a name. [name, west, south, east,
 *  north], the small ones first. */
const HARBORS = [['Greenwich Harbor', -73.63, 41.01, -73.622, 41.019], ['Cos Cob Harbor', -73.602, 41.017, -73.589, 41.029], ['Mianus River', -73.6, 41.029, -73.588, 41.043], ['Greenwich Cove', -73.589, 41.003, -73.566, 41.035],
  ['Stamford Harbor', -73.557, 41.015, -73.529, 41.049], ['Westcott Cove', -73.523, 41.026, -73.506, 41.043], ['Cove Harbor', -73.508, 41.036, -73.489, 41.049], ['Port Chester Harbor', -73.665, 40.976, -73.656, 40.989],
  ['Milton Harbor', -73.704, 40.944, -73.691, 40.959], ['Mamaroneck Harbor', -73.738, 40.932, -73.704, 40.95], ['Captain Harbor', -73.65, 40.988, -73.583, 41.018], ['Mill Neck Creek', -73.575, 40.888, -73.549, 40.906],
  ['Oyster Bay Harbor', -73.55, 40.866, -73.497, 40.888], ['Cold Spring Harbor', -73.496, 40.858, -73.461, 40.902], ['Oyster Bay', -73.522, 40.888, -73.478, 40.922], ['Lloyd Harbor', -73.485, 40.906, -73.431, 40.924],
  ['Huntington Harbor', -73.445, 40.89, -73.42, 40.907], ['Huntington Bay', -73.44, 40.907, -73.4, 40.945], ['Hempstead Harbor', -73.695, 40.801, -73.644, 40.872], ['Manhasset Bay', -73.74, 40.8, -73.699, 40.849]];
/** Nearest water names from the basemap's own labels (OpenMapTiles water_name): the nearest small cove or inlet
 *  (point label) and the nearest larger bay (line label), each with its distance in nmi, within 2.5 nmi. */
export function waterNames(pt) {
  const out = { small: null, large: null, river: null };
  if (!map) return out;
  const st = map.getStyle() || {}, src = Object.keys(st.sources || {}).find((k) => st.sources[k].type === 'vector');
  if (!src) return out;
  // up the Hudson the street map names many creeks, ponds and side rivers, and draws their lines out to the middle of the Hudson. Each names
  // only its own water: right on it, and with the middle of the Hudson over half a mile off.
  const upriver = pt.lat > 40.95 && pt.lon < -73.8, side = (name) => upriver && !/^hudson river|^tappan zee| bay$/i.test(name), aside = (name, d) => d > 0.15 && side(name); let hudson = null;
  let feats = [];
  try { feats = map.querySourceFeatures(src, { sourceLayer: 'water_name' }); } catch (e) { return out; }
  for (const f of feats) {
    const name = (f.properties && (f.properties['name:en'] || f.properties['name:latin'] || f.properties.name)) || ''; if (!name) continue;
    const g = f.geometry, small = g.type === 'Point' || g.type === 'MultiPoint';
    const pts = g.type === 'Point' ? [g.coordinates] : g.type === 'MultiPoint' || g.type === 'LineString' ? g.coordinates : g.type === 'MultiLineString' ? g.coordinates.flat() : [];
    for (const [lon, lat] of pts) { const d = nm(pt, { lat, lon }); const k = small ? 'small' : 'large'; if (d <= 2.5 && !aside(name, d) && (!out[k] || d < out[k].d)) out[k] = { name, d }; }
  }
  // the river whose middle line, on the street map, runs nearest: the Hudson has no other name on the map between its launches
  try { feats = map.querySourceFeatures(src, { sourceLayer: 'waterway' }); } catch (e) { feats = []; }
  const ky = 60, kx = 60 * Math.cos((pt.lat * Math.PI) / 180);
  for (const f of feats) {
    const p = f.properties || {}, name = p['name:en'] || p['name:latin'] || p.name; if (!name || p.class !== 'river') continue;
    for (const line of f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) for (let i = 1; i < line.length; i++) {
      const ax = (line[i - 1][0] - pt.lon) * kx, ay = (line[i - 1][1] - pt.lat) * ky, bx = (line[i][0] - pt.lon) * kx - ax, by = (line[i][1] - pt.lat) * ky - ay, t = Math.max(0, Math.min(1, -(ax * bx + ay * by) / (bx * bx + by * by || 1))), d = Math.hypot(ax + t * bx, ay + t * by);
      if (upriver && name === 'Hudson River' && d <= 2 && !(hudson && hudson.d <= d)) hudson = { name, d };
      if (d <= 1 && !aside(name, d) && (!out.river || d < out.river.d)) out.river = { name, d };
    }
  }
  // on a piece of the map without the river's line: the lake that the river is filed as
  if (!out.river) try { const q = map.project([pt.lon, pt.lat]), ids = map.getStyle().layers.filter((l) => l['source-layer'] === 'water' && l.type === 'fill').map((l) => l.id), f = map.queryRenderedFeatures([q.x, q.y], { layers: ids }).find((w) => STILL.test(w.properties.class || '') && riverLake(w, riverLines)); if (f) out.river = { name: riverLake(f, riverLines), d: 0 }; } catch (e) { /* off the map */ }
  if (!(out.small && out.small.d <= 0.2)) { const h = HARBORS.find(([, w, s, e, n]) => pt.lon > w && pt.lon < e && pt.lat > s && pt.lat < n); if (h) out.small = { name: h[0], d: 0 }; }
  if (!out.large && pt.lon > -73.75 && pt.lon < -73.425 && pt.lat > 40.87 && pt.lat < 41.05) out.large = { name: 'Long Island Sound', d: 0 }; // between the harbors
  if (hudson && hudson.d <= 0.5) { out.river = hudson; if (out.small && side(out.small.name)) out.small = null; if (out.large && side(out.large.name)) out.large = null; } else if (!out.river) out.river = hudson;
  return out;
}

export const resetNorth = () => map && map.easeTo({ bearing: 0, duration: 250 });
export const bearing = () => (map ? map.getBearing() : 0);
export const resize = () => map && map.resize();
