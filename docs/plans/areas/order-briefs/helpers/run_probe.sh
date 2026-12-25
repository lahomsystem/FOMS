# run_probe.sh <목록 이름...>: 셋씩 나란히
S=/tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad
. /tmp/foms-env.sh; cd /tmp/order-p1
one(){ python $S/p1_probe.py order_$1.txt -w $2 > /tmp/p1-$1.log 2>&1; echo "$1 rc=$?"; }
export -f one; export S
printf '%s\n' "$@" | xargs -P 2 -I{} bash -c 'one {}'
