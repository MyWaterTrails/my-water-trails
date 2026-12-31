// Nautical Chart (MWT-039, owner approved Dec 24; brought into the app Dec 26, MWT-061): NOAA ENC vector chart
// (75 harbor-scale cells: New York Harbor, the Hudson to Newburgh and Beacon, Long Island Sound to Stamford, in one PMTiles file) drawn over a muted street map, exactly as on the approved
// comparison page (water-trail-explorer prototype/basemap-compare b802b7a). Beyond the chart cells the muted street
// map continues (owner, Dec 26). The layers are built the first time Nautical Chart is chosen, then shown or hidden.
// The Standard map stays loaded underneath, so water checks and arrow placement keep using its water geometry.
import { noDepthSource, stripesAfterChart, drawStripes } from './nodepth.js';
// Test address: chart v10 waits on the branch change/hudson-chart-file. Before a merge it goes to the tiles bucket beside v8, and this line changes.
export const CHART_URL = 'https://raw.githubusercontent.com/MyWaterTrails/my-water-trails/1337ec4fa8b82c007e214c87480240a805ba47f6/mwt-enc-nyc-hudson-sound-v10.pmtiles';
const LIBERTY = 'https://tiles.openfreemap.org/styles/liberty';
let ids = [], built = null, stripes = [];
// Street map water names that NOAA's chart does not name (checked against the NYC harbor charts, Dec 2026).
// Water name tiers (from the size of each named NOAA area, with hand corrections). Tiers set size and placement priority only.
// 0 = large bay (19 px, zoom 11 to 14.5); 1 = river or strait (19 px); 2 to 4 = channels, flats and local names (16 px, as before tiers).
// 9 = administrative or project title (anchorage areas, traffic schemes, dredging projects): not shown on the map.
const NAME_TIER = {"Ambrose Channel": 2, "Anchorage Channel": 2, "Arthur Kill": 1, "Arthur Kill Channel": 2, "Bay Ridge Channel": 2, "Bay Ridge Flats": 3, "Beach Channel": 3, "Belford Harbor and Compton Creek Channel": 9, "Buttermilk Channel": 2, "Captain Harbor": 2, "City Island Harbor": 3, "Cold Spring Harbor": 2, "Cos Cob Harbor": 3, "East Bank": 3, "East River": 1, "East River Channel": 2, "East River Channel - Reach J": 9, "East River Channel - Reach K": 9, "East Rockaway Inlet": 3, "Eastchester Bay": 2, "False Hook": 2, "False Hook Channel": 3, "Flushing  Bay": 2, "Flushing Bay": 3, "Flushing Bay, Cape Ruth": 9, "Flushing Bay, College Point South": 9, "Flushing Bay, Southeast Area": 9, "Flushing Bay, Southwest Area": 9, "Flushing Bay, West Area": 9, "Flynns Knoll": 3, "Grass Hassock Channel": 3, "Grassy Bay": 3, "Gravesend Bay": 3, "Great Kills Harbor": 2, "Greenwich Cove": 3, "Greenwich Harbor": 3, "Hackensack River": 2, "Hackensack River Channel": 3, "Harlem River": 1, "Hastings-on-Hudson": 9, "Haverstraw Bay": 0, "Hell Gate": 2, "Hempstead Harbor": 2, "Hudson River": 1, "Hudson River Channel": 2, "Huntington Bay": 2, "Island Channel": 3, "Jamaica Bay": 0, "Keyport Harbor": 3, "Kill Van Kull": 1, "Kill Van Kull Channel": 2, "Larchmont Harbor": 3, "Little Neck Bay": 2, "Lloyd Harbor": 3, "Long Island Sound": 0, "Long Island Sound Marine Inspection and Captain of the Port Zone": 9, "Lower Bay": 0, "Lower Bay , Raritan Bay Channel and Arthur Kill Channel": 9, "Lower Bay - Ambrose Channel": 9, "Lower Bay Channel": 2, "Lower Bay, Raritan Bay Channel": 9, "Lower Bay, Raritan Bay Channel and Arthur Kill Channel": 9, "Main Ship Channel": 2, "Mamaroneck Harbor": 3, "Manhasset Bay": 2, "Manhattan, Fort Washington Point Anchorage Are": 9, "Mianus River": 3, "Mill Neck Creek": 3, "Milton Harbor": 3, "Navy Terminal Channel": 2, "New Jersey Pierhead Channel": 3, "Newark Bay": 0, "Newark Bay Channel": 2, "North Atlantic Ocean": 0, "North Channel": 2, "Off New York Traffic Separation Scheme": 9, "Old Orchard Shoal": 2, "Oyster Bay": 2, "Oyster Bay Harbor": 2, "Oyster Bay Harbor Anchorae Area": 9, "Passaic River": 3, "Pierhead Channel": 3, "Port Chester Harbor": 3, "Port Elizabeth Branch Reach Channel": 3, "Port Jersey Channel": 3, "Port Newark Channel": 3, "Pumpkin Patch Channel": 3, "Raritan Bay": 0, "Raritan River": 3, "Raritan River Channel": 3, "Red Hook Channel": 3, "Rockaway Inlet": 2, "Rockaway Inlet/Jamaica Bay Federal Navigation Channel": 9, "Romer Shoal": 2, "Round Shoal": 3, "Sandy Hook Bay": 0, "Sandy Hook Channel": 2, "Sandy Hook and Raritan Bay Channels": 9, "Sheffield Island Harbor": 3, "South Brother Island Channel": 3, "Stamford Harbor": 2, "Stamford Harbor Anchorage": 9, "Swash Channel": 3, "Tappan Zee": 0, "The Narrows": 1, "West Bank": 3, "Westcott Cove": 3, "Yonkers, Greystone Station": 9, "Yonkers, JFK Marina": 9, "Yonkers, North Glenwood": 9};
// Names NOAA's harbor-scale cells do not carry as an area name. "Upper Bay" follows NOAA's own usage (chart 12327, Upper Bay anchorages).
const MWT_NAMES = { type: 'FeatureCollection', features: [{ type: 'Feature', properties: { name: 'Upper Bay', tier: 0 }, geometry: { type: 'Point', coordinates: [-74.0450, 40.6600] } } ] };
const OSM_WATER_NAMES = ["Barretto Cove", "Bashes Creek", "Bellmans Creek", "Betts Creek", "Black Bank Creek", "Bound Creek", "Bridge Creek", "Cornell Creek", "Deep Creek", "Doctor Creek", "East Creek", "Eleventh Street Basin", "Elizabeth River", "Goose Creek", "Goose Hill Channel", "Gowanus Canal", "Hammond Cove", "Hammond Creek", "Harlem River Ship Canal", "Harsimus Cove", "Hawtree Creek", "Head of Bay", "Kingsland Creek", "Little Basin", "Luyster Creek", "Marshes Creek", "Mitchell's Creek", "Mitchells Creek", "Monroe Inlet", "Moonachie Creek", "Morses Creek", "Neck Creek", "North Cove", "Old Place Creek", "Palmer Inlet", "Paunpeck Creek", "Pelham Bay", "Pierson's Creek", "Piles Creek", "Port Elizabeth Branch Reach", "Port Newark Inshore Reach East", "Pugsley's Creek", "Ralph\u2019s Creek", "Rum Creek", "Saw Mill Creek", "Sawmill Creek", "Secaucus Creek", "Seventh Street Basin", "Simonsons Creek", "Sixth Street Basin", "Sleight Creek", "Smiths Creek", "Spring Creek", "Spuyten Duyvil Creek", "The Lagoon", "Third River", "Wagner Cove", "West Creek"];

