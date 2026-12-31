/** Coast Guard notices for a person to look at (owner, Dec 30: "how do you create a system for future notices"). The app never guesses: a card
 *  says when a part of a notice is not clear. This lists those notices, so the rule that reads them is improved, never the one card.
 *
 *    node tools/notice_review.mjs                       the notices first seen in the past 7 days (--days 30 for more, --json for a page)
 *    node tools/notice_review.mjs --compare ../old-app  every past notice, read by this folder's rules and by another copy of the app:
 *                                                       which cards change. Run it before any change to the rules is merged.
 *
 *  Past notices come from the data repository (branch notices-past, one year, without anyone's name, phone or email); --file reads a copy. */
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
registerHooks({ load(url, ctx, next) { if (!url.endsWith('.json')) return next(url, ctx); return { format: 'module', shortCircuit: true, source: `export default ${readFileSync(new URL(url), 'utf8')}` }; } });

const URL_PAST = 'https://raw.githubusercontent.com/MyWaterTrails/my-water-trails-data/notices-past/past-notices.json', DAY = 24 * 3600e3;
/** Federal Register rules a person has read in full, and what each lets human-powered vessels do. A new rule is listed until it is here. */
export const RULES_READ = {
  'fr:2026-09145': 'Pier 66: has an exception, on its card', 'fr:2024-28295': 'no exception', 'fr:2026-08733': 'no exception', 'fr:2026-13568': 'no exception', 'fr:2026-23567': 'no exception',
};

/** Why a notice needs a person, in plain words: [] when its card says everything. n is the notice, o the facts the app read from it. */
export function reasons(n, o) {
  const r = [];
  if (n.left_out) r.push('Its words may hold a name or a contact detail, so they were left out here. Read the original.');
  if (o.unread) r.push('The card can\'t say what changed.');
  if ((n.checks || []).includes('position_not_at_place')) r.push('Its printed position is far from the place it names.');
  else if (!o.sure && !o.route) r.push('The app can\'t tell exactly where it is.');
  if (!o.sureTime) r.push('The hours could not be read.');
  if (o.rule && !RULES_READ[o.id]) r.push('New federal rule. Read it in full for an exception for paddlers.');
  return r;
}
/** The review list: notices first seen on or after `since` (a day) whose card leaves something out, newest first. */
export function review(past, since, { readNotice, noticeNow }) {
  return past.notices.filter((n) => n.first_seen >= since).map((n) => {
    const o = readNotice(n), at = noticeNow(o, Date.parse(n.issued) || Date.parse(n.first_seen));
    return { number: n.number || n.id, seen: n.first_seen, sector: n.area, title: at.title || o.title, line: at.brief || '', why: reasons(n, o), words: String(n.text || '').slice(0, 400), url: o.url };
  }).filter((x) => x.why.length).sort((a, b) => (a.seen < b.seen ? 1 : a.seen > b.seen ? -1 : 0));
}
/** Which cards two versions of the rules read differently: [{number, was, now}]. */
export function compare(past, was, now) {
  const card = (v, n) => { const o = v.readNotice(n), at = v.noticeNow(o, (Date.parse(n.issued) || 0) + 300e3), p = o.pts?.[0]; return [at.title || o.title, at.level, (at.when || []).join(' / '), at.sum, p ? p.map((x) => x.toFixed(2)).join(' ') : o.outside ? 'outside the harbor' : 'no position', o.sure ? '' : 'position not known'].filter(Boolean).join(' | '); };
  return past.notices.map((n) => ({ number: n.number || n.id, was: card(was, n), now: card(now, n) })).filter((x) => x.was !== x.now);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const arg = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };
  const past = arg('--file') ? JSON.parse(readFileSync(arg('--file'), 'utf8')) : await fetch(URL_PAST).then((r) => { if (!r.ok) throw new Error(`The past notices could not be read (${r.status}).`); return r.json(); });
  const here = await import('../src/data/uscg.js');
  if (arg('--compare')) {
    const list = compare(past, await import(pathToFileURL(resolve(arg('--compare'), 'src/data/uscg.js')).href), here);
    list.forEach((x) => console.log(`${x.number}\n  was ${x.was}\n  now ${x.now}`)); console.log(`${list.length} of ${past.notices.length} past notices change.`);
  } else {
    const since = new Date(Date.now() - (Number(arg('--days')) || 7) * DAY).toISOString().slice(0, 10), list = review(past, since, here), all = past.notices.filter((n) => n.first_seen >= since).length;
    const late = Date.now() - Date.parse(past.kept) > 3 * DAY ? `The past notices were last kept on ${past.kept}, so newer ones are missing.` : null;
    if (process.argv.includes('--json')) console.log(JSON.stringify({ since, new: all, review: list, late }, null, 1));
    else { if (late) console.log(late); console.log(`${list.length} of ${all} new notices since ${since} need a person.`); list.forEach((x) => console.log(`\n${x.number}, ${x.sector}, ${x.seen}\n  ${x.title}${x.line ? ` · ${x.line}` : ''}\n  ${x.why.join(' ')}\n  "${x.words}"\n  ${x.url || ''}`)); }
  }
}
