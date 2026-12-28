#!/bin/bash
# 묶음 하나를 둘씩 돌린다. 줄 = 이름|환경값|명령
one() {
  IFS='|' read -r name env words <<< "$1"
  env $env $words > "../out/$name.txt" 2>&1
  code=$?
  echo "$name 종료 $code · $(tail -1 "../out/$name.txt" | cut -c1-150)"
  [ $code -eq 0 ] || echo "$name" >> ../out/_red.txt
}
export -f one
export PYTHONUTF8=1
touch ../out/_red.txt
tr '\n' '\0' < "../$1" | xargs -0 -P 2 -I{} bash -c 'one "$1"' _ {}
echo "빨강 $(wc -l < ../out/_red.txt)"
[ -s ../out/_red.txt ] && exit 1
exit 0