function streetBase(m, libertyStyle, under, water) {
  const pre = 'hc-osm-', add = (L) => { L.layout = { ...(L.layout || {}), visibility: 'none' }; m.addLayer(L, under); ids.push(L.id); };
  let first = null;
  for (const l of libertyStyle.layers) {
    // Chart view: roads in quiet greys, no street names or road shields; places, parks and landmarks stay.
    if (l['source-layer'] === 'transportation_name' && (/shield|ref/.test(l.id) || (l.layout && l.layout['icon-image']))) continue;
    // Points of interest: only water-relevant ones keep an icon (ferry terminals, marinas and boat ramps);
    // parks and beaches keep their name without an icon; everything else (shops, food, viewpoints, transit, schools) is hidden.
    // Water names: NOAA's chart labels come first (one per place). The street map's water and creek names are shown
    // only where NOAA has no name of its own: tidal canals, creeks, coves and basins on or beside NOAA-charted water
    // (e.g. Gowanus Canal, Harsimus Cove, North Cove). Ponds, fountains and inland brooks are left out.
    if (l.type === 'symbol' && (l['source-layer'] === 'water_name' || l['source-layer'] === 'waterway')) {
      add({ ...l, id: pre + l.id, source: l.source, filter: ['all', l.filter || true, ['in', ['coalesce', ['get', 'name:latin'], ['get', 'name']], ['literal', OSM_WATER_NAMES]]],
        layout: { ...(l.layout || {}), 'text-font': ['Noto Sans Italic'], 'text-size': 16 },
        paint: { ...(l.paint || {}), 'text-color': '#0E2236', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 } });
      continue;
    }
    if (l.id === 'poi_transit' || l.id === 'airport' || l.id === 'road_area_pattern' || /^tunnel/.test(l.id)) continue;
    if (l['source-layer'] === 'poi') {
      const base = l.filter || true;
      add({ ...l, id: pre + l.id, source: l.source, paint: { ...(l.paint || {}), 'text-color': '#15191B', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 }, filter: ['all', base, ['match', ['get', 'class'], ['harbor', 'ferry_terminal'], true, false]] });
      const layout = { ...(l.layout || {}) }; delete layout['icon-image']; layout['text-offset'] = [0, 0]; layout['text-anchor'] = 'center';
      add({ ...l, id: pre + l.id + '-names', source: l.source, layout, paint: { ...(l.paint || {}), 'text-color': '#15191B', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 }, filter: ['all', base, ['match', ['get', 'class'], ['park', 'beach'], true, false]] });
      if (!first && /^(tunnel|road|highway|bridge|aeroway|railway)/.test(l.id)) first = pre + l.id;
      continue;
    }
    const L = { ...l, id: pre + l.id }; 
    if (l['source-layer'] === 'transportation_name') {
      L.minzoom = Math.max(/major/.test(l.id) ? 13 : 14, l.minzoom || 0);
      // Street names step back at zoom 13 so the water reads first; full size and near-black from 14, for finding landings.
      L.layout = { ...(l.layout || {}), 'text-size': ['interpolate', ['linear'], ['zoom'], 13, 11.5, 14, 12.5, 16, 13.5] };
      L.paint = { ...(l.paint || {}), 'text-color': ['interpolate', ['linear'], ['zoom'], 13, '#5A6064', 14, '#2A2F32', 15, '#1A1E20'], 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 };
    }
    if (l.type === 'line' && l['source-layer'] === 'transportation' && !/rail|ferry|path|aeroway/.test(l.id)) {
      L.paint = { ...(l.paint || {}), 'line-color': /casing/.test(l.id) ? '#C3C2B4' : /motorway|trunk|primary/.test(l.id) ? '#F6F5F0' : '#EEEDE6' };
    }
    // Place and neighbourhood names on land: dark grey with a solid white halo, readable on land and park colours.
    // Place names on land step back below zoom 13 so they never outweigh the water names; islands get their own layer below.
    if (l.type === 'symbol' && l['source-layer'] === 'place') {
      L.paint = { ...(l.paint || {}), 'text-color': ['interpolate', ['linear'], ['zoom'], 11, '#5A6064', 13, '#2A2F32', 14, '#15191B'], 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 };
      L.layout = { ...(l.layout || {}), 'text-size': ['interpolate', ['linear'], ['zoom'], 10, 11, 13, 12.5, 15, 14] };
      if (l.id === 'label_other') L.filter = ['all', l.filter || true, ['!', ['match', ['get', 'class'], ['island', 'islet'], true, false]]];
    }
    if (l.type === 'fill-extrusion') { add({ id: pre + l.id, type: 'fill', source: l.source, 'source-layer': l['source-layer'], minzoom: l.minzoom, filter: l.filter, paint: { 'fill-color': '#CBCABC', 'fill-outline-color': '#B5B4A6' } }); continue; }
    if (l.type === 'background') L.paint = { ...(l.paint || {}), 'background-color': '#DAD9CA' };
    // Under the chart, all water starts in the lightest chart blue. Inside the chart's area the stripes for water without a depth
    // go over it (e.g. Gowanus Canal), and the chart's own depths over those.
    if (l.type === 'fill' && l['source-layer'] === 'water') L.paint = { ...(l.paint || {}), 'fill-color': '#D3E8F6' };
    if (l.type === 'line' && l['source-layer'] === 'waterway') L.paint = { ...(l.paint || {}), 'line-color': '#A9CCE6' };
    if (l.type === 'fill' && l['source-layer'] === 'landuse') L.paint = { ...(l.paint || {}), 'fill-color': '#D5D4C5', 'fill-opacity': 0.6 };
    if (l.type === 'fill' && l['source-layer'] === 'building') L.paint = { ...(l.paint || {}), 'fill-color': '#CBCABC', 'fill-outline-color': '#BDBCAE' };
    add(L);
    if (water && l.type === 'fill' && l['source-layer'] === 'water') { const id = `hc-nodepth-${l.id}`; stripes.push(id); add({ id, type: 'fill', source: water, 'source-layer': 'water', filter: ['all', l.filter || true, ['!=', ['get', 'class'], 'swimming_pool']], paint: { 'fill-pattern': 'mwt-nodepth', 'fill-opacity': 0, 'fill-opacity-transition': { duration: 150 } } }); }
    if (!first && /^(tunnel|road|highway|bridge|aeroway|railway)/.test(l.id)) first = L.id;
  }
  // Island names (street map): large islands from zoom 11, named islands such as Governors Island from 12, marsh islands from 14.
  add({ id: pre + 'islands', type: 'symbol', source: 'openmaptiles', 'source-layer': 'place', minzoom: 11,
    filter: ['all', ['match', ['get', 'class'], ['island', 'islet'], true, false], ['!', ['in', '(historical)', ['coalesce', ['get', 'name'], '']]], ['<=', ['coalesce', ['get', 'rank'], 9], ['step', ['zoom'], 3, 12, 5, 14, 9]]],
    layout: { 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': ['Noto Sans Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 11, 12, 14, 13.5], 'text-max-width': 7, 'symbol-sort-key': 1 },
    paint: { 'text-color': '#15191B', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.8 } });
  return first;
}

