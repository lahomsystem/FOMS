# 화면 스크립트 손보기 (모든 스크립트 작업이 함께 쓰는 글)
먼저 같은 폴더의 common.md 를 끝까지 읽는다. 작업 이름 · 사본 · 맡은 파일은 부르는 말에 있다. 메모는 /tmp/order-<작업>-memo.md. 창이 요약되면 이 글과 메모만 다시 읽는다.

목표 한 줄: 도구가 옮겨 둔 TS 파일에 형을 달아 `npx tsc --noEmit` 와 clean_area 에서 맡은 파일이 0줄이 되게 하고, 동작은 옛 스크립트와 똑같게 둔다.

1. 사본: `git clone --shared /home/user/FOMS /tmp/order-<작업>` → `npm ci --prefer-offline`. 다시 옮기지 않는다(`move_script --write` 금지).
2. 볼 것만 받는다: `npx tsc --noEmit > /tmp/order-<작업>-tsc.txt`(다른 폴더 오류 수천 줄은 남의 몫, 맡은 파일 줄만 grep) · `python -X utf8 tools/qa/clean_area.py <스위치>` · `node tools/qa/same_script.mjs <표>`.
3. 형 달기: `any` · `@ts-ignore` · `@ts-expect-error` · `as unknown as` 로 덮지 않는다. 서버 답과 넘겨받는 값은 그 파일이 실제로 읽는 칸만 `interface` 로 적는다. 요소는 `querySelector<HTMLInputElement>(…)` 처럼 받는다. 없을 수 있는 값은 옛 코드가 이미 막던 곳은 그대로 막고, 옛 코드가 막지 않아 터지던 곳은 `!` 대신 옛 결과와 같게 되는 가장 작은 꼴을 쓴다(정말 늘 있으면 까닭을 주석 한 줄로 적고 `!`). 조용히 다르게 돌아가는 새 갈래를 만들지 않는다.
   `var` · `function` 안의 `this` 는 받는 형을 적거나 요소 변수로 바꾼다. `function () {}` 를 화살표로 바꿀 때 `this` · `arguments` 를 쓰는지 본다.
