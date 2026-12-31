// Coast Guard notices: Broadcast Notices to Mariners (Sector New York, Sector Long Island Sound) and Coast Guard zones in the
// Federal Register, read from notices.json, which the data repository's collector publishes (owner, Dec 27: "Connect the
// notices"). NWS alerts in that file are ignored: the app asks NWS itself, every 2 minutes.
//
// Three rules (strategy, Dec 26):
//  - Never fill in what a notice does not say. Hours that cannot be read say so; a failed check never reads as zero.
//  - The words of a report can hold the name and phone number of whoever called it in. They are never shown or saved: cards
//    are written from the facts read here, and an open card shows the words with the reporter left out (noticeText.js).
//  - A notice belongs to a place. Those within NEAR_MI of it come first; the rest stay one tap away.
import { getJSON, nm, miles, localMidnight, TZ, HOUR } from '../util.js';
import { noticeLines } from './noticeText.js';
import { namedPlace, eventName, zoneFor, fromShore, routeOf } from './named.js';
import { AID_AT, AID_FAR, HUDSON_AIDS, AIDS, BRIDGES, WATERS, ELSEWHERE } from './aidPlaces.js';

// The live file is written every 10 minutes by the notices job on AWS, once that is on (pull request 5 in the data repository).
// The GitHub copy is the one that exists today; its job runs hours apart. The newer of the two is used.
export const LIVE_URL = 'https://pub-6f43b74bab06453dac8b12bed9f8915d.r2.dev/notices.json';
export const NOTICES_URL = 'https://raw.githubusercontent.com/MyWaterTrails/my-water-trails-data/notices-data/notices.json';
/** Where paddlers can look when the app cannot: the Coast Guard's own search page. */
export const OFFICIAL_URL = 'https://www.navcen.uscg.gov/broadcast-notice-to-mariners-search?district=1';
export const NEAR_MI = 5;         // straight line: anything within 5 miles along the water is always inside it
const ROUGH_MI = 2;               // how far off a position taken from an aid's neighbours can be
export const LATE_AFTER = HOUR;   // proposed, Dec 26: past this the page says the list may be out of date
const SOURCES = [/broadcast/i, /federal register/i];

/** Facts read from a full Federal Register rule by a person, since the file holds only the rule's summary. `exception` is what the rule lets
 *  human-powered vessels do: the closed card then says "Exception for paddlers". Never written from a summary. */
const RULES = {
  // Read Dec 27, 2026 at federalregister.gov, 33 CFR 165.T01-0336: (a) corner points, (c)(3) exception, (d) enforcement period.
  'fr:2026-09145': {
    title: 'No entry near Pier 66, Hudson River',
    sum: 'Hudson Tunnel construction. Vessels and people may not enter without Coast Guard permission.',
    exception: 'human-powered vessels going directly to or from the Pier 66 area may cross the southern part of the zone, east of Hazard Buoy D, unless the Coast Guard directs otherwise.',
    where: 'Hudson River',
    pts: [[40.75564, -74.00662], [40.75648, -74.0085], [40.75668, -74.01135], [40.75525, -74.01338], [40.75383, -74.01351], [40.75223, -74.0129], [40.75209, -74.01045], [40.75255, -74.0101], [40.75186, -74.00855]],
  },
};

/** Zones the Code of Federal Regulations draws once and a notice only switches on, naming the water but not the limits. `is` is the zone in the
 *  notice's own words. A person reads the rule and enters it here; nothing is ever taken from it by the app. */
const DRAWN = [
  // Read Dec 30, 2026, 33 CFR 165.164(a)(3), Marine Air Terminal, LaGuardia Airport. The other zone there, 165.169(a)(7), is always in force, so it is not the one a notice switches on.
  { is: /security zone in (?:the )?bowery bay/i, note: 'The notice gives no limits. These are from the federal rule, 33 CFR 165.164.', limit: ' between the Rikers Island Bridge, Rikers Island and the west end of LaGuardia Airport', pts: [[40.77694, -73.89167], [40.78667, -73.885], [40.78333, -73.87889]] },
];
const drawn = (n) => (n.kind === 'zone' ? DRAWN.find((z) => z.is.test(n.text || '')) : null);

