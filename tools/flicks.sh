git fetch -q --depth 1 origin b9f8bef109908de38c85503c012ff2dbd2439b8d && git worktree add -q ../base FETCH_HEAD; mkdir -p ../base/tests/out
for i in 1 2 3; do (cd ../base && python -u $CHART/tools/flick.py today 15); python -u $CHART/tools/flick.py new 15; done
