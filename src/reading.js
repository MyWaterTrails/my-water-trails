// Area readings for the inspected location at time T. Each value carries how it was produced (Actual, Predicted,
// Forecast) and what it covers (Point, Area), per the Map Flow source-label rules.
import { S, loc, pred, tidePred, stationFor, nearestTide, wxFor, wxGone, goneToday, noPredictions, dayStart } from './store.js';
import { currentAt, tideAt, nextEvent } from './data/noaa.js';
import { modelArea, modelAt } from './data/model.js';
import { valueAt } from './data/nws.js';
import { isDay } from './data/sun.js';
import { nm, fmtDist, floorHour, HOUR } from './util.js';

export function currentReading(T, p = loc()) {
  const near = stationFor(p), st = near && near.s, pr = st && pred(st);
  const c = st && pr ? currentAt(st, pr, T) : null;
  const d = near ? near.d : null;
  const m = S.model ? modelArea(S.model, p, T, 0.4) : null;
  const stationLine = st && { kind: 'station', st, d, label: `Predicted · Point · NOAA ${st.name} (${st.id})${d > 0.05 ? ', ' + fmtDist(d) : ''}`, eventOnly: st.type === 'S' };
  const modelLine = m && { kind: 'model', label: `Forecast · Area · NOAA harbor model, ${m.cells} cells within 0.4 nmi`, m };
  // Best value rule: the nearest, most certain source for the time. A station prediction within 0.6 nmi wins;
  // otherwise the harbor model area average; otherwise a farther station.
  let primary = null;
  // a tapped harbor model arrow shows that arrow's own value, so the sheet matches the map (paddler testing, Dec 18)
  const mi = p.model && S.model ? +String(p.model).slice(1) : NaN, mv = Number.isFinite(mi) ? modelAt(S.model, mi, T) : null;
  if (mv) primary = { kt: mv.kt, type: null, dir: mv.dir, estimated: true, src: { kind: 'model', label: 'Forecast · Point · NOAA harbor model' } };
  else if (c && (p.kind === 'station' || d <= 0.6)) primary = { ...c, src: stationLine };
  else if (m && m.kt >= 0.05) primary = { kt: m.kt, type: null, dir: m.dir, estimated: true, src: modelLine }; // the model is an estimate: identified in details
  else if (c) primary = { ...c, src: stationLine };
  const failed = !primary && (st ? !pr && goneToday(st) && !noPredictions(st.id) : S.currentIndexFailed || !!S.modelErr); // for the notice: a request failed, and nothing stands in
  const loading = st ? !pr && !goneToday(st) : !S.cst && !S.currentIndexFailed; // before NOAA's list of stations is here, nothing says there is no prediction
  return { failed, primary, station: st, stationLine, model: m, modelLine, loading, nextSlack: pr ? nextEvent(pr, T, 'slack') : null, pred: pr };
}

export function tideReading(T, p = loc()) {
  const n = nearestTide(p);
  if (!n) return { loading: !S.tst && !S.tideIndexFailed, failed: S.tideIndexFailed };
  const tp = tidePred(n.s.id), v = tp ? tideAt(tp, T) : null;
  const gone = !!S.missed['t' + n.s.id + '|' + dayStart()];
  return { v, station: n.s, d: n.d, pred: tp, failed: !v && gone, loading: !tp && !gone, label: `Predicted · Point · NOAA ${n.s.name} (${n.s.id})${n.d > 0.05 ? ', ' + fmtDist(n.d) : ''} · MLLW` };
}

export function wxReading(T, p = loc()) {
  const w = wxFor(p);
  if (!w) { const failed = wxGone(p); return { failed, loading: !failed }; }
  const h = floorHour(T), g = w.g;
  const text = (w.text || []).filter((x) => x.t <= h).pop() || null;
  return {
    t: h, label: `Forecast · Area · NWS grid ${g.cell}`,
    wind: valueAt(g.wind, h), gust: valueAt(g.gust, h), dir: valueAt(g.dir, h), temp: valueAt(g.temp, h), pop: valueAt(g.pop, h), qpf: valueAt(g.qpf, h),
    vis: valueAt(g.vis, h), sky: valueAt(g.sky, h), text: text && text.t > h - 2 * HOUR ? text.text : null, day: isDay(T, p.lat, p.lon), w,
  };
}

