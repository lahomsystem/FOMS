# ss.sh "<구역들>" [덧붙일 인자] : 화면 옛 대 옛(NEW= 가 있으면 켠 새 코드)
. /tmp/foms-env.sh; cd ${D:-/home/user/FOMS}
for a in $1; do for z in ${SZ:-pc tablet phone}; do python -X utf8 tools/qa/same_styles.py --old . --new . --data alerts --urls ${U:-tools/qa/urls/${a}_screens.txt} --sizes $z ${@:2} > /tmp/ss_${a}_$z.log 2>&1; echo "rc $a $z $?"; done; done
