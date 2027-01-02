// Makes src/data/oceanWaters.js: the waters that open straight onto the ocean, from the names NOAA's charts give them (data/waterNames.js) and where the
// water is (data/waterGrid.js). One rule for any coast, so no place needs its own line (owner, Jan 1, 2027: the ocean buoy has no business at Brooklyn Bridge).
//  - The ocean is the largest body of water that has its name. A few small coves off the Sound carry the name too, and are not the ocean.
//  - A water opens onto it where the two meet along OPENING cells or more, about a quarter of a nautical mile. Less than that is a thin beach that the
//    picture leaves out: Great South Bay meets the ocean at 2 cells so, the Shrewsbury River at 3, and the smallest real one, Moriches Inlet, at 6.
//  - A scrap of a few cells (SCRAP) between two waters has no say, and the water behind it meets the ocean there.
// Run again after tests/water_grid.py or tests/water_names.py. Usage: node tests/ocean_waters.mjs
import { writeFileSync } from 'node:fs';
import { GRID, ROWS } from '../src/data/waterGrid.js';
import { NAMES, NAME_ROWS } from '../src/data/waterNames.js';
export const OCEAN = 'Atlantic Ocean', OPENING = 5, SCRAP = 10;
const { ny, nx } = GRID, A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/', SIDES = [1, -1, nx, -nx];
/** The waters that open onto the ocean, each with the number of cells along which it does, widest first; and the sizes of everything called the ocean. */
export function oceanWaters() {
  const wet = new Uint8Array(ny * nx), name = new Uint16Array(ny * nx), body = new Int32Array(ny * nx), size = [0], sea = NAMES.indexOf(OCEAN);
  ROWS.split('.').forEach((row, j) => { let at = j * nx, on = 0; for (let i = 0; i < row.length; i += 2) { const n = A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); if (on) wet.fill(1, at, at + n); at += n; on ^= 1; } });
  NAME_ROWS.split('.').forEach((row, j) => { let at = j * nx; for (let i = 0; i < row.length;) { const k = A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); let n = A.indexOf(row[i + 2]); i += 3; if (n > 47) { n = (n - 48) * 4096 + A.indexOf(row[i]) * 64 + A.indexOf(row[i + 1]); i += 2; } for (; n; at++) if (wet[at]) { name[at] = k; n--; } } });
  const bodies = [];
  for (let id = 0; id < wet.length; id++) if (wet[id] && !body[id]) {
    const k = size.length, todo = [id]; let n = 0; body[id] = k;
    while (todo.length) { const q = todo.pop(); n++; for (const d of SIDES) { const t = q + d; if (wet[t] && name[t] === name[id] && !body[t]) { body[t] = k; todo.push(t); } } }
    size.push(n); if (name[id] === sea) bodies.push([n, k]);
  }
  bodies.sort((a, b) => b[0] - a[0]); const ocean = bodies[0][1], scraps = new Map(), meets = new Map();
  for (let id = 0; id < wet.length; id++) if (size[body[id]] < SCRAP && SIDES.some((d) => body[id + d] === ocean)) scraps.set(body[id], true); // a scrap that lies on the ocean
  for (let id = 0; id < wet.length; id++) if (wet[id] && name[id] && name[id] !== sea && size[body[id]] >= SCRAP && SIDES.some((d) => wet[id + d] && (body[id + d] === ocean || scraps.has(body[id + d])))) meets.set(name[id], (meets.get(name[id]) || 0) + 1);
  const wide = [...meets].map(([k, n]) => [NAMES[k], n]).sort((a, b) => b[1] - a[1]);
  return { wide, bodies: bodies.map(([n]) => n) };
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const { wide, bodies } = oceanWaters(); console.log(wide, bodies);
  writeFileSync('src/data/oceanWaters.js', `// The ocean and the waters that open straight onto it, as NOAA's charts name them. Made by tests/ocean_waters.mjs, which has the rule. Do not edit by hand.\nexport const OCEAN = '${OCEAN}';\nexport const OPEN_TO_OCEAN = ${JSON.stringify(wide.filter(([, n]) => n >= OPENING).map(([n]) => n))};\n`);
}
