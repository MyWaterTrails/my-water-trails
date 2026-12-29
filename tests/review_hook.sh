# tests only: adds a look-only list of every arrow (NOAA's position, where it is drawn) to a copy of the app, and builds that copy
# NEAR: the same look with another distance in the rule that leaves out stations close to each other
if [ -n "$NEAR" ]; then sed -i "s/nm(k, s) < 0.55/nm(k, s) < $NEAR/" src/data/noaa.js; grep -c "< $NEAR" src/data/noaa.js; fi
cat >> src/ui/map.js <<'J'
globalThis.__arrows = () => [...['cur', 'model'].flatMap((k) => [...markers[k]].map(([id, m]) => { const e = m.getElement(), l = m.getLngLat(); return { k, id, name: (e.getAttribute('aria-label') || '').split(':')[0], orig: m._orig, at: [l.lng, l.lat], full: m._full, small: m._small, compact: e.classList.contains('compact'), off: e.classList.contains('off'), wait: e.classList.contains('wait'), still: e.classList.contains('still'), dir: +(e.querySelector('.arw') || { dataset: {} }).dataset.dir, tier: +e.dataset.tier, wz: +e.dataset.wz, vis: getComputedStyle(e).visibility !== 'hidden' }; }))];
J
npm install --no-audit --no-fund >/dev/null 2>&1; node tools/build.mjs