// ---------- where ----------
/** "Shinnecock Bay to East Rockaway Inlet - Reynolds Channel": the first part is a chapter of the Light List, 60 miles long, and not where the notice is. */
const noChapter = (t) => String(t || '').replace(/(^|[-\u2013])\s*[a-z' ]{4,30} to [a-z' ]{4,30}\s*(?=[-\u2013])/gi, '$1');
const NUMBERS = /\b(\d{5}(?:\.\d+)?)\b/g;
/** Every Light List number in a notice: "LLNR: 27330", "LLNR: 38385, 38410", "(LLNR-34630)". */
const listNumbers = (t) => [...new Set([...t.matchAll(/LL?N+R\b[-:\s]*((?:\d{5}(?:\.\d+)?[,\s]*)+)/gi)].flatMap((m) => m[1].match(NUMBERS) || []).map(Number))];
const table = (t) => new Map(t.split('|').map((x) => { const [n, lat, lon] = x.split(' ').map(Number); return [n, [40 + lat / 1000, -(70 + lon / 1000)]]; }));
const EXACT = table(AID_AT), FAR = table(AID_FAR), ON_HUDSON = table(HUDSON_AIDS), KNOWN = [...FAR.keys()].sort((a, b) => a - b);
/** Where a number not in NOAA's list is: between its two neighbors there, since the numbers run along the shore, when those are close enough together. */
const between = (n) => { const i = KNOWN.findIndex((x) => x > n), a = FAR.get(KNOWN[i - 1]), b = FAR.get(KNOWN[i]); if (!a || !b) return null;
  const [p, q] = [a, b].map(([lat, lon]) => ({ lat, lon })); return miles(nm(p, q)) <= 2 * ROUGH_MI ? Object.assign([(p.lat + q.lat) / 2, (p.lon + q.lon) / 2], { rough: true }) : null; };
/** Where one Light List number is: its own position, else its neighbours' (rough: true), 'outside' the city's waters with no position, or null
 *  when it is not known or when the number and the notice's own words name different waters. */
function aidAt(n, words) {
  if (EXACT.has(n)) return EXACT.get(n);
  const r = AIDS.find(([a, b]) => n >= a && n <= b);
  if (!r || (r[2] instanceof RegExp && !r[2].test(words))) return null;
  if (FAR.has(n)) return FAR.get(n);
  if (r[2] instanceof RegExp) return between(n) || 'outside';
  return Object.assign([r[2], r[3]], { rough: true });
}
/** Positions printed as degrees and minutes, "40-36.117N 074-0.800W": for an aid off station, where it is now. */
const printed = (t) => [...t.matchAll(/\b(\d{2})-(\d{1,2}(?:\.\d+)?)\s*N[\s,/]*0?(\d{2})-(\d{1,2}(?:\.\d+)?)\s*W\b/gi)].map((m) => [+m[1] + m[2] / 60, -(+m[3] + m[4] / 60)]);
/** The number of a Hudson River buoy or light. Past the last one with a position, 58, it is further up the river. */
const onHudson = (a) => +(/^hudson river\b.*?(\d+)[a-z]?$/i.exec(a) || [])[1];
const upriver = (names) => names.length > 0 && names.every((a) => onHudson(a) > 58);

// ---------- outside the harbor ----------
/** The water of the two sectors whose notices the app has, New York and Long Island Sound: latitude, longitude (33 CFR 3.05-30 and 3.05-35;
 *  the state lines inland, where there is no water to paddle, are simplified). */
const SECTORS = [[40.3, -74.51], [40.3, -73.98], [38.47, -70.18], [37.95, -69.3], [38.41, -67.69], [41.304, -71.858], [41.35, -71.808], [41.4, -71.8], [42.01, -71.8],
  [42.05, -73.5], [42.75, -73.27], [43.55, -73.25], [43.6, -74.65], [42, -74.65], [42, -75.36], [41.357, -74.695]];
const inSectors = (p) => SECTORS.reduce((c, a, i) => { const b = SECTORS.at(i - 1); return (a[0] > p.lat) !== (b[0] > p.lat) && p.lon < ((b[1] - a[1]) * (p.lat - a[0])) / (b[0] - a[0]) + a[1] ? !c : c; }, false);
/** False where the water within NEAR_MI is not all in those sectors: the app can then never say there are no notices. */
export const covered = (p) => { const d = NEAR_MI / 69, e = d / Math.cos((p.lat * Math.PI) / 180); return [[0, 0], [d, 0], [-d, 0], [0, e], [0, -e]].every(([a, o]) => inSectors({ lat: p.lat + a, lon: p.lon + o })); };
/** The side of the harbor a place is on, or null in the harbor itself, which ends 5 miles inside the waters where every aid is placed. */
const sideOf = (p) => (p.lat > 41.35 && p.lon < -73.5 ? 'hudson' : p.lon > -73.7 ? 'sound' : p.lat < 40.48 ? 'jersey' : p.lat > 40.9 && p.lon < -73.8 ? 'hudson' : null);
/** The side a notice is on, by its words, and for the Hudson how far up it begins: NOAA's list places every numbered aid up to Poughkeepsie. */
const SIDES = [['jersey', /shrewsbury|navesink|south river|manasquan|shark river|barnegat/i], ['hudson', /hudson|albany|troy|selkirk|livingston ave|catskill|kingston|saugerties|poughkeepsie|newburgh|beacon harbor|peekskill|haverstraw|tappan|cuomo|bear mountain/i]];
const side = (words) => { const s = (SIDES.find(([, re]) => re.test(words)) || ['sound'])[0]; return { side: s, from: s === 'hudson' ? 41.64 : -90 }; };

