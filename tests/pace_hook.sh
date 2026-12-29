git fetch -q --depth 1 origin import/app; git worktree add -q ../base FETCH_HEAD
for d in . ../base; do (cd $d; npm install --no-audit --no-fund >/dev/null 2>&1; sed -i 's/minify: true/minify: false/' tools/build.mjs; node tools/build.mjs); done
