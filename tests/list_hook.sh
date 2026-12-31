cat >> src/ui/expanded.js <<'J'
globalThis.__shown = () => { const p = loc(), s = primaryStation(p), t = nearestTide(p); return { cur: s ? [s.id, s.bin ?? null, s.name] : null, tide: t ? [t.s.id, t.s.name] : null }; };
J
npm install --no-audit --no-fund >/dev/null 2>&1; node tools/build.mjs; [ -f tests/list_no_gaps_test.py ] || true
