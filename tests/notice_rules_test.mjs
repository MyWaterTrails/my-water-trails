// The six general rules for unclear notices (Dec 30, 2026). Words of past Coast Guard notices, no names. No network, no browser.
import assert from 'node:assert/strict';
import { readNotice, noticeNow, sortNotices } from '../src/data/uscg.js';
import { routeOf } from '../src/data/named.js';
let n = 0; const is = (what, a, b) => { assert.deepEqual(a, b, what); n++; console.log('PASS', what); };
const N = (kind, text, o = {}) => readNotice({ id: 'bnm:1', kind, title: 'x', text, checks: [], points: [], time_confirmed: true, issued: '2026-10-01T12:00:00Z', ...o });
const card = (o) => [o.title, o.sum];

// 1. the Coast Guard's own condition words
const bridge = (text, place) => N('bridge', text, { place });
is('a bridge by its own name line', card(bridge('1. BRIDGE NAME : ROGERS BEACH BRIDGE 3. NARRATIVE: Reported: inoperable, unable to open due to mechanical failure.', 'Long Island - West Hampton - Quantuck Canal')), ['Rogers Beach Bridge out of service', 'The drawbridge is reported out of service because of a mechanical failure.']);
is('a barrier is not a drawbridge', card(bridge('1. BRIDGE NAME: STAMFORD HURRICANE BARRIER 2. NARRATIVE: Reported: closed due to weather conditions.', 'Stamford Harbor')), ['Stamford Hurricane Barrier closed', 'The barrier is reported closed because of the weather. Read the notice for the hours.']);
is('closed to boats, and why', card(bridge('THE ATLANTIC BEACH BRIDGE IS CLOSED TO VESSEL TRAFFIC DUE DAMAGE SUSTAINED FROM HIGH WINDS.', 'Reynolds Channel')), ['Atlantic Beach Bridge closed to boats', 'The bridge is reported closed to vessel traffic because of wind damage.']);
is('closed to cars says nothing about boats', bridge('THE ATLANTIC BEACH BRIDGE IS CLOSED TO VEHICULAR TRAFFIC.', 'Reynolds Channel').unread, true);
is('a bridge notice also headed "Cancellation" is not read', bridge('SAFETY BROADCAST NOTICE TO MARINERS CANCELLATION THE RARITAN RIVER DRAW BRIDGE WILL BE CLOSED FOR 24 HOURS', 'Raritan River').unread, true);
is('a bridge name is never taken from free text', bridge('PAT EXAMPLE BRIDGE TENDER SAYS THE SPAN IS INOPERABLE', 'Raritan River').title, 'Bridge out of service, Raritan River');
const buoy = (text) => N('aid-to-navigation', text, { aids: ['Buoy 5'] }).title;
is('misspelled', [buoy('BUOY 5 REPORTED EXTIGUSIHED'), buoy('BUOY 5 CONTINOUSLY LIT'), buoy('BUOY 5 IS OFFSTATION')], ['Buoy 5 out', 'Buoy 5 lit all day', 'Buoy 5 off station']);
is('the opposite is not a condition', [buoy('BUOY 5 IS NO LONGER MISSING'), buoy('BUOY 5 IS NOT EXTINGUISHED'), buoy('BUOY 5 HAS NOT BEEN VERIFIED. BUOY 5 IS MISSING')], ['Buoy 5', 'Buoy 5', 'Buoy 5 missing']);
is('a sound signal', card(N('aid-to-navigation', 'Report verified. ROMER SHOAL SOUNDS SIGNAL INOP', { aids: ['Romer Shoal Light'] })), ['Romer Shoal Light sound signal not working', 'Confirmed with its sound signal not working. Mariners are urged to use caution in the area.']);
const many = N('aid-to-navigation', 'LLNR: 35785 C. NARRATIVE: BUOY 11 REPORTED EXTIGUSIHED, SEASONAL DISESTABLISH NEXT MONTH. LLNR: 35810 Reported: missing.', { place: 'Shrewsbury River' });
is('several aids: every condition, and the notice says which', card(many), ['2 buoys and lights, Shrewsbury River: out or missing', 'Reported extinguished or missing. The notice says which. Mariners are urged to use caution in the area.']);

