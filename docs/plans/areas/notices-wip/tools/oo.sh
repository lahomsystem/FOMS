. /tmp/foms-env.sh; cd /home/user/FOMS
for a in ${1:-alerts notice_board alimtalk}; do for k in read write; do c=2026-12-16T14:00:00+09:00; [ $k = read ] && c=2027-01-01T00:30:00+09:00; (timeout 170 python -X utf8 tools/qa/before_after.py --old . --new . --data alerts --clock $c --urls tools/qa/urls/${a}_$k.txt --show 30 > /tmp/oo_${a}_$k.log 2>&1; echo "rc $a $k $?") & done; done; wait
for f in /tmp/oo_*.log; do echo "== $f"; grep -v "^같음" $f | cut -c1-260| tail -25; done
