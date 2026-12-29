// Stripes for water with no NOAA depth: the street map's water is cut to the chart file's box. Sample tile, no network, no browser.
import assert from 'node:assert/strict';
const { cutTile, cutRing, waterRings, CHART_BOX } = await import('../src/ui/nodepth.js');
let n = 0; const ok = (what, fn) => { fn(); n++; console.log('PASS', what); };
// tile 10/302/384 made with the public geojson-vt and vt-pbf libraries: an ocean with a hole and a lake that the box edge crosses, and a canal
const tile = Uint8Array.from(Buffer.from('GpIBeAIKBXdhdGVyKIAgEikSBAAAAQEYAyIfCX+AQRoA/0GAQgAAgEIPCe873y0amhIAAJ8UmRIADxIWEgIAAhgDIg4JxCmqKxKMCYMMAIQMDxIYEgIAAxgDIhAJhhCEDBoAnQe6BQAAngcPGgVjbGFzcxoCaWQiBwoFb2NlYW4iAigHIgYKBGxha2UiBwoFcml2ZXI=', 'base64'));
const edge = Math.round((((CHART_BOX[2] + 180) / 360) * 1024 - 302) * 4096), xs = (b) => waterRings(b).flat().map((p) => p[0]);
ok('the sample tile reaches past the chart on the east', () => assert.ok(Math.max(...xs(tile)) > edge));
ok('after the cut nothing lies outside the chart, and the cut runs along its edge', () => { const x = xs(cutTile(tile, 10, 302, 384)); assert.ok(x.length > 8); assert.equal(Math.max(...x), edge); });
ok('a tile far from the chart is empty', () => assert.equal(cutTile(tile, 10, 310, 384).length, 0));
ok('a tile wholly inside the chart is kept as it is', () => assert.deepEqual([...cutTile(tile, 14, 4826, 6160)], [...tile]));
ok('a tile without water gives nothing, and no error', () => assert.equal(cutTile(new Uint8Array(0), 10, 302, 384).length, 0));
ok('a ring half outside is cut in half, one wholly outside goes', () => { assert.deepEqual(cutRing([[0, 0], [10, 0], [10, 10], [0, 10]], [0, 0, 5, 10]).map((p) => p.join()).sort(), ['0,0', '0,10', '5,0', '5,10']); assert.equal(cutRing([[20, 0], [30, 0], [30, 10]], [0, 0, 5, 10]), null); });
console.log(`\n${n} passed`);
