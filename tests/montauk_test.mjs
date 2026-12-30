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
// "Nearby launches & landings" lists only places within 10 miles (owner, Dec 30): every place in New York keeps its four, Montauk has none
const PLACES = JSON.parse(readFileSync(new URL('../src/data/places.json', import.meta.url))), { nm, miles } = await import('../src/util.js');
const fourth = PLACES.map((p) => PLACES.filter((x) => x.id !== p.id).map((x) => miles(nm(p, x))).sort((a, b) => a - b)[3]), first = Math.min(...PLACES.map((x) => miles(nm({ lat: 41.065, lon: -71.922 }, x))));
ok('every place has four others within 10 miles', PLACES.length === 80 && Math.max(...fourth) <= 10, `${PLACES.length} places, the farthest fourth one is ${Math.max(...fourth).toFixed(1)} mi away`);
ok('and the nearest one to Montauk is far outside', first > 90, `${first.toFixed(1)} mi`);
process.exit(bad ? 1 : 0);
