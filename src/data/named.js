// What a Coast Guard notice is about and the place it names, for the title of its card (owner, Dec 30: a list of notices must be
// quick to scan). Read from the notice's own words by general rules, never by a list of notices or places: a notice that does not say
// one thing clearly gives nothing here, and its card keeps the general title ("Safety zone, Hudson River").
//
// The words of a notice can hold a person's name. So a place is shown only when it follows "in the vicinity of" or "near", is
// at most four words long, holds a word that places have (PLACE), and holds none that people, vessels or orders have (NOT_PLACE).
const SMALL = /^(of|the|and|at|de)$/i, WAY = /^(?:north|south|east|west)(?:east|west)?(?:ern)?(?: of)?(?: the)? /i;
const PLACE = /\b(park|piers?|islands?|point|beach|bridge|cove|basin|marina|terminal|landing|light|statue|harbor|creek|channel|inlet|bay|reef|flats|battery|yard|field|stadium|hook|neck|docks?|slip|tunnel|airport|street|rocks?|plaza|village)\b/i;
const NOT_PLACE = /^(vessels?|captain|capt|contact|call|mr|mrs|ms|tug|barge|position|and|or|from|until|is|are|will|be|by|this|that|your|area)$/i;
const SPELL = { chelsa: 'Chelsea', laguardia: 'LaGuardia' }; // capitals and a misprint in the notices' own spelling
const cap = (w, i) => { const k = w.toLowerCase(); return SPELL[k] || (i && SMALL.test(w) ? k : k.charAt(0).toUpperCase() + k.slice(1)); };

/** The one place a notice names, or null when it names none, two, or something that does not read as a place. */
export function namedPlace(text) {
  const seen = new Map();
  for (const m of String(text || '').replace(/\s+/g, ' ').matchAll(/\b(?:in (?:the )?vicinity of|ivo(?: of)?|near) ([^.,;:()\d]+(?:\d{1,3}[a-z]?\b)?)/gi)) {
    const words = [];
    for (const w of m[1].trim().replace(/^the /i, '').replace(WAY, '').split(' ')) {
      if (/^(in|on|near|within|with|will|and|is|at)$/i.test(w)) break;
      if (!/^[A-Za-z][A-Za-z'’-]*$/.test(w) && !(/^pier$/i.test(words.at(-1)) && /^\d{1,3}[a-z]?$/i.test(w))) break;
      words.push(w);
    }
    if (!words.length || words.length > 4 || words.some((w) => NOT_PLACE.test(w)) || !PLACE.test(words.join(' '))) return null;
    const name = words.map(cap).join(' '); seen.set(name.toLowerCase(), name);
  }
  return seen.size === 1 ? [...seen.values()][0] : null;
}

const EVENTS = [[/\bpaddle ?board/i, 'Paddleboard event'], [/\bswim (?:event|race)|swimmers will/i, 'Swim event'], [/filming event/i, 'Filming'], [/gathering of (?:approximately \d+ )?vessels/i, 'Gathering of vessels'],
  [/live fire|gunnery/i, 'Live fire exercise'], [/right whale/i, 'Right whale slow zone'],
  [/\bre-?enactment/i, 'Reenactment'], [/firework/i, 'Fireworks'], [/\bregatta\b/i, 'Regatta'], [/\bdrone (?:display|disply|show|light show)/i, 'Drone display']];
/** What a notice of no other kind is about, in plain words, or null. */
export const eventName = (text) => (EVENTS.find(([re]) => re.test(text)) || [])[1] || null;
/** What a zone is for: only when the notice says it, and says only one thing. */
export function zoneFor(text) {
  const f = /firework/i.test(text), d = /\bdrone (?:display|disply|show|light show)/i.test(text);
  return f === d ? null : f ? 'Fireworks' : 'Drone display';
}
/** The size of the zone is measured from the shore, not from a point on the water. */
export const fromShore = (text) => /radius from the shoreline/i.test(text);
/** A route in the notice's own words, "Glen Island Boat Ramp to Orchard Beach", or null. Both ends must read as places, by the rule above, or be a numbered street. */
const END = '(?:(?:the|a) )?(?:barge near )?([A-Za-z0-9][A-Za-z0-9\'’ -]{4,48}?)', STREET = /^\d{1,3}(?:st|nd|rd|th) street$/i;
export function routeOf(text) {
  const t = String(text || '').replace(/\s+/g, ' '), found = [...t.matchAll(new RegExp(`\\bfrom ${END}(?: in [A-Za-z ,]{2,24}?)?(?: to |(?:,? (?:then|and))? (?:proceeds?|continues?) (?:[^.;:]{0,70}? )?to )${END}(?=[.,;]| in | then | and | where |$)`, 'gi'))];
  if (found.length !== 1) return null;
  const ends = found[0].slice(1, 3).map((x) => x.trim().split(' '));
  if (!ends.every((w) => STREET.test(w.join(' ')) || (w.length <= 6 && w.every((x) => /^[A-Za-z][A-Za-z'’-]*$/.test(x)) && !w.some((x) => NOT_PLACE.test(x)) && (PLACE.test(w.join(' ')) || /\b(?:ramp|lighthouse)\b/i.test(w.join(' ')))))) return null;
  return ends.map((w) => w.map(cap).join(' ')).join(' to ');
}