4. window 전역: 다른 파일이 내놓은 것은 `ask<T>('이름')`, 우리가 내놓는 것은 `offer('이름', 값, { forOldScripts: true })`(frontend/shell/hub.ts 머리글을 읽는다). 같은 구역 안이면 import 한다. 셸 것은 `frontend/shell/bridges/*` · `shared-scripts.ts` 의 이름을 먼저 찾는다. 단, 그 함수가 하는 일이 옛 줄과 같은지 읽고 쓴다. `ask` 는 쓸 때마다 부른다(파일을 읽을 때 한 번만 부르면 늦게 실리는 것을 놓친다). 옛 전역 이름은 하나도 빼지 않는다(부르는 곳 목록 docs/plans/areas/order-scripts-left.tsv).
   다른 구역 폴더(`frontend/<다른 스위치>/`)는 import 하지 않는다. frontend/shell/** 은 고치지 않는다. 바라는 것이 있으면 보고한다.
5. 회사 이름을 글자로 적은 곳은 고치지 말고 자리를 보고한다(화면이 `data-*` 로 넘겨 줘야 해서 총괄이 정한다). 부르는 말에 하라고 적혀 있으면 그대로 한다.
6. 파일 300줄 · 함수 50줄 · 복잡도 10 · 중첩 3 을 넘으면 하는 일대로 나눈다. 같은 코드가 걸리면 하나로 합치되 값이 다른 자리가 없는지 견준다. 주석의 날짜 · '사장님' · 설계서 번호는 빼고 까닭만 한 문장으로 남긴다. 빈 catch 는 왜 조용히 넘기는지 주석을 적는다.
7. 화면이 갈아 끼워질 때 DOMContentLoaded 가 다시 돌지 않는다. 문서에 거는 듣개는 한 번만, 화면 요소에 거는 것은 화면마다 걸려야 한다. 옛 코드가 두 번 실려도 한 번만 걸리게 막던 표시(`window.__…Bound`)는 같은 뜻으로 남긴다.
8. main.ts · main.css · entries.json 은 고치지 않는다. 넣을 줄(어느 뿌리 선택자에서, 무엇을 어떤 차례로 시작하는지, 옛 이름은 무엇인지)을 보고한다. 본보기 frontend/completion/main.ts.
9. 시험: `tests/frontend/<스위치>/<작업>.test.ts`(vitest + happy-dom). 옛 스크립트를 `?raw` 로 읽어 돌린 결과와 새 모듈의 결과를 같은 화면 글 · 같은 가짜 fetch 로 견준다: 화면 글 · 보낸 요청(주소 · 방법 · 몸 · 머리글) · 알림 글 · 전역 이름. 함수를 나누거나 문장을 바꾼 곳마다 갈래를 지나게 한다. 형만 단 함수는 시험을 따로 만들지 않아도 된다. 본보기 tests/frontend/completion/desk.test.ts 앞 60줄과 tests/frontend/support/.
10. 틀리게 바꿔 보기: 손본 함수마다 한 군데를 틀리게 고쳐 시험이 빨개지는지 보고, 바꾼 글자만 되돌린다.
11. 끝 확인: 맡은 파일 tsc 0줄 · clean_area 0줄 · same_script 의 '다름'이 손본 것뿐, '없어짐' 0 · `npx vitest run tests/frontend/<스위치>` 초록 · 옛 노드 시험이 있으면 그것도 초록 · 형을 달았다고 새로 '다름'이 된 함수도 까닭을 적는다.
12. 까닭: tools/qa/moves/order/R20-<작업>.script.by_hand.json 에 {"옛 이름": {"why": "실제로 바꾼 것 한 줄", "test": "tests/frontend/<스위치>/<작업>.test.ts"}}. 이름이 겹치면 "옛 파일길:이름". same_script 가 읽는지 종료 코드와 글로 본다.
13. 돌리지 않는다: compare_area · area_gate · in_step · npm run build(다른 폴더 오류로 아직 실패한다. 묶어 보려면 `npx vite build`).
14. 돌려줄 글은 40줄 안쪽: 바꾼 파일, 나눈 이름, main.ts 에 넣을 줄, 확인 결과 원문, 옛 결함 후보, 막힌 것.
글은 한국 사람이 평소에 하는 말로 쓴다. 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말 · 한자 글자를 쓰지 않는다. 화면에 보이는 글은 한 글자도 바꾸지 않는다.
[명령] 명령마다 앞에 `. /tmp/foms-env.sh;`. 2분 넘으면 run_in_background. `git checkout -- 파일` · `git reset --hard` · `git add -f` · 강제 푸시 · psql 로 DB 고치기 금지. 커밋 · 푸시도 하지 않는다. 한 번에 200줄 안쪽만 읽는다. 검사 도구가 거절하면 돌아가지 말고 까닭을 읽어 그 안에서 고치거나 보고한다.

## 새로 정한 것 (12-25 밤, 앞의 글보다 먼저)
- `addEventListener` 에 `signal` 을 넘기지 않는다. `removeEventListener` 로 뗀다. fetch 의 signal 은 괜찮다.
- 다른 파일이 부르는 이름에는 밑줄을 붙이지 않는다. 떼면 스크립트 표에도 새 이름을 적는다.
- 화면 시험은 진짜 시계에 기대지 않는다. 한 박자는 `tests/frontend/support/turn.ts` 의 `nextTurn()`, 몇 초는 가짜 시계. 옛 파일을 글자로 읽을 때는 `.replace(/\r\n/g, '\n')`.
- 저절로 저장하는 화면은 연결이 끊긴 채 고치고 → 다른 화면에 갔다가 → 다시 이어진 뒤 돌아와 → 새로고침해도 고친 글이 남는지 옛것과 견준다.
- 다른 스크립트에 신호를 보내거나 그 스크립트가 만든 함수를 부르면, 그 스크립트가 늦게 와도 놓치지 않는지 본다.
- 서버가 준 까닭은 `frontend/shell/api.ts` 의 `reasonText(answer.error)` 로 감싸 보여 준다(옛 화면에 보이던 글과 같은지는 확인한다).

## 화면을 갈아 끼울 때 (12-25 밤, 전체 총괄이 알려 준 것)
- 새 묶음(dist/<구역>.js)은 셸이 화면을 갈아 끼울 때마다 처음부터 다시 돈다. 모듈 맨 위에 둔 값(보내는 중 표시, 저장 줄 세우기, 받아 둔 설정, 타이머, 되돌리기 시간)은 그때마다 새로 생긴다. 옛 스크립트는 한 번만 묶는 표시(`window.__…_BOUND`, `__…Bound`)나 `data-foms-run-once` 로 싣는 까닭에 처음 값을 계속 붙드는 곳이 많다. 맡은 파일의 옛 스크립트가 그런지 먼저 본다.
- 주문 구역은 이것을 main.ts 에서 한꺼번에 푼다(총괄이 쓴다). 묶음이 처음 돌 때 화면 붙이는 함수를 hub 에 내놓고, 다시 돌면 새로 생긴 모듈은 쓰지 않고 처음 것의 함수를 불러 새 화면에 붙인다. 그래서 모듈 맨 위의 값은 옛 스크립트처럼 문서에 하나다. 파일마다 hub 로 값을 나르지 않는다.
- 그러니 맡은 파일에서는 이렇게 한다. ⑴ 파일을 불러오기만 해서는 아무 일도 하지 않게 한다. 듣기를 묶거나 화면을 읽는 줄은 모두 `start…()` 안에 둔다. ⑵ `start…()` 는 화면이 바뀔 때마다 다시 불린다. 문서 듣기는 한 번만, 화면 요소 듣기는 새 요소마다 묶이게 한다. ⑶ 옛 스크립트가 다시 실릴 때 처음 값으로 돌아가던 값(한 번만 묶는 표시 바깥의 `var x = null` 따위)은 `start…()` 에서 똑같이 되돌리고, 돌아가지 않던 값은 그대로 둔다. 어느 쪽인지 옛 파일에서 확인해 보고에 적는다.
- 문서 body 에 붙는 창 · 서랍 · 메모는 화면을 갈아 끼워도 남는다. 옛 화면에서 남았으면 새 화면에서도 남고, 단추가 눌리고, 적던 글이 있어야 한다. 그 안의 듣기는 창 자신에 묶거나 창이 닫힐 때 뗀다. 화면 뿌리에 묶어 두고 떠날 때 떼지 않는다.
- 맡은 파일의 시험은 화면 요소를 새것으로 바꾼 뒤 `start…()` 를 다시 불러 옛 스크립트를 다시 실은 것과 견준다. `vi.resetModules()` 뒤에 main.ts 를 다시 부르는 시험은 총괄이 main.ts 를 이을 때 쓴다. '저장이 끝나기 전에 다른 화면으로 갔다가 돌아와 같은 칸 고치기', '창이나 되돌리기 띠가 떠 있을 때 화면 옮기기'를 옛것과 견준다.
- 보고에 한 줄로 적는다: 무엇을 봤고, 무엇을 고쳤는지. 다른 곳이 없으면 "봤고 같다".
- 한 번만 묶거나 body 에 붙이는 옛 스크립트(작업 이름): d1 foms-order-timeline-sheet · foms-call-filter · foms-call-log / d3 erp-dashboard-attachments · core · detail-dom / e3 erp-order-shared(다섯 표시) / e4 inline-edit · erp-order-autosave · erp-order-cohort · order-detail-fragment / e5 order-items-md · erp-items-master-detail · erp-spec-calc · erp-spec-picker · erp-wdc-split / e6 erp-send-trace / e7 estimate-preview / e8 as-drift-banner · erp-as-drawing-panel · erp-channel-push-confirm · erp-item-construction-done · erp-measure-done / g3 order-change-reason / n5 wizard-attachments · wizard-send / t4 erp-stage-override / x1 mobile-detail-delete

시작 파일을 이을 때(d1w): 휴대폰 주문 상세 틀에서 startMobileAttachments · startMobileProducts · startMobileQuest, 대시보드에서 startCallLog · startCallFilter, 앱 틀에서 startTimelineSheet, 모든 화면에서 startUrgentCall 을 부른다. 뒤의 넷은 주문 상세가 아닌 화면에서도 돌아야 하니 따로 묶음을 두고 order-needs.tsv 에 갈림 줄을 적는다.
