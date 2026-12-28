# be.sh 파일 장면,장면 [덧붙일 인자]
. /tmp/foms-env.sh; cd ${D:-/home/user/FOMS}
python -X utf8 tools/qa/same_actions.py $1 --old . --new . --data alerts --clock 2026-12-16T14:00:00+09:00 --only "$2" --dump /tmp/be_${TAG:-oo}/$1 ${@:3} > /tmp/be_${TAG:-oo}_$1_${2%%,*}.log 2>&1; echo "rc $1 $2 $?"
