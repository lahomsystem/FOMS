# R20-m1 둘째 몫: e3 옮기기(도구로만)
먼저 같은 폴더의 `common.md`, 그다음 `/tmp/order-m1-memo.md` 의 '쓰는 법' · 'e3 나눔 초안'을 읽는다. 사본은 `/tmp/order-m1`.

## 이번 몫(이것만)
1. `scratchpad/m1/conf.mjs` 에 e3 을 더해 옛 `erp-order-shared.js`(6,786줄)를 도구로 새 파일에 나눠 옮긴다. 통합 표 `tools/qa/moves/order/R20-e3.script.json` 한 장. 새 파일은 300줄을 넘지 않게 하고, 자리와 이름은 `docs/plans/areas/order-tasks.json` 의 R20-e3a · e3b · e3c `new_files` 를 따른다(`parts/` 라고 적혀 있으면 `panels/`).
2. `link.mjs` 로 e3 안 import 를 잇는다. e4 · e5 · e7 · e8 이 부르는 e3 이름 11개도 잇는다. e4 · d3 에는 `gen.mjs --write` · `d3glob.py` 를 다시 돌리지 않는다.
3. `node tools/qa/same_script.mjs tools/qa/moves/order/R20-e3.script.json` 없어짐 0. '다름'은 이름과 까닭을 한 줄씩.
4. 전역으로 내놓아야 하는 이름(다른 스크립트나 onclick 이 부르는 것)을 `docs/plans/areas/order-scripts-left.tsv` 에 적는다(칸: 이름 · 새 파일 · 부르는 파일). 15개 작업 것도 `m1/globals.txt` 로 함께 적는다.

형 달기 · main.ts · entries.json · 긴 함수 나누기는 하지 않는다. 옛 파일은 통째로 읽지 않는다. 줄 범위의 경계만 본다. 함수가 300줄을 넘으면 그 파일만 넘긴 채 두고 이름을 보고한다.

## 돌려줄 것
새 파일과 줄 수, same_script 끝줄 원문, 다름 목록, 다음 사람이 알아야 할 것.
