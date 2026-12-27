// The Coast Guard's own words, for "Read the notice" inside a card (owner, Dec 27: "Expand in the card").
//
// The words are the Coast Guard's, in its order. Two things change: numbered lines stand apart, and whoever called the report in
// is left out. A report can hold a private person's name and phone number, and no list of names can catch every one. So in the
// lines where a reporter is named, only words the app knows (KNOWN, and the words of the notice's other lines) stay. Any other word is
// left out, even a harmless one. The original is one tap away.
export const LEFT_OUT = '[contact left out]';

const KNOWN = new Set(`A AN AND ALL ALSO AFTER AGAIN ANY ARE AREA AS AT AVAILABLE BE BEEN BEFORE BETWEEN BY CAN COULD DOES DUE DURING EACH EVERY FOR FROM HAS HAVE HER HIS
HOURS IN INTO IS IT ITS NEAR NO NON NONE NOT OF OFF ON ONE ONLY OR OUT OVER PER SINCE SOME STILL THAT THE THEIR THERE THEY THIS THREE TO TWO UNKNOWN UNTIL UP VIA WAS WERE WHEN WHILE WILL WITH WITHIN
AID AIDS ADRIFT AGROUND ANCHOR ANCHORED ANTICIPATED APPEARS APPROXIMATE APPROXIMATELY ASHORE ASSIGNED ATON BARGE BASIN BAY BEACH BEACON BEARING BELL BENT BOARD BRIDGE BROKEN BUOY BURNING CABLE CHAIN CHANNEL CHARACTERISTIC
CHARACTERISTICS CHART CHARTED COLOR CONDITION CONFIRMED CORRECTED COVE CREEK CURRENTLY DAMAGE DAMAGED DARK DAY DAYBEACON DAYMARK DAYTIME DEBRIS DESTROYED DIM DISCREPANCY DISESTABLISHED DOWN DRAGGED DRAW DRAWBRIDGE DUTY EAST EASTERN
ENTRANCE ESTABLISHED EXTINGUISHED FEET FIXED FLASHING FLATS FLOATING FOG FOUND FRONT GATE GATES GONG GREEN GROUND HAZARD HIGH HORN HUNG HARBOR INCORRECT IMPROPER INLET INOPERABLE INOPERATIVE INTERMITTENT ISLAND JUNCTION KILL KNOCKED LEANING LIFT
LIGHT LIGHTED LIGHTS LISTED LISTING LLNR LOCATED LOWER MARINERS MARKER MILE MILES MISSING MOORED MOORING MOVED NAME NAMES NARRATIVE NAUTICAL NAVIGATION NIGHT NORTH NORTHEAST NORTHERN NORTHWEST NUMBER OBSCURED OBSERVED OBSTRUCTED OBSTRUCTION OFFSTATION OPERATING
OPERATIONAL OUTER PARTIALLY PIER PIERS PILE PILING POSITION POWER PROPERLY QUICK RACON RANGE REAR RED REEF REMOVED REPAIR REPAIRED REPLACED REPORT REPORTED REPORTS RESET RIVER ROCK SECTOR SERVICE SHOAL SHOALING SHORE SHOWING SIDE SIGHTED SIGNAL SINKING SOUND SOUNDING SOUTH
SOUTHEAST SOUTHERN SOUTHWEST STATION STEADY STRUCK STRUCTURE STUCK SUBMERGED SUNK SUNKEN SWEPT TEMPORARILY TEMPORARY TILTED TIME TOPMARK TOWER TRANSITING UNDERWATER UNLIGHTED UNVERIFIED UPPER VANDALIZED VERIFIED VESSEL VESSELS VICINITY VISIBLE WASHED WATCHING WATER WATERS WEST WESTERN
ADVISED ASKED AUTHORIZE AUTHORIZED BOUY CAPTAIN CAUTION ENTER ENTERING ENTRY EXERCISE HABOR LNNR MARINER MASTER NAVAGATION PERMISSION PORT RCVD RECEIVED REMAIN REQUEST REQUESTED SAFETY SAID SECURITY STATED STATES TRANSIT URGED USE USING ZONE
WHISTLE WHITE WINTER WORKING WRECK WRONG YARDS YELLOW
CG CGC USCG CGD ANT STA SEC COAST GUARD SANDY HOOK PILOT PILOTS NEW YORK JERSEY NY NJ CT LONG BNM DTG POC NAVTEX VTS NM FT YDS EST EDT LB LT RR
JAN FEB MAR APR JUN JUL AUG SEP OCT NOV DEC JANUARY FEBRUARY MARCH APRIL JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER`.split(/\s+/));
// may stay after "reported by": offices, never people
const OFFICE = new Set('CG CGC USCG COAST GUARD ANT STA STATION SECTOR SEC NEW YORK JERSEY NY NJ LONG ISLAND SOUND SANDY HOOK PILOT PILOTS THE VTS'.split(' '));

