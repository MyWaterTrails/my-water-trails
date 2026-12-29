// The Weather line says only what is about to change (Copy Matrix wx.summary; decision, Dec 28).
import assert from 'node:assert/strict';
import { changeLine } from '../src/wxchange.js';
const H = 36e5, t0 = Date.parse('2026-12-28T17:00:00Z'); // 12 PM ET
const hrs = (list, temps = 44) => list.map((text, i) => ({ h: t0 + i * H, text, temp: Array.isArray(temps) ? temps[i] : temps }));
const say = (l, temps, today) => changeLine(hrs(l, temps), today).replace(/\u202f/g, ' ');
const R = 'Light Rain', C = 'Cloudy', CR = 'Chance Light Rain';
assert.equal(say([R, R, R, R]), '', 'steady rain says nothing');
assert.equal(say([R, CR, CR, R], [44, 43, 44, 44]), '', 'the same rain worded as a chance is not a change');
assert.equal(say([C, C, C, 'Mostly Cloudy']), '', 'steady cloud says nothing');
assert.equal(say([R, R, C, C]), 'Rain ends around 2 PM.');
assert.equal(say([R, R, C, C, R, R]), 'Rain pauses around 2 PM, back around 4 PM.');
assert.equal(say([R, C, R, R]), '', 'one dry hour is not the end of the rain');
assert.equal(say([C, C, R, R]), 'Rain begins around 2 PM.');
assert.equal(say([C, C, CR, CR]), 'Rain possible around 2 PM.');
assert.equal(say([R, R, 'Snow', 'Snow']), 'Rain turns to snow around 2 PM.');
assert.equal(say(['Fog', 'Fog', 'Sunny', 'Sunny']), 'Fog ends around 2 PM.');
assert.equal(say([R, R, R, 'Chance Showers And Thunderstorms', R]), 'Thunderstorms possible around 3 PM.', 'one hour of thunder is always said');
assert.equal(say(['Sunny', 'Mostly Sunny', 'Mostly Cloudy', C]), 'Clouds increase by 2 PM.');
assert.equal(say([C, 'Partly Cloudy', 'Sunny', 'Clear']), 'Skies clear by 1 PM.');
assert.equal(say([C, C, C], [50, 45, 41]), '', 'a 9 degree fall is not said');
assert.equal(say([R, R, C, C], [50, 45, 41, 38]), 'Rain ends around 2 PM. Temperature falls to 38°F by 3 PM.');
assert.equal(say([R, null, C, C]), '', 'an unknown hour next to the change: no change is claimed');
assert.equal(say([]), ''); assert.equal(say([R]), '');
const day = [...Array(24)].map((_, i) => 40 + Math.round(12 * Math.sin(((i - 9) / 24) * 2 * Math.PI)));
assert.equal(changeLine([...Array(24)].map((_, i) => ({ h: t0 - 12 * H + i * H, text: C, temp: day[i] })), false), '', 'the usual evening cooling on another day is not said');
console.log('weather change line: all passed');
