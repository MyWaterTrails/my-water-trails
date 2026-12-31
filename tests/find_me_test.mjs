// The map's button that finds you (owner, Dec 31): the nearest water is measured over water, the messages are the agreed words, and the steps
// fit the phone. The list of stations is NOAA's own, Dec 29. The positions are places anyone can look up, not a person's.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { shoreNearest, stationByWater, sameWater } from '../src/water.js';
import { nm } from '../src/util.js';
import { noteHTML, steps, device } from '../src/ui/located.js';
const ALL = JSON.parse(readFileSync(new URL('fixtures/current-stations.json', import.meta.url))).filter((s) => s.type !== 'W');
const PLACES = JSON.parse(readFileSync(new URL('../src/data/places.json', import.meta.url)));
const ok = (name, f) => { f(); console.log('PASS ' + name); }, at = (lat, lon) => ({ lat, lon }), near = (lat, lon) => stationByWater(ALL, at(lat, lon))?.name;
const line = (p) => [...ALL].sort((a, b) => nm(p, a) - nm(p, b))[0].name, text = (h) => h.replace(/<svg.*?<\/svg>/gs, '').replace(/<[^>]+>/g, '|').replace(/\|+/g, '|').replace(/^\||\|$/g, '').replace(/&amp;/g, '&');

ok('on the ocean beach at Riis Park it is an ocean station, not the one behind the beach in the inlet', () => { assert.equal(line(at(40.5660, -73.8730)), 'Marine Parkway Bridge, Rockaway Inlet'); assert.equal(near(40.5660, -73.8730), 'Rockaway Point'); });
ok('on the ocean at Rockaway Beach it is never a Jamaica Bay station', () => { assert.match(line(at(40.5780, -73.8300)), /^Beach Channel/); assert.equal(near(40.5780, -73.8300), 'East Rockaway Inlet'); });
ok('on a street it is the station on the water closest to you', () => { assert.match(near(40.7690, -73.9905), /^Hudson River, Pier 92/); assert.match(near(40.7736, -73.9566), /^Roosevelt Is/); assert.match(near(40.6602, -73.9690), /^Gowanus Bay/); assert.match(near(40.8677, -73.9212), /^West 207th/); });
ok('on the Bronx River it is one that river leads to, not one over the hill', () => { const p = at(40.8810, -73.8680); assert.equal(line(p), 'Broadway Bridge'); assert.notEqual(near(p.lat, p.lon), 'Broadway Bridge'); });
ok('water that leads to no station near is passed over for the next nearest', () => { assert.ok(near(40.9168, -74.1718)); assert.ok(near(41.0340, -73.7629)); });
ok('at every launch and Shore Stop it is the station the sheet reads there, where that rule has one', () => { let n = 0; for (const p of PLACES) { const s = stationByWater(ALL, p), own = sameWater(ALL, p)[0]; assert.ok(s, p.id); if (own) { n++; assert.ok(s.id === own.s.id || Math.abs(nm(p, s) - nm(p, own.s)) < 0.15, `${p.id}: ${s.name}, not ${own.s.name}`); } } assert.ok(n > 60, n); });
ok('no stations, or nowhere near the water: none', () => { assert.equal(stationByWater([], at(40.7, -74)), null); assert.equal(stationByWater(null, at(40.7, -74)), null); assert.equal(stationByWater(ALL, at(42.36, -71.06)), null); assert.equal(shoreNearest(at(42.36, -71.06)), null); });
ok('it is quick enough for a phone', () => { const t = performance.now(); for (let i = 0; i < 50; i++) stationByWater(ALL, at(40.55 + i * 0.007, -74.1 + i * 0.006)); assert.ok(performance.now() - t < 6000); });

ok('the messages, word for word', () => {
  assert.equal(text(noteHTML('off')), 'Location is off|Allow location for this site in settings.|How to turn it on|Enter a place'); // the owner's own words
  assert.equal(text(noteHTML('rough')), 'Location is approximate|Turn on Precise Location in settings.|How to turn it on|Enter a place');
  assert.equal(text(noteHTML('lost')), 'Location unavailable|Try outdoors, or enter a place.|Use my location|Enter a place');
  assert.equal(text(noteHTML('far')), 'You’re outside our area|We cover New York City waters for now.|Enter a place');
  assert.equal(text(noteHTML('off', ['enter'])), 'Location is off|Allow location for this site in settings.|How to turn it on');
});
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1', MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15';
const PIXEL = 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Mobile Safari/537.36';
ok('the phone and the browser in use', () => {
  assert.deepEqual(device(IPHONE, 5, false), { kind: 'apple', name: 'iPhone', home: false, browser: 'Safari' });
  assert.equal(device(IPHONE.replace('Version/26.0', 'CriOS/146.0'), 5, false).browser, 'Chrome');
  assert.equal(device(MAC, 5, false).name, 'iPad'); assert.equal(device(MAC, 0, false).kind, 'computer');
  assert.deepEqual(device(PIXEL, 5, false), { kind: 'android', name: 'Android', home: false, browser: 'Chrome' });
  assert.equal(device(PIXEL.replace('Chrome/146', 'SamsungBrowser/29 Chrome/136'), 5, false).browser, 'Samsung Internet');
});
ok('the steps name the settings as Apple and Google do, and only those of the phone in use', () => {
  const a = text(steps(device(IPHONE, 5, false)).join('')), h = text(steps(device(IPHONE, 5, true)).join('')), g = text(steps(device(PIXEL, 5, false)).join(''));
  for (const x of ['Privacy & Security', 'Location Services', 'Safari Websites', 'While Using the App', 'Precise Location', 'Website Settings', 'Allow']) assert.ok(a.includes(x), x);
  for (const x of ['Use location', 'App info', 'Permissions', 'Allow only while using the app', 'Use precise location', 'Site controls']) assert.ok(g.includes(x), x);
  assert.ok(!/Android|Chrome/.test(a) && !/Safari|iPhone/.test(g)); assert.ok(h.includes('open it again') && !h.includes('Website Settings'));
  assert.ok(!/[—–]/.test(a + h + g));
});