/* Fill patterns drawn once per map: pale stripes on blue for water without a depth, magenta diagonal hatch for restricted zones, blue ripples for rough water. */
function chartPatterns(m) {
  if (!m.hasImage('mwt-nodepth')) { const c = document.createElement('canvas'), n = 18; c.width = c.height = n; const g = c.getContext('2d'); drawStripes(g, n); m.addImage('mwt-nodepth', g.getImageData(0, 0, n, n), { pixelRatio: 2 }); }
  const mk = (id, draw) => { if (m.hasImage(id)) return; const c = document.createElement('canvas'); c.width = c.height = 16; const g = c.getContext('2d'); draw(g); m.addImage(id, g.getImageData(0, 0, 16, 16), { pixelRatio: 2 }); };
  mk('mwt-hatch', (g) => { g.strokeStyle = 'rgba(194,24,91,0.55)'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(-4, 20); g.lineTo(20, -4); g.moveTo(-12, 12); g.lineTo(12, -12); g.moveTo(4, 28); g.lineTo(28, 4); g.stroke(); });
  if (!m.hasImage('mwt-light')) { const c = document.createElement('canvas'); c.width = 14; c.height = 22; const g = c.getContext('2d'); g.translate(3, 20); g.rotate(Math.PI / 6); g.fillStyle = 'rgba(176,48,110,0.9)'; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(-4, -6, -3, -14, 0, -17); g.bezierCurveTo(3, -14, 4, -6, 0, 0); g.fill(); m.addImage('mwt-light', g.getImageData(0, 0, 14, 22), { pixelRatio: 2 }); }
  mk('mwt-rips', (g) => { g.strokeStyle = 'rgba(36,85,111,0.7)'; g.lineWidth = 1.2; for (const y of [4, 12]) { g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(4, y - 3, 8, y + 3, 16, y); g.stroke(); } });
}

