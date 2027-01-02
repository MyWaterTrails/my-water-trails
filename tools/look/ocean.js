// Look only: wave numbers off Rockaway and Jones Beach next to those at the launches on the ocean side. Changes nothing in the app.
import { writeFileSync } from 'node:fs';
import PLACES from '../../src/data/places.json';
import { marineZone, point } from '../../src/data/nws.js';
import { waveGrid, openMeteoWaves } from '../../src/data/waves.js';
import { marineZoneOf, nameAt, oceanside } from '../../src/water.js';
globalThis.sessionStorage ??= { getItem: () => null, setItem() {} };
const get = async (u, h = {}) => { for (let i = 0; ; i++) { try { const r = await fetch(u, { headers: h, signal: AbortSignal.timeout(30e3) }); if (r.ok) return await r.json(); if (i > 3) return { error: r.status }; } catch (e) { if (i > 3) return { error: String(e) }; } await new Promise((s) => setTimeout(s, 2000 * (i + 1))); } };
const NWS = { Accept: 'application/geo+json', 'User-Agent': 'water conditions study' };
const LAY = ['waveHeight', 'wavePeriod', 'waveDirection', 'windWaveHeight', 'primarySwellHeight', 'primarySwellDirection', 'secondarySwellHeight', 'wavePeriod2'];
const cells = []; for (let x = 31; x <= 43; x++) for (let y = 33; y <= 38; y++) cells.push([x, y]); for (const x of [51, 52, 53]) for (const y of [36, 37, 38, 39]) cells.push([x, y]); cells.push([46, 28]);
const out = { at: new Date().toISOString(), cells: {}, launches: [], model: [] };
for (let i = 0; i < cells.length; i += 6) await Promise.all(cells.slice(i, i + 6).map(async ([x, y]) => { const j = await get(`https://api.weather.gov/gridpoints/OKX/${x},${y}`, NWS), p = j.properties || {}, c = j.geometry?.coordinates?.[0]?.slice(0, 4); out.cells[`${x},${y}`] = { error: j.error, updated: p.updateTime, lat: c && c.reduce((a, b) => a + b[1], 0) / 4, lon: c && c.reduce((a, b) => a + b[0], 0) / 4, ...Object.fromEntries(LAY.map((l) => [l, (p[l]?.values || []).map((v) => [v.validTime, v.value])])) }; }));
const V = 'wave_height,wave_period,wave_direction,swell_wave_height,swell_wave_period,swell_wave_direction,wind_wave_height,wind_wave_period,wind_wave_direction', om = (lat, lon) => get(`https://marine-api.open-meteo.com/v1/marine?latitude=${lat}&longitude=${lon}&hourly=${V}&timeformat=unixtime&timezone=GMT&forecast_days=4&cell_selection=sea`);
for (const p of PLACES.filter((q) => oceanside(q))) { const o = { id: p.id, lat: p.lat, lon: p.lon, water: nameAt(p) }; const pt = await point(p.lat, p.lon); o.own = pt.grid.split('/').pop();
  const m = await openMeteoWaves(p).catch(() => null), w = m || await waveGrid(p).catch((e) => ({ error: String(e) })); o.app = w && { src: w.src || 'nws', cell: w.g?.cell, at: w.at, error: w.error, h: w.g && [...w.g.waveH].slice(0, 90), t: w.g && [...w.g.waveP].slice(0, 90) };
  const z = marineZoneOf(p, 5 / 1.150779); if (z) { const f = await marineZone(z.id); o.zone = { id: z.id, name: z.name, updated: f.updated, periods: (f.periods || []).slice(0, 7).map((x) => [x.name, x.text]) }; } out.launches.push(o); }
for (const [n, la, lo] of [['Rockaway Beach', 40.575, -73.82], ['Off Rockaway Beach', 40.55, -73.82], ['Off Rockaway Point', 40.53, -73.93], ['Jones Beach', 40.585, -73.51], ['Buoy 44065', 40.369, -73.703]]) out.model.push({ n, la, lo, ...(await om(la, lo)) });
const q = 'time,WVHT,DPD,APD,MWD&time>=now-12hours&orderBy("time")'; out.buoy = await get(`https://data.neracoos.org/erddap/tabledap/NDBC_44065.json?${q}`);
out.spec = await fetch('https://www.ndbc.noaa.gov/data/realtime2/44065.spec').then((r) => r.ok ? r.text() : 'error ' + r.status, String).then((t) => t.split('\n').slice(0, 14));
writeFileSync('found.json', JSON.stringify(out)); console.log(Object.keys(out.cells).length, 'cells', out.launches.length, 'launches');
