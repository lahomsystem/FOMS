# 쓰기: on.sh "<구역들>" [덧붙일 인자]
. /tmp/foms-env.sh; cd /home/user/FOMS; t=${TAG:-on}
for a in $1; do for k in read write; do c=2026-12-16T14:00:00+09:00; [ $k = read ] && c=2027-01-01T00:30:00+09:00; (timeout 170 python -X utf8 tools/qa/before_after.py --old . --new . --new-env FOMS_NEW_AREAS=$a --new-env FOMS_NEW_AREAS_PARTIAL=1 --must-run foms/areas/$a --data alerts --clock $c --urls tools/qa/urls/${a}_$k.txt --show 30 $2 > /tmp/${t}_${a}_$k.log 2>&1; echo "rc $a $k $?") & done; done; wait
for a in $1; do for k in read write; do echo "== $a $k"; grep -v "^같음" /tmp/${t}_${a}_$k.log | cut -c1-240| tail -${N:-30}; done; done
