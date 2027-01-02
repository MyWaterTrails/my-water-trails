// Today's wind, measured then forecast, for the Wind chart and its header. One rule (Jan 1, 2027): a measured hour shows only what was
// measured. What the station leaves out stays out, and the forecast never fills it in under the word Measured:
//   calm: NWS reports 2 knots or less as 0, and NOAA's stations give 0. It has no direction, so no arrow.
//   variable: NWS gives a light wind that swings 60 degrees or more a speed and no direction. No arrow either.
//   no gust: an airport reports one only when there is one (10 knots or more between peaks and lulls), so the gust line has a gap there.
// (NWS: ASOS User's Guide, 3.2.2.) Speeds are in mph here; the screens convert them.
import { HOUR, card, deg3, hourLabel } from './util.js';
import { valueAt } from './data/nws.js';
const KTM = 1.150779;
const num = (v) => (Number.isFinite(v) ? v : null);
const atLeast = (gu, w) => (gu == null ? null : Math.max(gu, w)); // a gust is never below the wind

/** g: the NWS forecast grid. rows: the station's hours, in knots. d0: midnight. Every hour up to the last reading: measured where the station
 *  reported one, and otherwise the whole hour from the forecast. Returns the hour the forecast starts, and the hours before it. */
export function windSplit(g, hrs, rows, d0, now = Date.now()) {
  const fF = hrs.find((t) => valueAt(g.wind, t) != null) ?? Infinity, raw = (rows || []).filter((o) => o.t >= d0 && o.t <= now);
  if (!raw.length) return { cut: fF, obs: [] };
  const cut = Math.max(fF === Infinity ? 0 : fF, raw[raw.length - 1].t + HOUR), by = new Map(raw.map((o) => [o.t, o])), obs = [];
  for (let t = d0; t < cut; t += HOUR) {
    const o = by.get(t); if (!o) { const f = forecastHour(g, t); if (f) obs.push(f); continue; }
    const w = o.kt * KTM; obs.push({ t, w, gu: atLeast(o.gust == null ? null : o.gust * KTM, w), dir: num(o.dir), measured: true });
  }
  return { cut, obs };
}
function forecastHour(g, t) {
  const w = valueAt(g.wind, t); if (w == null) return null;
  return { t, w, gu: atLeast(valueAt(g.gust, t), w), dir: num(valueAt(g.dir, t)), measured: false };
}
/** The wind of the hour that t is in, or null where there is none. */
export function windHour(sp, g, t) { const h = Math.floor(t / HOUR) * HOUR; return h < sp.cut ? sp.obs.find((o) => o.t === h) || null : forecastHour(g, h); }

/** Whether an hour has a gust to show: one above that hour's wind, as both read on screen. x: {v, gu, dir, measured}, in the unit on screen. */
const gusty = (x) => x.gu != null && Math.round(x.gu) > Math.round(x.v);
/** The gusts line of the day's title. It is never empty (owner, Jan 1, 2027), and it agrees with the dashed line: the strongest gust of any hour that has
 *  one, also when a windier hour had none, and its hour, so that "3 to 7 kt, gusts up to 5 kt at 11 PM" doesn't read as a mistake. The strongest is the
 *  one that reads highest on screen, and the first of them where several read the same. Without a gust: none reported on a day with measured hours, else
 *  none forecast. A forecast that leaves gusts out is unavailable, so missing never reads as none. hours: in order, each with its time t. */
export function dayGusts(hours, unit) {
  const top = hours.filter(gusty).reduce((a, x) => (a && Math.round(a.gu) >= Math.round(x.gu) ? a : x), null);
  if (top) return `Gusts up to ${Math.round(top.gu)} ${unit} at ${hourLabel(top.t)}`;
  return hours.some((x) => !x.measured && x.gu == null) ? 'Gusts unavailable' : hours.some((x) => x.measured) ? 'No gusts reported' : 'No gusts forecast';
}
/** The words for one hour. big and sub: the title while the chart is touched; say: for a screen reader. NWS's station pages write it the same way: a gust
 *  only when there is one, and Calm. */
