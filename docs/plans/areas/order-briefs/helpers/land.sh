#!/bin/bash
# 적고 커밋한다(푸시는 따로): land.sh "<커밋 제목>" "<진행 글 한 줄>" "<지금 하는 것>" "<다음에 할 것>"
. /tmp/foms-env.sh; cd /home/user/FOMS; S=$(dirname "$0")
python $S/doc_line.py progress "$2"; python $S/now.py "$3" "$4"
for i in 1 2; do python -X utf8 tools/qa/in_step.py seen order --area "주문" > /tmp/seen.txt 2>&1; done; tail -1 /tmp/seen.txt
bash $S/commit.sh "$1"