function pmtChart(m, before, top) {
  const src = 'hc-pmt', street = true;
  m.addSource(src, { type: 'vector', url: 'pmtiles://' + CHART_URL, attribution: 'NOAA ENC · Not for navigation' });
  // On the street map: no chart land, structure fills or place names (the street map has them); outlines and water only.
  const SKIP = new Set(['land']);
  const L = (id, type, layer, paint, extra) => { if (street && SKIP.has(id)) return; const id2 = `${src}-${id}`; m.addLayer({ id: id2, type, source: src, 'source-layer': layer, paint, ...(extra || {}), layout: { ...((extra || {}).layout || {}), visibility: 'none' } }, (type === 'symbol' || type === 'circle') ? top : before); ids.push(id2); };
  // Chart areas and lines sit under the street map's roads; chart marks and text sit on top, so roads never hide a buoy or a clearance.
  const POLY = ['==', ['geometry-type'], 'Polygon'], LINE = ['==', ['geometry-type'], 'LineString'], PT = ['==', ['geometry-type'], 'Point'];
  const FT = (k) => ['round', ['*', ['to-number', ['get', k], 0], 3.28084]];
  // Chart land colour under everything: areas with no water feature read as land or structure, never as a hole.
  if (!street) m.addLayer({ id: `${src}-base`, type: 'background', paint: { 'background-color': '#F2E6B8' } });
  // Water by charted depth (metres in the data): drying, 0–6 ft, 6–18 ft, 18–30 ft, deeper.
  const DEPTH = ['step', ['to-number', ['get', 'DRVAL1'], 0], '#C2D9AC', 0, '#7DB6E3', 1.8, '#A3CCEC', 5.4, '#BFDCF2', 9.1, '#D3E8F6'];
  L('depth', 'fill', 'depth_area', { 'fill-color': DEPTH });
  // A dredged channel gets the color of the depth NOAA lists for it, so a deep ship canal stays pale and a 2-foot channel does not
  // look deep. Without a listed depth it is left to the stripes below.
  L('dredged', 'fill', 'dredged', { 'fill-color': DEPTH }, { filter: ['has', 'DRVAL1'] });
  // NOAA's own "unsurveyed" areas, mostly beside piers, have no depth either: the same stripes (owner's pick, Dec 27).
  L('unsurv', 'fill', 'unsurveyed', { 'fill-pattern': 'mwt-nodepth' });
  L('dredgedl', 'line', 'dredged', { 'line-color': '#8A9BA8', 'line-width': 0.7, 'line-dasharray': [4, 2] }, { minzoom: 13 });
  L('land', 'fill', 'land', { 'fill-color': '#F2E6B8' });
  L('struct', 'fill', 'shoreline_construction', { 'fill-color': street ? '#D0CFC0' : '#D8CDA6' }, { filter: POLY });
  L('pontoon', 'fill', 'pontoon', { 'fill-color': street ? '#D0CFC0' : '#D8CDA6' }, { filter: POLY });
  L('fdock', 'fill', 'floating_dock', { 'fill-color': street ? '#D0CFC0' : '#D8CDA6' });
  L('hulk', 'fill', 'hulk', { 'fill-color': '#B9B09A' }, { filter: POLY });
  L('fair', 'line', 'fairway', { 'line-color': '#6D4C8F', 'line-width': 0.9, 'line-dasharray': [6, 3], 'line-opacity': 0.8 }, { filter: POLY });
  // Restricted areas (IHO Standard Display): dashed magenta outline only, the chart convention. Kinds come from NOAA's own notes;
  // temporary event rules, the no-discharge zone and ship-only rules were left out when the file was built.
  L('restr', 'line', 'restricted', { 'line-color': '#B0306E', 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.8, 16, 1.4], 'line-dasharray': [3, 2], 'line-opacity': ['match', ['get', 'zone'], 'other', 0.45, 0.85] }, { minzoom: 12 });
  L('anch', 'line', 'anchorage', { 'line-color': '#7B1FA2', 'line-width': 1, 'line-dasharray': [2, 2], 'line-opacity': 0.7 }, { minzoom: 13 });
  L('drying', 'line', 'contour', { 'line-color': '#5E6B60', 'line-width': ['interpolate', ['linear'], ['zoom'], 12, 0.8, 17, 1.6], 'line-dasharray': [0.6, 1.8] }, { minzoom: 12, filter: ['==', ['to-number', ['get', 'VALDCO'], -1], 0] });
  L('kelp', 'fill', 'kelp', { 'fill-color': '#7A9A5A', 'fill-opacity': 0.25 }, { minzoom: 12, filter: POLY });
  L('kelpl', 'line', 'kelp', { 'line-color': '#5F7F45', 'line-width': 0.8, 'line-dasharray': [2, 2] }, { minzoom: 12, filter: POLY });
  L('kelpp', 'symbol', 'kelp', { 'text-color': '#2F4620' }, { minzoom: 13, filter: PT, layout: { 'text-field': '⌇', 'text-size': 14, 'text-font': ['Noto Sans Regular'], 'text-allow-overlap': true } });
  L('contour', 'line', 'contour', { 'line-color': '#7A9CB3', 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 0.4, 16, 1] }, { minzoom: 11 });
  L('shore', 'line', 'shoreline_construction', { 'line-color': '#6A6A6A', 'line-width': ['interpolate', ['linear'], ['zoom'], 11, 0.5, 17, 1.4] }, { minzoom: 11 });
  L('pontl', 'line', 'pontoon', { 'line-color': '#6A6A6A', 'line-width': 0.8 }, { minzoom: 12 });
  L('coast', 'line', 'coast', { 'line-color': '#3B3B3B', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 0.5, 16, 1.3] });
  L('bridgef', 'fill', 'bridge', { 'fill-color': '#9A9A9A', 'fill-opacity': 0.75 }, { filter: POLY });
  L('bridgel', 'line', 'bridge', { 'line-color': '#5A5A5A', 'line-width': ['interpolate', ['linear'], ['zoom'], 10, 0.6, 17, 1.2] });
  // Soundings: from zoom 14 shallower numbers win where labels collide; from zoom 15 every NOAA sounding is drawn.
  L('sound', 'symbol', 'sounding', { 'text-color': '#111820', 'text-halo-color': 'rgba(255,255,255,0.9)', 'text-halo-width': 1.2 }, { minzoom: 12, maxzoom: 15, layout: { 'text-field': ['to-string', FT('DEPTH')], 'text-size': ['interpolate', ['linear'], ['zoom'], 12, 12, 15, 12.5, 18, 14], 'text-font': ['Noto Sans Regular'], 'text-padding': ['interpolate', ['linear'], ['zoom'], 12, 6, 14, 2, 15, 0], 'symbol-sort-key': ['to-number', ['get', 'DEPTH'], 99] } });
  L('soundhi', 'symbol', 'sounding', { 'text-color': '#111820', 'text-halo-color': 'rgba(255,255,255,0.9)', 'text-halo-width': 1.2 }, { minzoom: 15, layout: { 'text-field': ['to-string', FT('DEPTH')], 'text-size': ['interpolate', ['linear'], ['zoom'], 12, 12, 15, 12.5, 18, 14], 'text-font': ['Noto Sans Regular'], 'text-padding': 0, 'text-allow-overlap': true, 'symbol-sort-key': ['to-number', ['get', 'DEPTH'], 99] } });
  L('cntlbl', 'symbol', 'contour', { 'text-color': '#102536', 'text-halo-color': '#fff', 'text-halo-width': 1 }, { minzoom: 16, layout: { 'symbol-placement': 'line', 'text-field': ['to-string', FT('VALDCO')], 'text-size': 12, 'text-font': ['Noto Sans Regular'] } });
  L('rock', 'symbol', 'rock', { 'text-color': '#1B1B1B' }, { minzoom: 13, layout: { 'text-field': '+', 'text-size': 13, 'text-font': ['Noto Sans Regular'], 'text-allow-overlap': true } });
  L('obst', 'circle', 'obstruction', { 'circle-radius': 3, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#1B1B1B', 'circle-stroke-width': 1, 'circle-stroke-opacity': 0.8 }, { minzoom: 14, filter: PT });
  L('wreck', 'circle', 'wreck', { 'circle-radius': 3.5, 'circle-color': '#1B1B1B' }, { minzoom: 13, filter: PT });
  const COL = ['match', ['slice', ['to-string', ['get', 'COLOUR']], 2, 3], '3', '#D32F2F', '4', '#2E7D32', '6', '#F9C80E', '#FFFFFF'];
  // Tide rips, overfalls, eddies and breakers (NOAA water turbulence): a paddler hazard, shown with its kind.
  const RIPS = ['match', ['to-number', ['get', 'CATWAT'], 0], 1, 'Breakers', 2, 'Eddies', 3, 'Overfalls', 4, 'Tide rips', 5, 'Bombora', 'Rough water'];
  L('rips', 'symbol', 'rips', { 'text-color': '#0E2236', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 }, { minzoom: 11, layout: { 'text-field': ['format', '≋≋', { 'font-scale': 1.4 }, '\n', {}, RIPS, { 'font-scale': 0.85 }], 'text-font': ['Noto Sans Italic'], 'text-size': 13, 'text-allow-overlap': true } });
  L('ripsa', 'fill', 'rips', { 'fill-pattern': 'mwt-rips', 'fill-opacity': 0.8 }, { minzoom: 11, filter: POLY });
  // Landmarks visible from the water (towers, stacks, flagpoles): small ringed dot for position-finding.
  L('landmark', 'circle', 'landmark', { 'circle-radius': 2.5, 'circle-color': '#3E4A50', 'circle-stroke-color': '#FFFFFF', 'circle-stroke-width': 1 }, { minzoom: 14 });
  // Moorings: dolphins, piles and mooring buoys near piers and marinas.
  L('mooring', 'circle', 'mooring', { 'circle-radius': 2, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#3E4A50', 'circle-stroke-width': 1 }, { minzoom: 15, filter: PT });
  L('mooringa', 'fill', 'mooring', { 'fill-color': '#8D9497', 'fill-opacity': 0.5 }, { minzoom: 15, filter: POLY });
  // IHO Display Base and Standard Display features, ranked by zoom.
  L('precaution', 'line', 'precaution', { 'line-color': '#B0306E', 'line-width': 1, 'line-dasharray': [1, 2], 'line-opacity': 0.7 }, { minzoom: 12, filter: POLY });
  L('dumping', 'line', 'dumping', { 'line-color': '#7D8A93', 'line-width': 0.8, 'line-dasharray': [2, 2] }, { minzoom: 13, filter: POLY });
  L('navline', 'line', 'navline', { 'line-color': '#5E6A72', 'line-width': 0.8 }, { minzoom: 13 });
  L('rectrack', 'line', 'rectrack', { 'line-color': '#5E6A72', 'line-width': 0.8, 'line-dasharray': [4, 3] }, { minzoom: 13 });
  L('caution', 'line', 'caution', { 'line-color': '#B0306E', 'line-width': 0.8, 'line-dasharray': [1, 2], 'line-opacity': 0.6 }, { minzoom: 13, filter: POLY });
  L('cautionp', 'symbol', 'caution', { 'text-color': '#7A1A4B', 'text-halo-color': '#fff', 'text-halo-width': 1 }, { minzoom: 14, filter: PT, layout: { 'text-field': '!', 'text-font': ['Noto Sans Regular'], 'text-size': 13, 'text-allow-overlap': true } });
  L('ohcable', 'line', 'overhead_cable', { 'line-color': '#4A4F52', 'line-width': 1, 'line-dasharray': [3, 1.5] }, { minzoom: 12 });
  L('ohpipe', 'line', 'overhead_pipe', { 'line-color': '#4A4F52', 'line-width': 1.4 }, { minzoom: 12 });
  L('pylon', 'circle', 'pylon', { 'circle-radius': 2, 'circle-color': '#6B6F72' }, { minzoom: 13, filter: PT });
  L('pylona', 'fill', 'pylon', { 'fill-color': '#6B6F72' }, { minzoom: 13, filter: POLY });
  L('pile', 'circle', 'pile', { 'circle-radius': 1.2, 'circle-color': '#4A4F52' }, { minzoom: 15 });
  L('daymark', 'circle', 'daymark', { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 13, 2, 17, 4], 'circle-stroke-width': 1.2, 'circle-stroke-color': '#222', 'circle-color': ['match', ['slice', ['to-string', ['get', 'COLOUR']], 2, 3], '3', '#D32F2F', '4', '#2E7D32', '#FFFFFF'] }, { minzoom: 13 });
  // Lights (Standard Display): small magenta flare from zoom 14; description (e.g. Fl R 5s) from zoom 16. No range circles.
  L('lightsym', 'symbol', 'light', {}, { minzoom: 14, layout: { 'icon-image': 'mwt-light', 'icon-size': ['interpolate', ['linear'], ['zoom'], 14, 1, 17, 1.4], 'icon-anchor': 'bottom-left', 'icon-allow-overlap': true } });
  L('fog', 'symbol', 'fog', { 'text-color': '#721C4E', 'text-halo-color': 'rgba(255,255,255,0.85)', 'text-halo-width': 1 }, { minzoom: 15, layout: { 'text-field': ['match', ['to-number', ['get', 'CATFOG'], 0], 7, 'Bell', 8, 'Whis', 9, 'Gong', 10, 'Horn', 3, 'Siren', 2, 'Dia', 'Fog sig'], 'text-font': ['Noto Sans Italic'], 'text-size': 12, 'text-offset': [1.2, 0.9], 'text-anchor': 'top-left' } });
  L('buoy', 'circle', 'buoy', { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, 2, 14, 3.5, 17, 6], 'circle-stroke-width': 1.2, 'circle-stroke-color': '#222', 'circle-color': COL }, { minzoom: 12 });
  L('beacon', 'circle', 'beacon', { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, 2, 17, 5], 'circle-stroke-width': 1.2, 'circle-stroke-color': '#222', 'circle-color': COL }, { minzoom: 12 });
  // Names for orientation: water areas (italic), land and parks, bridges, named piers. Larger features from wider zooms.
  const NAMEZ = ['step', ['zoom'], 0, 11, 1, 13, 2, 14, 3];
  // All chart text meets at least 4.5:1 on the darkest (shallow) blue, plus a white halo. Water names in deep navy; land and structure names in dark grey.
  const TIER = ['case', ['match', ['get', 'kind'], ['water', 'channel'], true, false], ['coalesce', ['get', ['get', 'name'], ['literal', NAME_TIER]], 4], -1];
  const TSIZE = ['match', TIER, [0, 1], 19, 16];
  const NAMEPAINT = { 'text-color': ['match', ['get', 'kind'], ['water', 'channel'], '#0E2236', '#15191B'], 'text-halo-color': '#FFFFFF', 'text-halo-width': 2 };
  const NAMELAYOUT = { 'text-field': ['get', 'name'], 'text-font': ['match', ['get', 'kind'], ['water', 'channel'], ['literal', ['Noto Sans Italic']], ['literal', ['Noto Sans Regular']]], 'text-max-width': 8, 'text-padding': 4 };
  // Tiers set size, not visibility: every name shows wherever it fits. Only the large bays are placed first; other names keep the chart's own placement order. Land and pier names keep their size rank.
  L('names', 'symbol', 'label', NAMEPAINT,
    { filter: ['all', ['!=', TIER, 0], ['!=', TIER, 9], street ? ['match', ['get', 'kind'], ['water', 'channel', 'structure'], true, false] : true,
        ['<', ['get', 'rank'], NAMEZ]],
      layout: { ...NAMELAYOUT, 'text-size': ['case', ['>=', TIER, 0], TSIZE, 13.5], 'text-letter-spacing': ['case', ['==', TIER, 1], 0.03, 0] } });
  // Large bays: zoom 11 to 14.5, largest text, may shift around their point to find clear water, placed first (drawn after the other names, so it wins any overlap); inside the bay its local names take over.
  L('namesbig', 'symbol', 'label', NAMEPAINT, { maxzoom: 14.5, filter: ['==', TIER, 0], layout: { ...NAMELAYOUT, 'text-size': 19, 'text-letter-spacing': 0.04, 'symbol-sort-key': 0, 'text-variable-anchor': ['center', 'bottom', 'top', 'left', 'right', 'bottom-left', 'bottom-right', 'top-left', 'top-right'], 'text-radial-offset': 1.2, 'text-justify': 'auto' } });
  m.addSource(src + '-mwt', { type: 'geojson', data: MWT_NAMES });
  ids.push(`${src}-mwtnames`); m.addLayer({ id: `${src}-mwtnames`, type: 'symbol', source: src + '-mwt', minzoom: 11, maxzoom: 14.5, paint: NAMEPAINT, layout: { visibility: 'none', ...NAMELAYOUT, 'text-font': ['Noto Sans Italic'], 'text-size': 19, 'text-letter-spacing': 0.04, 'text-variable-anchor': ['center', 'bottom', 'top', 'left', 'right', 'bottom-left', 'bottom-right', 'top-left', 'top-right'], 'text-radial-offset': 1.2, 'text-justify': 'auto' } }, top);
  L('bridgeclrl', 'symbol', 'bridge', { 'text-color': '#15191B', 'text-halo-color': 'rgba(255,255,255,0.85)', 'text-halo-width': 1 }, { minzoom: 16, filter: ['all', ['has', 'VERCLR'], ['==', ['geometry-type'], 'LineString']], layout: { 'symbol-placement': 'line-center', 'text-field': ['concat', 'clr ', ['to-string', ['round', ['*', ['to-number', ['get', 'VERCLR'], 0], 3.28084]]], ' ft'], 'text-font': ['Noto Sans Regular'], 'text-size': 12.5 } });
  L('bridgeclr', 'symbol', 'bridge', { 'text-color': '#15191B', 'text-halo-color': 'rgba(255,255,255,0.85)', 'text-halo-width': 1 }, { minzoom: 16, filter: ['all', ['has', 'VERCLR'], ['!=', ['geometry-type'], 'LineString']], layout: { 'text-field': ['concat', 'clr ', ['to-string', ['round', ['*', ['to-number', ['get', 'VERCLR'], 0], 3.28084]]], ' ft'], 'text-font': ['Noto Sans Regular'], 'text-size': 12.5 } });
  L('cableclr', 'symbol', 'overhead_cable', { 'text-color': '#15191B', 'text-halo-color': 'rgba(255,255,255,0.85)', 'text-halo-width': 1 }, { minzoom: 16, filter: ['any', ['has', 'VERCLR'], ['has', 'VERCSA']], layout: { 'symbol-placement': 'line', 'text-field': ['concat', 'clr ', ['to-string', ['round', ['*', ['to-number', ['coalesce', ['get', 'VERCSA'], ['get', 'VERCLR']], 0], 3.28084]]], ' ft'], 'text-font': ['Noto Sans Regular'], 'text-size': 12.5 } });
  L('obstd', 'symbol', 'obstruction', { 'text-color': '#141D24', 'text-halo-color': 'rgba(255,255,255,0.8)', 'text-halo-width': 1 }, { minzoom: 15, filter: ['all', PT, ['has', 'VALSOU']], layout: { 'text-field': ['to-string', FT('VALSOU')], 'text-font': ['Noto Sans Italic'], 'text-size': 12, 'text-offset': [0, 1], 'text-anchor': 'top' } });
  L('wreckd', 'symbol', 'wreck', { 'text-color': '#141D24', 'text-halo-color': 'rgba(255,255,255,0.8)', 'text-halo-width': 1 }, { minzoom: 15, filter: ['all', PT, ['has', 'VALSOU']], layout: { 'text-field': ['to-string', FT('VALSOU')], 'text-font': ['Noto Sans Italic'], 'text-size': 12, 'text-offset': [0, 1], 'text-anchor': 'top' } });
  // Pier and berth names from NOAA. Numbers and short codes (up to 3 characters) get the chart's 'Nr' prefix, as on NOAA charts, so they never read as depths.
  L('berth', 'symbol', 'berth', { 'text-color': '#15191B', 'text-halo-color': '#FFFFFF', 'text-halo-width': 1.6 }, { minzoom: 14, layout: { 'text-field': ['case', ['any', ['>=', ['to-number', ['get', 'OBJNAM'], -1], 0], ['<=', ['length', ['get', 'OBJNAM']], 3]], ['concat', 'Nr ', ['get', 'OBJNAM']], ['get', 'OBJNAM']], 'text-font': ['Noto Sans Regular'], 'text-size': 13.5 } });
  L('ltxt', 'symbol', 'light', { 'text-color': '#1A242C', 'text-halo-color': 'rgba(255,255,255,0.8)', 'text-halo-width': 1 }, { minzoom: 16, layout: { 'text-field': ['coalesce', ['get', 'txt'], ''], 'text-font': ['Noto Sans Italic'], 'text-size': 12, 'text-offset': [0, -1.3], 'text-anchor': 'bottom' } });
  L('blbl', 'symbol', 'buoy', { 'text-color': '#141D24', 'text-halo-color': '#fff', 'text-halo-width': 1 }, { minzoom: 15, layout: { 'text-field': ['coalesce', ['get', 'num'], ''], 'text-size': 12, 'text-font': ['Noto Sans Regular'], 'text-offset': [0, 1.2], 'text-anchor': 'top' } });
}