/** Places a notice by the first of these it has: a rule read by a person, a printed position, Light List numbers, a bridge on
 *  the chart, the name of the water. {pts, outside, sure, rough, side, from}: sure is false when only a large water's name is known; rough is
 *  true when a position comes from an aid's neighbours. */
export function locate(n) {
  const text = `${n.place || ''} ${n.title || ''} ${n.text || ''}`, names = n.aids || [], words = `${n.place || ''} ${names.join(' ')} ${/long island sound/i.test(n.area || '') ? n.area : ''}`;
  const out = (sure) => ({ outside: true, sure, ...side(`${words} ${n.title || ''} ${n.kind === 'bridge' ? text : ''}`) });
  if (RULES[n.id]) return { pts: RULES[n.id].pts, sure: true };
  if (drawn(n)) return { pts: drawn(n).pts, sure: true };
  if (Array.isArray(n.bounds)) return { pts: null, box: n.bounds, sure: true }; // limits written out in words, read by the collector
  // a position that is not where the notice says it is counts for nothing, here as in the collector
  const given = (n.points || []).length ? n.points : (n.checks || []).includes('position_not_at_place') ? [] : printed(text);
  if (given.length && n.kind !== 'aid-to-navigation') return { pts: given, sure: true };
  // an aid off station counts where it belongs and where it was seen
  const nums = listNumbers(text), found = nums.map((x) => aidAt(x, words)), pts = found.filter(Array.isArray);
  if (given.length) return { pts: [...given, ...pts], sure: true };
  if (pts.length) return { pts, sure: !found.includes(null), rough: pts.some((x) => x.rough) };
  if (found.length && found.every((x) => x === 'outside')) return out(true);
  if (n.kind === 'bridge') { const b = BRIDGES.filter((x) => x.length > 2 && x[0].test(text)), on = b.filter((x) => x[2] != null); if (b.length) return on.length ? { pts: on.map((x) => [x[2], x[3]]), sure: true } : out(true); }
  const told = `${n.place || ''} ${n.kind === 'bridge' ? text : ''}`; if (ELSEWHERE.test(noChapter(n.place)) || n.kind === 'bridge' && ELSEWHERE.test(noChapter(n.text))) return out(true);
  if (upriver(names)) return out(!nums.length);
  if (names.length && names.every((a) => ON_HUDSON.has(onHudson(a)))) return { pts: names.map((a) => ON_HUDSON.get(onHudson(a))), sure: !nums.length };
  const w = WATERS.find(([re]) => re.test(noChapter(n.place))) || WATERS.find(([re]) => re.test(noChapter(text)));
  if (w) return { pts: w[2], sure: w[1] && !nums.length, ...(w[3] && { side: w[3], from: w[3] === 'hudson' ? 40.97 : -90 }) }; // "Hudson River" alone can be any of it
  if (ELSEWHERE.test(told)) return out(true);
  return /long island sound/i.test(n.area || '') ? out(false) : { pts: null, sure: false };
}

// ---------- what ----------
const CONDITIONS = [[/disestablish[\s\S]*winter|winter[\s\S]*disestablish/i, 'removed for the winter'], [/disestablish/i, 'taken out by the Coast Guard'], [/sounds?\s+signal\s+(?:is\s+)?(?:inop|not working|out of service)/i, 'sound signal not working'], [/\bexti[ngushi]{4,9}ed/i, 'out'], [/improper characteristics/i, 'showing the wrong light'],
  [/off[\s-]*station/i, 'off station'], [/missing/i, 'missing'], [/submerged|sunk/i, 'submerged'], [/adrift/i, 'adrift'], [/washed (?:ashore|up)/i, 'washed ashore'], [/destroyed/i, 'destroyed'], [/damaged|struck|leaning/i, 'damaged'], [/\bunlit\b/i, 'out'], [/contin\w*sly lit/i, 'lit all day'], [/riding low/i, 'riding low'], [/relocated/i, 'moved'], [/\binop(?:erable|erative)?\b|not working/i, 'not working']];