const PHONE = /(?:\+?1[-. ])?\(?\b\d{3}\)?[-. ]{0,2}\d{3}[-. ]{0,2}\d{4}\b/, PHONES = new RegExp(PHONE, 'g'), MAIL = /\S+@\S+/g;
const PERSON = /\breport(?:ed)?\s+by\b|\bR\/S\b|\bPOC\b|\bharbou?r\s?master\b|\bcontact\b|\bcall\b|\bphone\b|\btel\b|\b(?:capt|mr|mrs|ms|dr|bm[123c]|bmcs?|mk[123c]|os[123c]|lt|ltjg|lcdr|cdr|cwo\d?|chief|petty officer)\b/i;
const BY = /\b(report(?:ed)?\s+by|R\/S)[:\s]+(.*?)(?=\s*(?:\/|\(|;|(?<!\b[A-Z]|\b(?:CAPT|MR|MRS|MS|DR|LT|ST|JR|SR))\.(?:\s|$)|\b(?:not\s+verified|unverified|verified)\b|$))/gi;
const TITLE = /\b(capt|mr|mrs|ms|dr|chief|petty officer|bm[123c]|bmcs?|mk[123c]|os[123c]|lcdr|cdr|harbou?r\s?master)\b[.:]?\s+[A-Za-z'’]+(?:\s+(?!report|sa(?:id|ys)|state|advise|call|was|is|at|on|of)[A-Za-z'’]+)?/gi;
const words = (s) => String(s || '').toUpperCase().match(/[A-Z][A-Z']*/g) || [];

/** Keeps the words in `known`; a run of others becomes one LEFT_OUT. Numbers and marks stay. */
function keepKnown(s, known) {
  return s.replace(/\[contact left out\]|[A-Za-z\u00C0-\u024F][A-Za-z\u00C0-\u024F'’]*/g, (w) => (w === LEFT_OUT || known.has(w.toUpperCase().replace(/’/g, "'")) || known.has(w.toUpperCase().replace(/['’]S$/, '')) ? w : LEFT_OUT))
    .replace(/\[contact left out\](?:[\s,.:/&-]*\[contact left out\])+/g, LEFT_OUT);
}
const NARRATIVE = /^\d+\.\s*narrative\b/i;
const risky = (line) => NARRATIVE.test(line) || PERSON.test(line) || PHONE.test(line) || line.includes('@');
/** One line with the reporter left out. */
function clean(line, known) {
  if (/^\d+\.\s?POC\b/i.test(line)) return line.replace(/(POC)\b.*/i, `$1: ${LEFT_OUT}`);
  if (!risky(line)) return line;
  const s = line.replace(MAIL, LEFT_OUT).replace(PHONES, LEFT_OUT).replace(TITLE, (m, t) => `${t} ${LEFT_OUT}`).replace(BY, (m, by, who) => (who && words(who).some((w) => !OFFICE.has(w)) ? `${by} ${LEFT_OUT}` : m));
  if (NARRATIVE.test(line)) return keepKnown(s, known);
  // elsewhere, only the eight words either side of what gave a person away
  const at = [...s.matchAll(new RegExp(`${PERSON.source}|\\[contact left out\\]`, 'gi'))];
  if (!at.length) return s;
  const cut = (i, dir) => { for (let n = 0; n < 8 && i > 0 && i < s.length; n++) { i += dir; while (i > 0 && i < s.length && s[i] !== ' ') i += dir; } return i; };
  const from = cut(at[0].index, -1), last = at.at(-1), to = cut(last.index + last[0].length, 1);
  return s.slice(0, from) + keepKnown(s.slice(from, to), known) + s.slice(to);
}
/** A notice's text as lines: its numbered items apart, reporters left out. own: names the notice is about (place, buoys). */
export function noticeLines(text, own = []) {
  const t = String(text || '').replace(/\s+/g, ' ').trim(), out = [];
  if (!t) return [];
  let from = 0, start = 0;
  for (let n = 1; ; n++) {
    const re = new RegExp(`(^|\\s)${n}\\.\\s?(?=[A-Za-z])`, 'g'); re.lastIndex = from;
    const m = re.exec(t); if (!m) break;
    const at = m.index + m[1].length; if (at > start) out.push(t.slice(start, at).trim());
    start = at; from = re.lastIndex;
  }
  out.push(t.slice(start).trim());
  const lines = out.filter(Boolean), known = new Set([...KNOWN, ...own.flatMap(words), ...lines.filter((x) => !risky(x)).flatMap(words)]);
  return lines.map((x) => clean(x, known));
}
