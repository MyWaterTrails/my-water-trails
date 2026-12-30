// Makes src/data/marineZones.js: which NWS marine zone each water cell of data/waterGrid.js is in, from NWS's own zone outlines. Run again when NWS
// changes its zones, or after tests/water_grid.py. Usage: node tests/marine_zones.mjs [outlines.json]   (without a file it asks api.weather.gov)
import { readFileSync, writeFileSync } from 'node:fs';
import { GRID, ROWS } from '../src/data/waterGrid.js';
const { s, w, dy, dx, ny, nx } = GRID, A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
const ask = async (u) => { const r = await fetch(u, { headers: { 'User-Agent': 'MyWaterTrails tests', Accept: 'application/geo+json' } }); if (!r.ok) throw new Error(`${r.status} ${u}`); return r.json(); };
let shapes = {};
if (process.argv[2]) shapes = JSON.parse(readFileSync(process.argv[2], 'utf8'));
else for (const f of (await ask('https://api.weather.gov/zones?type=coastal&area=AN')).features.filter((f) => /^ANZ[2-4]/.test(f.properties.id))) {
  const { geometry: g, properties: p } = await ask(`https://api.weather.gov/zones/forecast/${f.properties.id}`), polys = (x) => (x.type === 'Polygon' ? [x.coordinates] : x.type === 'MultiPolygon' ? x.coordinates : x.geometries.flatMap(polys));
  shapes[p.id] = { name: p.name, rings: polys(g).map((q) => q[0]) };
}
const wet = new Uint8Array(ny * nx), zone = new Uint8Array(ny * nx), ids = Object.keys(shapes).sort();
ROWS.split('.').forEach((row, j) => { let at = j * nx, on = 0; for (let i = 0; i < row.length; i += 2) { const n = A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); if (on) wet.fill(1, at, at + n); at += n; on ^= 1; } });
ids.forEach((id, z) => { for (const r of shapes[id].rings) for (let j = 0; j < ny; j++) {
  const y = s + (j + 0.5) * dy, X = []; for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; if ((a[1] > y) !== (b[1] > y)) X.push(a[0] + ((y - a[1]) / (b[1] - a[1])) * (b[0] - a[0])); }
  X.sort((a, b) => a - b); for (let i = 0; i + 1 < X.length; i += 2) for (let c = Math.max(0, Math.ceil((X[i] - w) / dx - 0.5)); c <= Math.min(nx - 1, (X[i + 1] - w) / dx - 0.5); c++) if (wet[j * nx + c]) zone[j * nx + c] = z + 1;
} });
// NWS draws a shore a little differently from the street map: a cell in no zone, with more zone than no zone in the water around it, is in that zone.
// Across a river mouth the two halves are equal, so the end of a zone stays where NWS has it.
for (let pass = 0; pass < 3; pass++) { const was = zone.slice(); for (let j = 3; j < ny - 3; j++) for (let c = 3; c < nx - 3; c++) { const i = j * nx + c; if (!wet[i] || was[i]) continue;
  const n = {}; let all = 0; for (let a = -3; a <= 3; a++) for (let b = -3; b <= 3; b++) { const k = i + a * nx + b; if (wet[k]) { all++; if (was[k]) n[was[k]] = (n[was[k]] || 0) + 1; } }
  const [z, m] = Object.entries(n).sort((x, y) => y[1] - x[1])[0] || [0, 0]; if (m > all * 0.55) zone[i] = +z; } }
const used = ids.map((id, z) => [id, z + 1]).filter(([, z]) => zone.includes(z)), code = Object.fromEntries(used.map(([, z], i) => [z, i + 1]));
// a row holds runs of water only, land left out: the zone's place in the list (0: none), then how many water cells, two characters
const rows = []; for (let j = 0; j < ny; j++) { let out = '', z = -1, n = 0; const end = () => { if (n) out += A[z] + A[n >> 6] + A[n & 63]; }; for (let c = 0; c < nx; c++) { const i = j * nx + c; if (!wet[i]) continue; const k = zone[i] ? code[zone[i]] : 0; if (k !== z) { end(); z = k; n = 0; } n++; } end(); rows.push(out); }
writeFileSync('src/data/marineZones.js', `// NWS marine zones on the water cells of waterGrid.js, made from NWS's own outlines by tests/marine_zones.mjs. Do not edit by hand.\nexport const ZONES = ${JSON.stringify(used.map(([id]) => ({ id, name: shapes[id].name })))};\nexport const ZONE_ROWS = '${rows.join('.')}';\n`);
console.log(used.length, 'zones,', rows.join('.').length, 'characters');
