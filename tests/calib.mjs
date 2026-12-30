// tests only: how closely do NOAA's own replies agree with each other, station by station? Usage: node calib.mjs <part>/<parts>
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const N = await import(process.cwd() + '/src/data/noaa.js'), DAY = 864e5, H = 36e5, [part, parts] = process.argv[2].split('/').map(Number);
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), tryIt = async (f) => { for (let i = 0; i < 5; i++) { try { return await f(); } catch (e) { if (/not available/.test(e.message)) return e.message; await wait(4000 * (i + 1)); } } return 'no answer'; };
const day0 = Date.parse(new Date(Date.now() - 5 * H).toISOString().slice(0, 10) + 'T05:00:00Z'), cs = (await tryIt(N.currentStations)).filter((s) => s.type === 'H'), ts = await tryIt(N.tideStations);
const jobs = [...cs.map((s) => ({ c: s })), ...ts.map((s) => ({ t: s }))].flatMap((j) => [0, 3, 12, 45].map((d) => ({ ...j, d }))).filter((_, i) => i % parts === part);
console.log(cs.length, 'main current stations', ts.length, 'tide stations', jobs.length, 'questions');
const near = (ser, t) => ser.reduce((m, e) => (Math.abs(e.t - t) < Math.abs(m.t - t) ? e : m), ser[0]);
async function one({ c, t, d }) {
  const from = day0 + d * DAY, id = (c || t).id;
  const [ser, ev] = await Promise.all([tryIt(() => (c ? N.currentSeries(c, from) : N.tideSeries(id, from))), tryIt(() => (c ? N.currentEvents(c, from - DAY, 96) : N.tideHilo(id, from - DAY, 96)))]);
  if (!Array.isArray(ser) || !Array.isArray(ev) || !ser.length) return console.log('NONE', c ? 'C' : 'T', id, d, String(ser).slice(0, 60), String(ev).slice(0, 40));
  const pk = ev.filter((e) => (c ? e.ty !== 'slack' && Math.abs(e.v) >= 0.3 : true) && e.t > ser[0].t && e.t < ser.at(-1).t), diff = pk.map((e) => { const x = Math.abs(near(ser, e.t).v - e.v); return c ? x / Math.max(0.15, Math.abs(e.v) * 0.25) : x / 0.35; });
  let own = ''; if (c) { let n = 0, g = 0; for (const e of ser) { if (e.sp == null || Math.abs(e.v) < 0.3) continue; const m = e.v > 0 ? e.fd : e.ed; n++; if (e.sp >= Math.abs(e.v) - 0.15 && Math.cos(((e.dir - m) * Math.PI) / 180) > 0) g++; } own = n ? (g / n).toFixed(3) : 'weak'; }
  const w = Math.max(0, ...diff), f = c ? N.mainStation : null; let res = 'ok'; try { const r = c ? await N.mainStation(c, from, [], [ev], ser) : await N.tidePair(id, from, ev, ser); res = r.changed || r.dropped ? 'CHANGED' : 'ok'; } catch (e) { res = 'REFUSED'; }
  console.log('ROW', c ? 'C' : 'T', id, d, 'peaks', pk.length, 'worst', w.toFixed(2), 'own', own || '-', res, (c || t).name.slice(0, 34));
}
let i = 0; await Promise.all(Array.from({ length: 4 }, async () => { while (i < jobs.length) await one(jobs[i++]); })); console.log('DONE');
