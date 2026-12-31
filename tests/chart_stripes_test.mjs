// Stripes for water with no NOAA depth: the street map's water is cut to the chart file's boxes. Sample tile, no network, no browser.
import assert from 'node:assert/strict';
const { cutTile, cutRing, waterRings, CHART_BOXES, inChart } = await import('../src/ui/nodepth.js');
let n = 0; const ok = (what, fn) => { fn(); n++; console.log('PASS', what); };
// tile 10/302/384 made with the public geojson-vt and vt-pbf libraries: an ocean with a hole and a lake that the box edge crosses, and a canal
const tile = Uint8Array.from(Buffer.from('GpIBeAIKBXdhdGVyKIAgEikSBAAAAQEYAyIfCX+AQRoA/0GAQgAAgEIPCe873y0amhIAAJ8UmRIADxIWEgIAAhgDIg4JxCmqKxKMCYMMAIQMDxIYEgIAAxgDIhAJhhCEDBoAnQe6BQAAngcPGgVjbGFzcxoCaWQiBwoFb2NlYW4iAigHIgYKBGxha2UiBwoFcml2ZXI=', 'base64'));
const edge = Math.round((((CHART_BOXES[0][2] + 180) / 360) * 1024 - 302) * 4096), xs = (b) => waterRings(b).flat().map((p) => p[0]);
ok('the sample tile reaches past the chart on the east', () => assert.ok(Math.max(...xs(tile)) > edge));
ok('after the cut nothing lies outside the chart, and the cut runs along its edge', () => { const x = xs(cutTile(tile, 10, 302, 384, [CHART_BOXES[0]])); assert.ok(x.length > 8); assert.equal(Math.max(...x), edge); });
ok('a tile far from the chart is empty', () => assert.equal(cutTile(tile, 10, 310, 384).length, 0));
ok('a tile wholly inside the chart is kept as it is', () => assert.deepEqual([...cutTile(tile, 14, 4826, 6160)], [...tile]));
ok('up the Hudson each chart is covered, the land beside them is not', () => {
  const on = (lon, lat) => CHART_BOXES.some(([w, s, e, n]) => lon > w && lon < e && lat > s && lat < n);
  for (const [lon, lat] of [[-73.89, 40.98], [-73.89, 41.07], [-73.85, 41.15], [-73.95, 41.2], [-73.9501, 41.3], [-73.98, 41.32], [-73.955, 41.39], [-73.96, 41.43], [-73.99, 41.517]]) assert.ok(on(lon, lat), `${lon} ${lat}`);
  for (const [lon, lat] of [[-73.7, 41.1], [-73.85, 40.98], [-74.0, 41.1], [-73.9, 41.5], [-73.99, 41.56]]) assert.ok(!on(lon, lat), `${lon} ${lat}`);
});
ok('in the Sound the charts to Stamford and Oyster Bay are covered, the land north of them and the Sound beyond are not', () => {
  const on = (lon, lat) => CHART_BOXES.some(([w, s, e, n]) => lon > w && lon < e && lat > s && lat < n);
  for (const [lon, lat] of [[-73.725, 40.9], [-73.7, 40.99], [-73.65, 40.95], [-73.6, 41.02], [-73.54, 41.03], [-73.45, 41.06], [-73.52, 40.88], [-73.47, 40.87]]) assert.ok(on(lon, lat), `${lon} ${lat}`);
  for (const [lon, lat] of [[-73.7, 41.05], [-73.75, 40.98], [-73.42, 41.0], [-73.6, 40.79], [-73.5, 41.11]]) assert.ok(!on(lon, lat), `${lon} ${lat}`);
});
ok('where two boxes overlap nothing falls outside them, and a tile between them is cut', () => { const two = [[-73.9, 40.6, -73.8, 40.8], [-73.85, 40.7, -73.75, 40.9]], x = xs(cutTile(tile, 10, 302, 384, two)), at = (lon) => Math.round((((lon + 180) / 360) * 1024 - 302) * 4096); assert.ok(x.length && Math.min(...x) >= at(-73.9) && Math.max(...x) <= at(-73.75)); });
ok('a tile without water gives nothing, and no error', () => assert.equal(cutTile(new Uint8Array(0), 10, 302, 384).length, 0));
ok('a ring half outside is cut in half, one wholly outside goes', () => { assert.deepEqual(cutRing([[0, 0], [10, 0], [10, 10], [0, 10]], [0, 0, 5, 10]).map((p) => p.join()).sort(), ['0,0', '0,10', '5,0', '5,10']); assert.equal(cutRing([[20, 0], [30, 0], [30, 10]], [0, 0, 5, 10]), null); });
ok("only points in the area the chart covers count as on the chart", () => { assert.equal(inChart(-74.02, 40.69), true); assert.equal(inChart(-73.75, 40.8), true); assert.equal(inChart(-73.7, 40.88), true); assert.equal(inChart(-73.96, 41.4), true); assert.equal(inChart(-73.3, 41.0), false); assert.equal(inChart(-71.94, 41.05), false); assert.equal(inChart(-74.02, 40.96), false); });
console.log(`\n${n} passed`);
