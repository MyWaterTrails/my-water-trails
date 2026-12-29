git fetch -q --depth 1 origin import/app; git worktree add -q ../base FETCH_HEAD
for d in . ../base; do (cd $d; npm install --no-audit --no-fund >/dev/null 2>&1; sed -i 's/^let queue = \[\], active = 0;/let queue = [], active = 0; window.__pump = () => ({ active, queue: queue.length });/' src/ui/map.js; grep -c __pump src/ui/map.js; node tools/build.mjs); done
