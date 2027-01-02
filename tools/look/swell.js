// Look only: the wave numbers behind the Swell & Waves chart, next to what NWS writes for the same water. Changes nothing in the app.
import { writeFileSync } from 'node:fs';
import PLACES from '../../src/data/places.json';
import { point, marineZone, coastalZoneAt } from '../../src/data/nws.js';
import { waveGrid, openMeteoWaves, buoy44065 } from '../../src/data/waves.js';
import { parseMarinePeriod, periodDay } from '../../src/data/marine.js';
import { marineZoneOf, nameAt, oceanside } from '../../src/water.js';
const HOUR = 36e5, M = 3.28084, get = async (u, h = {}) => { for (let i = 0; ; i++) { try { const r = await fetch(u, { headers: h, signal: AbortSignal.timeout(30e3) }); if (r.ok) return await r.json(); if (i > 3) return { error: r.status }; } catch (e) { if (i > 3) return { error: String(e) }; } await new Promise((s) => setTimeout(s, 2500 * (i + 1))); } };
const NWS = { Accept: 'application/geo+json', 'User-Agent': 'water conditions study' };
const spots = [...PLACES.map((p) => ({ id: p.id, name: p.name, lat: p.lat, lon: p.lon })), { id: 'NYH1920', name: 'Brooklyn Bridge station', lat: 40.7060, lon: -73.9977 },
  ...[['Upper Bay, middle', 40.66, -74.045], ['Lower Bay, middle', 40.52, -74.03], ['Ocean off Rockaway Beach', 40.55, -73.82], ['Ocean at buoy 44065', 40.369, -73.703], ['Ocean off Jones Beach', 40.55, -73.5], ['Long Island Sound off Execution Rocks', 40.88, -73.73], ['Mid Sound', 41.0, -73.2], ['Ocean off Montauk', 40.98, -71.9],
    ['Boston Harbor', 42.33, -70.97], ['Ocean off Boston', 42.35, -70.69], ['Chesapeake Bay off Annapolis', 38.95, -76.4], ['San Francisco Bay', 37.85, -122.4], ['Ocean off San Francisco', 37.7, -122.7], ['Puget Sound off Seattle', 47.65, -122.45]].map(([name, lat, lon]) => ({ id: name, name, lat, lon, extra: true }))];
const LAYERS = ['waveHeight', 'wavePeriod', 'waveDirection', 'windWaveHeight', 'primarySwellHeight', 'primarySwellDirection', 'secondarySwellHeight', 'wavePeriod2'];
const grids = new Map();
async function raw(pt) { const k = pt.grid; if (!grids.has(k)) grids.set(k, get(k, NWS).then((j) => { const p = j.properties || {}; return { cell: k.split('/').slice(-2).join('/'), updated: p.updateTime, error: j.error, layers: Object.fromEntries(LAYERS.map((l) => [l, { uom: p[l]?.uom, values: (p[l]?.values || []).map((v) => [v.validTime, v.value]) }])) }; })); return grids.get(k); }
const zones = new Map(), zoneText = (id) => { if (!zones.has(id)) zones.set(id, marineZone(id).catch((e) => ({ error: String(e) }))); return zones.get(id); };
const near = (m, t) => { const v = m?.get(t); return v == null ? null : +v.toFixed(2); };
async function one(p) {
  const o = { ...p, water: nameAt(p), ocean: oceanside(p) }, t0 = Math.floor(Date.now() / HOUR) * HOUR, hours = Array.from({ length: 73 }, (_, i) => t0 + i * HOUR);
  try { const pt = await point(p.lat, p.lon); o.office = pt.office; o.own = await raw(pt); } catch (e) { o.ownError = String(e); }
  try { const w = await waveGrid(p); o.app = w && { cell: w.g.cell, here: w.at.here, name: w.at.name, dist: w.at.dist, h: hours.map((t) => near(w.g.waveH, t)), t: hours.map((t) => near(w.g.waveP, t)) }; } catch (e) { o.appError = String(e); }
  try { const w = await openMeteoWaves(p); o.modelTaken = !!w; o.modelName = w && w.at.name; } catch (e) { o.modelError = String(e); }
  const om = await get(`https://marine-api.open-meteo.com/v1/marine?latitude=${p.lat.toFixed(4)}&longitude=${p.lon.toFixed(4)}&hourly=wave_height,wave_period,swell_wave_height,swell_wave_period,wind_wave_height&timeformat=unixtime&timezone=GMT&forecast_days=4&cell_selection=sea`);
  if (om.hourly) { const at = new Map(om.hourly.time.map((t, i) => [t * 1000, i])), f = (a) => hours.map((t) => { const v = a?.[at.get(t)]; return v == null ? null : +v.toFixed(2); }); o.model = { lat: om.latitude, lon: om.longitude, h: f(om.hourly.wave_height), t: f(om.hourly.wave_period), sh: f(om.hourly.swell_wave_height), wh: f(om.hourly.wind_wave_height) }; } else o.model = om;
  try { const by = marineZoneOf(p, 5 / 1.150779); const z = by === undefined ? await coastalZoneAt(p.lat, p.lon) : by; if (z) { const fc = await zoneText(z.id); o.zone = { id: z.id, name: z.name, dist: z.dist, updated: fc.updated, periods: (fc.periods || []).slice(0, 7).map((x) => ({ name: x.name, text: x.text, ...parseMarinePeriod(x.text), ...periodDay(x.name, Date.parse(fc.updated)) })) }; } } catch (e) { o.zoneError = String(e); }
  return o;
}
globalThis.sessionStorage ??= { getItem: () => null, setItem() {} };
const out = []; for (let i = 0; i < spots.length; i += 6) out.push(...await Promise.all(spots.slice(i, i + 6).map(one)));
const buoy = await buoy44065().catch((e) => String(e));
writeFileSync('found.json', JSON.stringify({ at: new Date().toISOString(), buoy, out }));
for (const o of out) console.log('LINE', o.id, '|', o.modelTaken ? `${o.modelName} (wave model)` : o.app ? `${o.app.name}${o.app.here ? '' : `, ${o.app.dist.toFixed(1)} nmi`}` : o.appError ? 'error ' + o.appError : 'no wave chart');
console.log(out.length, 'places;', 'buoy', JSON.stringify(buoy));