/* ENC vector test: query NOAA ENC Direct (harbor scale band) for the visible area and draw it with MapLibre.
   This measures clarity, not production speed: a real build would pre-cut these features into PMTiles. */

/** The chart brings its own copy of the street map in quiet colors, so the Standard one underneath was drawn a second time and never seen.
 *  While the chart shows, its layers are put away, but not the water and the ground beside it: arrow placement looks those up. */
const ASKED = (l) => l.type !== 'symbol' && (/^(water|waterway|building|aeroway|landcover)$/.test(l['source-layer'] || '') || (l['source-layer'] === 'transportation' && l.type === 'fill'));
let away = [];
function streetOnce(m, chart) {
  if (!chart) { for (const id of away) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', 'visible'); away = []; return; }
  if (away.length) return;
  for (const l of m.getStyle().layers) {
    if (l.id.startsWith('hc-')) break; // the chart's own copy starts here
    if (l.id.startsWith('base-') || ASKED(l) || (l.layout || {}).visibility === 'none') continue;
    m.setLayoutProperty(l.id, 'visibility', 'none'); away.push(l.id);
  }
}

/** Build the chart layers once (below the app's own overlays, which start at `top`), then show or hide them. The chart's plain land color
 *  covers the map underneath only once the chart's shapes in view are ready, so nothing blank comes in between; `covered` is called then. */
let wanted = false;
export async function showChart(m, on, top, covered) {
  wanted = on;
  if (on && !built) built = (async () => {
    if (!window.pmtiles) throw new Error('chart library not loaded');
    if (!m.__mwtPmt) maplibregl.addProtocol('pmtiles', (m.__mwtPmt = new pmtiles.Protocol()).tile);
    const file = new pmtiles.PMTiles(CHART_URL); m.__mwtPmt.add(file);
    await file.getHeader(); // no chart file, no chart: without this every depth would be missing and nothing would say so
    const res = await fetch(LIBERTY); if (!res.ok) throw new Error('street map style ' + res.status);
    const style = await res.json();
    chartPatterns(m);
    const first = streetBase(m, style, top, noDepthSource(m));
    pmtChart(m, first || top, top); stripesAfterChart(m, stripes, 'hc-pmt');
  })().catch((e) => { // a partial build is removed, so the next try starts clean
    for (const id of ids) if (m.getLayer(id)) m.removeLayer(id);
    for (const s of ['hc-pmt-mwt', 'hc-pmt', 'hc-water']) if (m.getSource(s)) m.removeSource(s);
    ids = []; stripes = []; built = null; throw e; });
  if (built) await built;
  const land = ids.filter((id) => m.getLayer(id)?.type === 'background'), show = (list, yes) => { for (const id of list) if (m.getLayer(id) && m.getLayoutProperty(id, 'visibility') !== (yes ? 'visible' : 'none')) m.setLayoutProperty(id, 'visibility', yes ? 'visible' : 'none'); };
  show(ids.filter((id) => !land.includes(id)), wanted); if (!wanted) { show(land, false); streetOnce(m, false); return ids.length; }
  const t0 = Date.now(), cover = () => {
    if (!wanted) return; let here = true; try { here = m.isSourceLoaded('openmaptiles') && m.isSourceLoaded('hc-pmt'); } catch (e) {}
    if ((!here || Date.now() - t0 < 150) && Date.now() - t0 < 6000) { setTimeout(cover, 60); return; }
    show(land, true); streetOnce(m, true); covered && covered();
  };
  cover(); return ids.length;
}
