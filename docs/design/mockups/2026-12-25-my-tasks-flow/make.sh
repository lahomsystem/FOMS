set -e
S=C:/Users/USER/AppData/Local/Temp/claude/s/089983142585/scratchpad; P=$S/proto
rm -rf $P/frontend; cp -r C:/tmp/foms-s-my-tasks-flow/frontend $P/; python -X utf8 $P/edit.py
MYTASK_OUT=$P/dist node C:/tmp/foms-s-my-tasks-flow/node_modules/vite/bin/vite.js build --config $P/vite.mjs 2>&1 | grep -iE "error|built"
cd $P; python -X utf8 data.py >/dev/null; python -X utf8 mk.py | grep KB