/** A notice's words without what it says is not so: "no longer missing", "not extinguished". */
const asSaid = (t) => t.replace(/\b(?:not|no longer|never)\s+(?:(?:been|be|currently)\s+)?(?:exti[ngushi]{4,9}ed|missing|off[\s-]?station|adrift|damaged|submerged|sunk|destroyed|unlit|inoperable|closed|stuck)\b/gi, '');
const CAUSES = [[/damage[\s\S]{0,40}high winds?/i, ' because of wind damage'], [/high winds?|heavy winds?/i, ' because of high winds'], [/truck/i, ' after a truck hit a warning gate'], [/severe weather|weather conditions/i, ' because of the weather'],
  [/mechanical failure|mechanical issues?/i, ' because of a mechanical failure'], [/electrical (?:issues?|fault|failure)/i, ' because of an electrical fault'], [/due (?:to )?maintenance/i, ' for maintenance']];
const list = (a) => (a.length > 1 ? `${a.slice(0, -1).join(', ')} or ${a.at(-1)}` : a[0] || '');
const PLAIN = { out: 'extinguished', 'sound signal not working': 'with its sound signal not working' };
const aidName = (s) => s.replace(/\bLb\b/g, 'Lighted Buoy').replace(/\b(Bouy|Navisenk)\b/g, (x) => ({ Bouy: 'Buoy', Navisenk: 'Navesink' }[x])).replace(/\b(Rc|Rb|Ra)\b$/, (x) => x.toUpperCase()).replace(/\b(\d+[a-z])\b/g, (x) => x.toUpperCase());
/** "Ny - Jamaica Bay", "Coney Island - New York", "Hudson River, Ny" -> the water's own name. */
export function waterName(p) {
  const drop = /^(ny|nj|new york|new jersey|connecticut|new york harbor|safety zone|fireworks display)$/i;
  const parts = String(p || '').replace(/ in the vicinity of .*/i, '').split(/\s*-\s+|\s+-\s*|\s*–\s*|,\s*/).map((x) => x.replace(/\s*\(.*?\)/g, '').trim()).filter((x) => x && !drop.test(x));
  return parts.slice(0, 2).filter((x, i, a) => a.indexOf(x) === i).join(', ');
}
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1), titled = (s) => s.toLowerCase().replace(/(^|[\s-])[a-z]/g, (x) => x.toUpperCase());
const TIME = /\d{1,2}(?::\d{2})?\s*[ap]\.?m\b|\d{4}\s*(?:hrs?|hours)\b|\bnoon\b|\bmidnight\b/i;
const DATE_WORDS = /^(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?|on|from|until|till|to|through|between|and|at|noon|midnight|local|time|\d{1,2}(?:st|nd|rd|th)?|20\d{2}|\d{4}|\d{1,2}:\d{2}|\d{1,2}(?::\d{2})?[ap]\.?m|[ap]\.?m|hrs?|hours)$/i;
/** The hours in the Coast Guard's words, when the app could not read them: the first run of date and clock words that holds a
 *  time. Any other word ends it, so a name or a phone number can never be part of it. */
function hoursQuoted(t) {
  let run = [];
  const done = () => run.join(' ').replace(/^(?:and|at|to|20\d{2})\s+/i, '').replace(/[\s,.]+$/, '').replace(/\s+(?:and|at|to|on|from)$/i, '');
  for (const w of t.split(/\s+/).concat('.')) {
    if (DATE_WORDS.test(w.replace(/[,.;]+$/, ''))) run.push(w); else { if (TIME.test(run.join(' '))) return done().toLowerCase().replace(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|mon|tue|wed|thu|fri|sat|sun)/g, cap); run = []; }
  }
  return '';
}

