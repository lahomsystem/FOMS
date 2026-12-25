#!/bin/bash
# 덩이 하나를 옮겨 담은 뒤 확인: check.sh order_trash [order_stage ...]
. /tmp/foms-env.sh; cd /home/user/FOMS
T=""; for a in "$@"; do T="$T tests/areas/$a"; done
python -m pytest -q -n 2 $T tests/domains/test_new_areas.py > /tmp/check-t.txt 2>&1 &
for a in "$@"; do (python -X utf8 tools/qa/moved_same.py $a --kind py 2>&1 | grep -E '^\[모자람|^표' ; python -X utf8 tools/qa/clean_area.py $a 2>&1 | grep -aE '^foms/' | cut -c1-150 | head -12) & done
(ruff check foms/areas tests/areas tests/support | tail -3) & (python -c "import app; print('APP_OK')" 2>&1 | grep -E 'APP_OK|Error') &
wait
grep -aE "^FAILED|^ERROR tests|[0-9]+ passed|[0-9]+ failed" /tmp/check-t.txt | cut -c1-200 | head