export function windWords(x, unit) {
  const v = Math.round(x.v), calm = v === 0, gust = gusty(x) ? Math.round(x.gu) : null, dir = calm ? null : x.dir;
  const first = gust != null ? `Gusts ${gust} ${unit}` : calm ? 'Calm' : x.gu == null && !x.measured ? 'Gusts unavailable' : '';
  const from = dir != null ? ` ${card(dir)} ${deg3(dir)}` : ''; // a known direction always has its degrees (owner, Dec 30 and Jan 1)
  return { big: v, unit: `${unit}${from}`, dir, sub: [first, x.measured ? 'Measured' : 'Forecast'].filter(Boolean).join(' · '),
    say: `${calm ? 'Calm' : `${v} ${unit}`}${from}${gust != null ? ` G${gust} ${unit}` : ''}` };
}

/** A curve through the points that never overshoots them (monotone cubic), as a function of time. */
function curve(P) {
  const n = P.length, d = [], m = [];
  for (let i = 0; i < n - 1; i++) d.push((P[i + 1].v - P[i].v) / ((P[i + 1].t - P[i].t) || 1));
  m[0] = d[0] ?? 0; m[n - 1] = d[n - 2] ?? 0;
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) { if (d[i] === 0) { m[i] = m[i + 1] = 0; continue; } const a = m[i] / d[i], b = m[i + 1] / d[i], h = a * a + b * b; if (h > 9) { const k = 3 / Math.sqrt(h); m[i] = k * a * d[i]; m[i + 1] = k * b * d[i]; } }
  return (t) => {
    if (t <= P[0].t) return P[0].v; if (t >= P[n - 1].t) return P[n - 1].v;
    const i = P.findIndex((p) => p.t > t) - 1, h = P[i + 1].t - P[i].t, s = (t - P[i].t) / h, r = 1 - s;
    return r * r * (1 + 2 * s) * P[i].v + s * s * (3 - 2 * s) * P[i + 1].v + h * s * r * (r * m[i] - s * m[i + 1]);
  };
}
/** The chart's lines: the wind, and the gusts in as many pieces as there are hours without one between them. One point for each measured hour, and
 *  one for each run of equal forecast hours, so the line has no steps (decision, Dec 17). Measured hours run straight into the forecast, which is
 *  reached within its first hour. Gusts are drawn no lower than the wind: each line is smoothed over its own runs, so the two could cross (Jan 1). */
export function windLines(sp, g, hrs, d0, d1) {
  const HALF = HOUR / 2, fh = hrs.filter((t) => t >= sp.cut).map((t) => forecastHour(g, t)).filter(Boolean), last = sp.obs[sp.obs.length - 1];
  const ahead = (key, joined) => {
    const real = fh.filter((x) => x[key] != null), out = []; if (!real.length) return out;
    for (let i = 0; i < real.length;) { let j = i; while (j + 1 < real.length && real[j + 1][key] === real[i][key]) j++; out.push({ t: (real[i].t + real[j].t) / 2, v: real[i][key] }); i = j + 1; }
    const from = real[0].t + (joined ? HALF : 0), end = real[real.length - 1];
    return [...(out[0].t > from ? [{ t: from, v: out[0].v }] : []), ...out, { t: Math.min(d1, end.t + HOUR), v: end[key] }];
  };
  const join = (key, runs) => {
    const joined = !!last && last[key] != null, next = ahead(key, joined), lines = runs.map((r) => [{ t: Math.max(d0, r[0].t), v: r[0][key] }, ...r.map((o) => ({ t: o.t + HALF, v: o[key] }))]);
    lines.forEach((l, i) => { if (joined && next.length && i === lines.length - 1) l.push(...next); else l.push({ t: l[l.length - 1].t + HALF, v: l[l.length - 1].v }); });
    return joined || !next.length ? lines : [...lines, next];
  };
  const runs = []; for (const o of sp.obs) { if (o.gu == null) continue; const r = runs[runs.length - 1]; if (r && r[r.length - 1].t === o.t - HOUR) r.push(o); else runs.push([o]); }
  const wind = join('w', sp.obs.length ? [sp.obs] : [])[0] || [], windAt = wind.length ? curve(wind) : () => null, STEP = HOUR / 6;
  const fine = (P, f) => { const ts = new Set(P.map((p) => p.t)); for (let t = Math.ceil(P[0].t / STEP) * STEP; t < P[P.length - 1].t; t += STEP) ts.add(t); return [...ts].sort((a, b) => a - b).map((t) => ({ t, v: f(t) })); };
  return { at: windAt, wind: wind.length ? fine(wind, windAt) : [], gusts: join('gu', runs).map((P) => { const f = curve(P); return fine(P, (t) => Math.max(f(t), windAt(t) ?? 0)); }) };
}