const UNREAD = 'We could not confirm the hours, so read the notice before you go.';
/** One notice from the file, as the facts a card needs, and its text with whoever reported it left out. */
export function readNotice(n) {
  const t = String(n.text || ''), names = (n.aids || []).map(aidName), short = noChapter(n.place), place = /\b(?:river|bay|channel|creek|harbor|inlet|sound|kill|canal|cove|basin)\b/i.test(short) ? short : n.place || '', water = waterName(place), rule = RULES[n.id], fr = String(n.id).startsWith('fr:');
  const at = locate(n), zone = n.kind === 'zone', name = zone && /fireworks?/i.test(n.title) ? 'Fireworks safety zone' : n.title;
  const url = /^https:\/\/(content\.govdelivery\.com|public\.govdelivery\.com|www\.federalregister\.gov)\//.test(n.url || '') ? n.url : null;
  const o = { id: n.id, kind: n.kind, url, src: fr ? `US Coast Guard · Federal Register ${String(n.id).slice(3)}` : `US Coast Guard${/^sector /i.test(n.area || '') ? ` ${n.area}` : ''}${n.number ? ` · ${n.number}` : ''}`,
    issued: n.issued || null, starts: n.starts || null, ends: n.ends || null, retires: n.message_ends || null, sureTime: n.time_confirmed !== false, partTime: (n.checks || []).includes('enforced_part_time'), noEntry: !!n.no_entry,
    pts: at.pts || null, outside: !!at.outside, side: at.side, from: at.from, sure: at.sure, rough: !!at.rough, box: at.box || null, daily: Array.isArray(n.daily) && n.daily.length === 2 ? n.daily : null, text: noticeLines(t, [n.place, n.title, ...(n.aids || [])]), rule: fr, where: rule?.where || water };
  if (zone) {
    o.type = /regulated navigation/i.test(n.title) ? 'Regulated area' : 'Safety zone';
    if (/security/i.test(n.title)) o.type = 'Security zone';
    // what and where: "Fireworks near Liberty Island", else "Drone display safety zone, Hudson River", else as before, "Safety zone, Hudson River"
    const spot = !rule && !fr && namedPlace(t), what = !rule && !fr && zoneFor(`${n.title} ${t}`), plain = what === 'Drone display' ? 'Drone display safety zone' : cap(name.toLowerCase()); o.named = !!spot;
    o.title = rule?.title || (spot ? `${what || plain} near ${spot}` : `${plain}${water ? `, ${water}` : ''}`);
    const r = /(\d{2,3}|\d,?\d{3})[\s-]*(yard|foot|feet)s?\b/i.exec(t), barge = /barge/i.test(t) && /firework/i.test(`${n.title} ${t}`);
    const limit = drawn(n) ? drawn(n).limit : r ? ` within ${r[1]} ${/yard/i.test(r[2]) ? 'yards' : 'feet'}${barge ? ' of the fireworks barge' : fromShore(t) ? ' of the shoreline' : ''}` : '';
    o.sum = rule?.sum || (o.type === 'Regulated area' ? 'The Coast Guard limits how vessels move here. Read the rule before you go.'
      : n.no_entry ? `No entry${limit} while the zone is ${fr ? 'enforced' : 'in effect'}, unless the Coast Guard authorizes it.` : 'Read the notice for its limits.');
    // the same words when the zone is in effect now, or when its hours could not be read
    if (n.no_entry && !rule && o.type !== 'Regulated area') {
      o.sumNow = limit ? `No entry${limit} unless the Coast Guard authorizes it.` : 'Stay out unless the Coast Guard authorizes entry.';
      o.sumUnsure = `No entry${limit} while the zone is in effect. ${UNREAD}`;
    }
    if (drawn(n)) o.note = drawn(n).note; // says on the card where the limits come from (owner, Dec 31)
    if (rule?.exception) o.exception = rule.exception;
    if (!o.sureTime) o.quote = hoursQuoted(t);
  } else if (n.kind === 'bridge') {
    // the name comes from the list of bridges, the notice's "Bridge name" line or its place line, never from its free text
    const said = asSaid(t), parts = place.split(/\s*-\s+|\s+-\s*|,\s*/).map((x) => x.trim()), line = (/\bbridge name\s*:\s*([a-z][a-z' -]{2,40}?(?:bridge|barrier))\b/i.exec(t) || [])[1];
    const b = parts.find((x) => /\b(?:bridge|barrier)$/i.test(x)), of = waterName(parts.filter((x) => x !== b).join(', ')), first = of.split(', ')[0], own = first && new RegExp(`\\b${first.replace(/[^a-z ]/gi, '.')} (rr |railroad )?(draw ?)?bridge\\b`, 'i').exec(t);
    const what = BRIDGES.filter(([re]) => re.test(t)).map((x) => x[1]).join(' and ') || (line && titled(line)) || b || (own ? `${first} ${own[1] ? 'Railroad ' : ''}${own[2] ? 'Draw ' : ''}Bridge` : '');
    const many = / and /.test(what), it = /barrier$/i.test(what) ? 'barrier' : 'drawbridge', why = (CAUSES.find(([re]) => re.test(said)) || [])[1] || '', open = /no etr/i.test(t) ? ' No estimated return to service.' : '';
    const undone = /\bcancellation\b/i.test(t); // also headed "Cancellation": it can mean the opposite, so its words are not read (BNM 0549-26)
    const [how, sum] = undone ? [': new notice', 'The Coast Guard has issued a notice about this bridge. Its words are below.']
      : /lights?\b[\s\S]{0,60}(?:out of service|extinguished)/i.test(said) ? ['lights out', 'Its navigation lights are reported out.']
      : /stuck/i.test(said) ? [`stuck in the ${/stuck in the (?:open|up)/i.test(said) ? 'open' : 'down'} position`, `The drawbridge is reported stuck${why}.${open}`]
        : /remain(?:s|ing)? (?:in the )?closed|closed position/i.test(said) ? [many ? 'stay closed' : 'stays closed', `The drawbridge${many ? 's' : ''} will not open${why}. Read the notice for the hours.`]
          : /out of service|\boos\b|\binop(?:erable|erative)?\b|unable to open/i.test(said) ? ['out of service', `The drawbridge is reported out of service${why}.${open}`]
            : /closed to (?:vessel|marine|boat|all) traffic/i.test(said) ? ['closed to boats', `The bridge is reported closed to vessel traffic${why}.${open}`]
              : /\b(?:is|are|be|been|reported:) closed\b(?! to)/i.test(said) ? ['closed', `The ${it} is reported closed${why}. Read the notice for the hours.${open}`]
                : [': new notice', 'The Coast Guard has issued a notice about this bridge. Its words are below.'];
    o.type = 'Bridge'; o.title = `${what || 'Bridge'} ${how}`.replace(' : ', ': ') + (!what && of ? `, ${of}` : ''); if (of) o.where = of;
    o.sum = sum; o.unread = /new notice/.test(how); // the card cannot say what changed: tools/notice_review.mjs lists it
  } else if (names.length) {
    const c = (CONDITIONS.find(([re]) => re.test(asSaid(t))) || [])[1], no = /not\s+verified|unverified/i.test(t), yes = !no && /verified|confirmed/i.test(t), one = names.length === 1;
    const same = names[0].replace(/\s+(channel\s+)?(lighted\s+)?(bell\s+)?(buoy|bouy)?\s*\d+\w*$/i, '');
    o.type = 'Aid to navigation'; o.unread = !c;
    o.title = `${one ? names[0] : `${names.length} buoys and lights, ${water || same}`}${c ? `${one ? '' : ':'} ${c}` : ''}`;
    o.sum = /removed|taken out/.test(c || '') ? `The Coast Guard has ${c === 'removed for the winter' ? 'taken ' + (one ? 'it' : 'them') + ' out for the winter' : 'taken ' + (one ? 'it' : 'them') + ' out'}.`
      : c === 'moved' ? `The Coast Guard has moved ${one ? 'it' : 'them'}.` : c ? `${yes ? 'Confirmed' : 'Reported'} ${PLAIN[c] || c}${no ? ', not yet verified' : ''}. Mariners are urged to use caution in the area.` : 'Read the notice for what changed.';
  } else if (n.kind === 'aid-to-navigation' && listNumbers(t).length > 1 && CONDITIONS.some(([re]) => re.test(asSaid(t)))) {
    // several aids, each with its own condition, and no line that names them all: the conditions the notice gives, not which aid has which
    const all = CONDITIONS.filter(([re, c]) => !/removed|taken out/.test(c) && re.test(asSaid(t))).map((x) => x[1]);
    o.type = 'Aid to navigation'; o.unread = !all.length; o.title = `${listNumbers(t).length} buoys and lights${water ? `, ${water}` : ''}${all.length ? `: ${list(all)}` : ''}`;
    o.sum = all.length ? `Reported ${list(all.map((c) => PLAIN[c] || c))}. The notice says which. Mariners are urged to use caution in the area.` : 'Read the notice for what changed.';
  } else {
    o.type = n.type || { 'marine-event': 'Marine event', 'marine-work': 'Marine work' }[n.kind] || 'Notice';
    const spot = namedPlace(t), what = eventName(`${n.title} ${t}`); o.named = !!(what && spot); o.unread = !what;
    o.title = what && spot ? `${what} near ${spot}` : `${what || o.type}${water ? `, ${water}` : ''}`; o.sum = 'The Coast Guard has issued a notice here. Its words are below.';
    o.route = what ? routeOf(t) : null; if (o.route) o.where = o.route;
  }
  return o;
}

// ---------- when ----------
const day = (t) => new Date(t).toLocaleDateString('en-US', { timeZone: TZ, weekday: 'short', month: 'short', day: 'numeric', ...(new Date(t).getTime() - Date.now() > 300 * 24 * HOUR ? { year: 'numeric' } : {}) });
const clock = (t) => new Date(t).toLocaleTimeString('en-US', { timeZone: TZ, hour: 'numeric', minute: '2-digit' });
/** A date with no hour in the file is that day in New York, summer or winter: it starts at 12:00 AM and, as an end, lasts through
 *  11:59 PM. Words that are not a date read as no date. */
function ms(s, end = false) {
  if (s == null) return null;
  const only = /^\d{4}-\d{2}-\d{2}$/.test(s), t = Date.parse(only ? `${s}T17:00:00Z` : s);
  return !Number.isFinite(t) ? null : !only ? t : end ? localMidnight(t, 1) - 60e3 : localMidnight(t);
}

/** How old the list is: {late, label: "Checked 7:58 PM", ago: "2 hr 17 min"}. Another day's check says which day. */
export function checkedAt(t, now = Date.now()) {
  if (!t) return { late: true, label: 'Not loaded', ago: '' };
  const m = Math.max(0, Math.round((now - t) / 60e3)), h = Math.floor(m / 60), d = Math.floor(h / 24), today = day(t) === day(now);
  return { late: now - t > LATE_AFTER, label: `Checked ${today ? '' : `${new Date(t).toLocaleDateString('en-US', { timeZone: TZ, weekday: 'short', month: 'short', day: 'numeric' })}, `}${clock(t)}`,
    ago: d > 1 ? `${d} days` : h ? `${h} hr${m % 60 ? ` ${m % 60} min` : ''}` : `${m} min` };
}

/** The one line of a closed card: whether to stay out, and when. Hours that were not read are never guessed. */
function brief(o, a, b, now, when, shut) {
  if (!o.sureTime) return 'Hours not confirmed. Read the notice.';
  if (a == null || a <= now || b == null) return when.join(' · ');
  if (o.daily) return repeats(o, a, b);
  const same = day(a) === day(b), from = clock(a), to = clock(b), one = same && from.slice(-2) === to.slice(-2); // "11:15 to 11:45 PM", "11:59 PM to 12:30 AM"
  return `${shut ? 'No entry ' : ''}${day(a)}, ${one ? from.slice(0, -3) : from} to ${same || b - a < 12 * HOUR ? to : `${day(b)}, ${to}`}`;
}

/** "Each night, 4:00 PM to 4:00 AM, Oct 26 to 29" for hours that repeat between two days. */
const hm = (s) => { const [h, m] = s.split(':').map(Number); return `${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`; };
const repeats = (o, a, b) => { const [x, y] = o.daily; return `Each ${x >= y || x >= '18:00' ? 'night' : 'day'}, ${hm(x)} to ${hm(y)}, ${day(a)} to ${day(b)}`; };
const inHours = (o, now) => { if (!o.daily) return true; const [x, y] = o.daily, c = new Date(now).toLocaleTimeString('en-GB', { timeZone: TZ, hour: '2-digit', minute: '2-digit' }); return x < y ? c >= x && c < y : c >= x || c < y; };

/** What a notice is at this moment: {gone, level, title, brief, sum, when: [lines], unsure}. It changes with the clock, even if no new
 *  file arrives: amber before a no-entry zone starts, red while it is in effect, gone when it ends. A zone that has started and
 *  gives no end is in effect. One whose hours could not be read stays amber and still says No entry first. */
export function noticeNow(o, now = Date.now()) {
  const a = ms(o.starts), b = ms(o.ends, true), r = ms(o.retires, true), issued = ms(o.issued);
  if (b != null && b <= now) return { gone: true };
  if (b == null && r != null && r + (o.sureTime ? 0 : 24 * HOUR) <= now) return { gone: true };
  const zone = o.kind === 'zone', on = zone && o.sureTime && a != null && a <= now && inHours(o, now), shut = zone && o.noEntry && !o.partTime && o.type !== 'Regulated area';
  const red = on && shut, unread = zone && !o.sureTime;
  const level = red ? 'warn' : o.kind === 'bridge' ? 'inf' : 'adv', long = b != null && b - now > 60 * 24 * HOUR;
  const started = a != null && a <= now ? a : issued, since = started != null ? `Since ${day(started)} · ` : '';
  const when = unread || !o.sureTime ? [] : o.daily && a != null && b != null ? [...(on ? [`In effect now · until ${hm(o.daily[1])}`] : []), repeats(o, a, b)] : a != null && a > now ? [`Starts ${day(a)}, ${clock(a)}`, ...(b != null ? [`Ends ${day(b)}, ${clock(b)}`] : zone ? ['No end time given'] : [])]
    : zone && o.partTime ? [`${b != null ? `Through ${day(b)} · ` : since}enforced only during the work`]
      : on ? (b == null ? [`In effect since ${day(a)}, ${clock(a)}`, 'No end time given'] : [long ? `In effect now · through ${day(b)}` : `In effect now · ends ${day(b)}, ${clock(b)}`])
        : [cap(`${issued != null ? `Since ${day(issued)} · ` : ''}${b != null ? `until ${day(b)}` : r != null ? `until ${day(r)}` : 'until cancelled'}`)];
  return { gone: false, level, title: (red || (unread && shut)) && !/^no entry/i.test(o.title) ? `No entry: ${o.title.charAt(0).toLowerCase()}${o.title.slice(1)}` : o.title,
    brief: brief(o, a, b, now, when, shut), sum: red && o.sumNow ? o.sumNow : !o.sureTime ? o.sumUnsure || `${o.sum} ${UNREAD}` : o.sum, when, unsure: !o.sureTime, upcoming: a != null && a > now };
}

/** Splits the notices that still stand by where they are from a place, or from the closest of several: near; unplaced, which could be near but the app cannot say
 *  so; afar, for a place outside the harbor: on the same side of it, at a distance the app does not know; and the rest. Only near ones count as "nearby". An unplaced one is shown with that said, never hidden and never counted.
 *  Order: no-entry zones in effect, zones, buoys and lights, bridges; nearest first. */
export function sortNotices(items, p, now = Date.now()) {
  const rank = (x) => (x.now.level === 'warn' ? 0 : x.kind === 'zone' ? 1 : x.kind === 'bridge' ? 3 : 2);
  const from = [].concat(p), all = (items || []).map((o) => {
    const mi = o.box ? Math.min(...from.map((q) => miles(nm(q, { lat: Math.min(Math.max(q.lat, o.box[0][0]), o.box[1][0]), lon: Math.min(Math.max(q.lon, o.box[0][1]), o.box[1][1]) })))) : o.pts ? Math.min(...o.pts.flatMap(([lat, lon]) => from.map((q) => miles(nm(q, { lat, lon }))))) : null;
    return { ...o, now: noticeNow(o, now), mi, sure: o.sure && !(o.rough && Math.abs(mi - NEAR_MI) <= ROUGH_MI) }; // too rough to say which side of 5 miles it is on
  }).filter((x) => !x.now.gone)
    .sort((x, y) => rank(x) - rank(y) || (x.mi ?? 1e3) - (y.mi ?? 1e3) || (Date.parse(y.issued) || 0) - (Date.parse(x.issued) || 0));
  const group = (x) => (x.outside ? 'rest' : !x.sure && (x.mi == null || x.mi <= NEAR_MI + (x.rough ? ROUGH_MI : 0)) ? 'unplaced' : x.mi != null && x.mi <= NEAR_MI ? 'near' : 'rest');
  const at = from.length === 1 && sideOf(from[0]), afar = (x) => at && x.side === at && from[0].lat >= x.from && (x.outside || !x.sure);
  const of = (g) => all.filter((x) => { const k = group(x); return (k === 'rest' && afar(x) ? 'afar' : k) === g; });
  return { near: of('near'), unplaced: of('unplaced'), afar: of('afar'), rest: of('rest'), side: at || null };
}

// ---------- the file ----------
/** Reads the file into {items, checked, missing}. checked is when the older of the two Coast Guard sources was last read well.
 *  A source that failed in the file keeps what `last` (the last good answer) had for it; missing is true when there is nothing to
 *  keep, so the list is not whole. */
export function readFile(j, last = null) {
  if (!j || !Array.isArray(j.notices) || !Array.isArray(j.sources)) throw new Error('Not a notices file');
  const made = Date.parse(j.generated); if (!Number.isFinite(made)) throw new Error('A notices file with no time');
  const items = j.notices.filter((n) => n && n.source !== 'NWS').map(readNotice);
  let checked = [], missing = false;
  SOURCES.forEach((re, i) => {
    const s = j.sources.find((x) => re.test(x.name || '')), mine = (x) => String(x.id).startsWith('fr:') === (i === 1);
    if (s && (s.ok || s.checked)) { checked.push(s.checked ? Date.parse(s.checked) : made); return; } // a failed source that says when it was last read kept its list in the file
    const had = last?.bySource?.[i];
    if (had) { items.push(...last.items.filter(mine).filter((x) => !items.some((y) => y.id === x.id))); checked.push(had); } else { missing = true; checked.push(null); }
  });
  const good = checked.filter(Boolean);
  return { items, checked: good.length ? Math.min(...good) : null, bySource: checked, missing };
}
const madeAt = (j) => Date.parse(j?.generated) || 0;
export async function fetchNotices(now = Date.now()) {
  const live = await getJSON(LIVE_URL, { timeout: 10e3, cache: 'no-cache' }).catch(() => null);
  if (live && now - madeAt(live) <= LATE_AFTER) return live;
  const copy = await getJSON(NOTICES_URL, { retries: 1, timeout: 15e3, cache: 'no-cache' }).catch((e) => { if (live) return null; throw e; });
  return madeAt(copy) > madeAt(live) ? copy : live;
}
