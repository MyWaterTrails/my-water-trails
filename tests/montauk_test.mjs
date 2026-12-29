// Which NOAA stations the app keeps around Montauk (owner, Dec 29: "Add these"): the ones within 10 miles, and no others on the way there.
import { readFileSync } from 'node:fs';
const { inArea } = await import('../src/data/noaa.js');
const L = JSON.parse(readFileSync(new URL('./fixtures/east-end-stations.json', import.meta.url))), NY = JSON.parse(readFileSync(new URL('./fixtures/current-stations.json', import.meta.url)));
let bad = 0; const ok = (n, c, d = '') => { console.log(c ? 'PASS' : 'FAIL', n, d); if (!c) bad++; };
const ids = (l) => l.map((s) => s.id).sort().join(' ');
const cur = L.current.filter(inArea), tide = L.tide.filter(inArea);
ok('9 current stations around Montauk', ids(cur) === 'ACT2401 ACT2406 ACT2421 ACT2426 ACT2451 ACT2456 ACT2466 ACT2471 ACT2476', ids(cur));
ok('3 tide stations around Montauk', ids(tide) === '8510448 8510502 8510560', ids(tide));
ok('none from between, or from Block Island, Greenport, The Race or New London', L.current.length - cur.length > 120 && L.tide.length - tide.length > 50, `${L.current.length - cur.length} current and ${L.tide.length - tide.length} tide stations left out`);
ok("New York's stations are all still kept", NY.every(inArea), NY.length);
process.exit(bad ? 1 : 0);
