# 쓰기: runshards.sh <꼬리표> <moved 값 또는 빈 글>
cd /home/user/FOMS; . /tmp/foms-env.sh
for s in aa ab ac ad; do ( if [ -n "$2" ]; then FOMS_MOVED_IN_PLACE=$2 timeout 1500 python -m pytest -p tests.support.moved_in_place $(cat /tmp/shard_$s) -q -x --maxfail=400 -p no:cacheprovider >/tmp/res_$1_$s.log 2>&1; else timeout 1500 python -m pytest $(cat /tmp/shard_$s) -q -p no:cacheprovider >/tmp/res_$1_$s.log 2>&1; fi; echo "$s rc=$?" >>/tmp/res_$1_$s.log ) & done; wait
for s in aa ab ac ad; do tail -3 /tmp/res_$1_$s.log; done
