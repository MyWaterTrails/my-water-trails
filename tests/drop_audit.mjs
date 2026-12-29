// Every NOAA current station in the app's area: which ones the half-mile rule leaves out, and NOAA's Slack and Max times for all of them.
import { writeFileSync } from 'node:fs';
const J = async (u) => { for (let k = 0; k < 5; k++) { try { const r = await fetch(u); if (r.ok) return await r.json(); } catch (e) {} await new Promise((r) => setTimeout(r, 1500 * (k + 1))); } return null; };
const BOX = { s: 40.45, n: 41.05, w: -74.3, e: -72.9 }, nm = (a, b) => { const R = 3440.065, r = Math.PI / 180, dp = (b.lat - a.lat) * r, dl = (b.lon - a.lon) * r, h = Math.sin(dp / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dl / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); };
const j = await J('https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=currentpredictions'), byId = {}, order = [];
for (const x of j.stations) {
  const s = { id: String(x.id), name: x.name, lat: +x.lat, lon: +x.lng, bin: x.currbin ?? null, depth: x.depth != null ? +x.depth : null, type: x.type }; if (!(s.lat > BOX.s && s.lat < BOX.n && s.lon > BOX.w && s.lon < BOX.e)) continue;
  const o = byId[s.id]; if (!o || (s.depth != null && (o.depth == null || s.depth < o.depth))) byId[s.id] = s;
}
const all = Object.values(byId).sort((a, b) => (a.type === 'H' ? 0 : 1) - (b.type === 'H' ? 0 : 1)), d = [];
for (const s of all) { const k = d.find((k) => nm(k, s) < 0.55); if (k) { s.kept = k.id; s.near = d.filter((q) => nm(q, s) < 0.55).map((q) => q.id + ' ' + nm(q, s).toFixed(2)); } else d.push(s); }
console.log('STATIONS', all.length, 'kept', d.length);
let next = 0; const pause = (n) => new Promise((r) => setTimeout(r, n));
await Promise.all([0, 1, 2, 3].map(async () => { while (next < all.length) { const s = all[next++], q = `https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=currents_predictions&station=${s.id}${s.bin != null ? '&bin=' + s.bin : ''}&begin_date=20270104&range=336&interval=MAX_SLACK&units=english&time_zone=gmt&format=json`; const r = await J(q); s.cp = r?.current_predictions?.cp || []; } }));
for (const s of all) { const { cp, ...m } = s; console.log('S|' + JSON.stringify(m)); await pause(25); console.log('E|' + s.id + '|' + (cp[0]?.meanFloodDir ?? '') + '|' + (cp[0]?.meanEbbDir ?? '') + '|' + cp.map((e) => { const t = Math.round((Date.parse(e.Time.replace(' ', 'T') + 'Z') - Date.UTC(2027, 0, 4)) / 60000); return t + String(e.Type)[0] + Math.round(Math.abs(e.Velocity_Major) * 100); }).join(',')); await pause(25); }