// 2. the event, and its route, in the notice's own words
is('an event', N('marine-event', 'NARRATIVE: Reported: reenactment.', { place: 'Pelham Bay' }).title, 'Reenactment, Pelham Bay');
is('a route between two places', routeOf('PADDLEBOARDERS WILL TRANSIT SOUTH FROM THE KINGSLAND POINT PARK BOAT RAMP TO THE SLEEPY HOLLOW LIGHTHOUSE THEN TURN AROUND'), 'Kingsland Point Park Boat Ramp to Sleepy Hollow Lighthouse');
is('a route between two streets', routeOf('A COURSE THAT STARTS FROM A BARGE NEAR 81ST STREET IN MANHATTAN, NY, THEN CONTINUES NORTH ALONG THE EASTERN SHORE OF THE HUDSON RIVER TO A BARGE NEAR 99TH STREET IN MANHATTAN'), '81st Street to 99th Street');
is('not a route: a time, a person, an end that is no place', [routeOf('FROM 6:15 P.M. TO 7:30 P.M.'), routeOf('FROM PAT EXAMPLE TO SAM EXAMPLE'), routeOf('FROM ORCHARD BEACH TO THE FINISH.')], [null, null, null]);

// 3. limits written out in words
const whale = N('general', 'RIGHT WHALE SLOW ZONE', { bounds: [[39.83333, -73.95], [40.35, -73.28333]], ends: '2026-12-13T04:59:00Z' });
const mi = (lat, lon) => sortNotices([whale], [{ lat, lon }], Date.parse('2026-12-01T12:00:00Z'));
is('inside the limits, and north of them', [[40.1, -73.6], [40.45, -73.6]].map(([lat, lon]) => { const s = JSON.stringify(mi(lat, lon)); return +(/"mi":([\d.]+)/.exec(s) || [])[1] >= 0 && Math.round((/"mi":([\d.]+)/.exec(s) || [])[1]); }), [0, 7]);

// 4. a zone the federal rules draw once
const bay = N('zone', 'THE COAST GUARD IS ENFORCING A SECURITY ZONE IN THE BOWERY BAY', { place: 'Bowery Bay', no_entry: true, starts: '2026-11-18T19:50:00Z', ends: '2026-11-18T20:30:00Z' });
is('its limits come from the rule a person read', [bay.sure, /between the Rikers Island Bridge, Rikers Island and the west end of LaGuardia Airport/.test(bay.sum)], [true, true]);
is('and the card says so', [bay.note, N('zone', 'SECURITY ZONE NEAR ELLIS ISLAND', { no_entry: true }).note], ['The notice gives no limits. These are from the federal rule, 33 CFR 165.164.', undefined]);
is('another notice from the same bay does not get them', N('zone', 'SAFETY ZONE FOR FIREWORKS IN BOWERY BAY', { place: 'Bowery Bay', no_entry: true }).sure, false);

// 5. hours that repeat each night
const film = N('zone', 'FILMING', { no_entry: true, place: 'Queens', starts: '2026-10-26T20:00:00Z', ends: '2026-10-29T08:00:00Z', daily: ['16:00', '04:00'] }), at = (t) => noticeNow(film, Date.parse(t));
is('by day it says when it is on, and is not in effect', [at('2026-10-27T16:00:00Z').level === 'warn', at('2026-10-27T16:00:00Z').when], [false, ['Each night, 4:00 PM to 4:00 AM, Mon, Oct 26 to Thu, Oct 29']]);
is('at night it is in effect', [at('2026-10-28T02:00:00Z').level, at('2026-10-28T07:00:00Z').level], ['warn', 'warn']);

is('and says until when tonight', at('2026-10-28T02:00:00Z').when, ['In effect now · until 4:00 AM', 'Each night, 4:00 PM to 4:00 AM, Mon, Oct 26 to Thu, Oct 29']);
is('after the last night it is gone', at('2026-10-29T08:00:01Z').gone, true);
// 6. where a bridge is: the water it crosses, never the chapter of the Light List it is printed under
const b6 = bridge('SHINNECOCK BAY TO EAST ROCKAWAY INLET - REYNOLDS CHANNEL - THE ATLANTIC BEACH BRIDGE IS CLOSED TO VESSEL TRAFFIC', 'New York - Shinnecock Bay To East Rockaway Inlet - Reynolds Channel');
is('Reynolds Channel, not Rockaway Inlet, and the card says so', [b6.pts[0][1] > -73.76, b6.sure, b6.where], [true, true, 'Reynolds Channel']);
is('a chapter stays when nothing else names the water', N('aid-to-navigation', 'IS MISSING', { aids: ['Race Rock Light'], place: 'Block Island Sound to Gardiners Bay - Race Rock Light' }).where, 'Block Island Sound to Gardiners Bay, Race Rock Light');
is('South River is in New Jersey, off this map', [bridge('THE SOUTH RIVER RR BRIDGE IS OOS AND STUCK IN THE CLOSED POSITION', 'South River - Sayreville - Nj').side], ['jersey']);
console.log(`${n} checks passed`);
