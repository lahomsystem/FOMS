# R20-m1 메모
지시 글: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md , m1.md (같은 폴더). 사본 /tmp/order-m1. 끝나면 SubagentHandback 으로 보고.
- [총괄 지시] R20-e8 새 자리는 frontend/order_edit/panels/ (parts/ 는 .gitignore 18줄 때문에 안 됨). 표 · import · order-scripts-left.tsv 모두 panels. 끝낼 때 `git status --short` 와 `git check-ignore -v <새 파일>` 로 무시되는 것 없는지 확인(lib/ build/ dist/ var/ 도 무시, frontend 아래 lib/ 만 예외).
- 도구 읽음: 다른 표의 새 자리는 모른다 → e3 은 통합 표 R20-e3.script.json 한 장으로 옮기고 확인, e3a/b/c 는 작업별 몫 표.
- 감싼 함수가 return 뒤에 셈하는 값은 도구가 증명 못 함(까닭 있는 다름).
- 형: /opt/node-tools/node_modules/typescript (TS5, 언어 서비스 inferFromUsage) 가 로컬에 있다. 단위 뽑기: scratchpad/m1/units.mjs
- [방법] scratchpad/m1/gen.mjs + conf.mjs: 줄 범위로 표를 만들고 move_script 로 옮긴 뒤, 나머지 최상위 줄을 `start…()` 함수로 옛 글 그대로 뽑아 붙인다. 앞에서 return 하고 셈하는 IIFE(wizard-same-customer, draft-device, erp-construction-only, erp-same-customer-notice, order-change-history, change-reason-stats)는 몸통째 start 함수로 옮긴다(whole). 그 다음 type.mjs 로 형 달기 → main.ts/entries.json.
- [총괄 알림] 커밋 · 푸시는 하지 않는다(푸시는 총괄 몫). `git checkout -- 파일`, `git reset --hard`, `git add -f`, 강제 푸시, psql 로 DB 고치기는 쓰지 않는다. 되돌릴 때는 `git restore <파일>`.
- [진행] q3 는 gen.mjs 로 옮김(형 달기 남음).

## 진행 (창 요약 뒤)
- 15개 작업(q3 t4 g3 n3~n6 e4~e8 d1 x1 d3)은 gen.mjs --write 로 옮김. 형 오류 2,955줄 남음.
- 남음: d3 폴더 안 import 잇기 · e3 · 형 달기(type.mjs) · main.ts/entries.json · tsv · 확인 · 보고(SubagentHandback)

## 쓰는 법 (스크래치 /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/m1)
1. gen.mjs: `node /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/m1/gen.mjs <작업>` 은 conf.mjs 를 보고 표를 쓰고 --dry 만 돌린다. `--write` 는 새 파일을 처음부터 다시 쓰니 형을 달거나 손본 뒤에는 돌리지 않는다. 특히 d3 · e4 는 이미 손봤다.
2. conf.mjs: 작업마다 옛 파일의 줄 범위(parts)와 새 파일을 적는다. move=자리 바꿈, skip=start 함수에 남김, whole=줄 범위를 함수째 옮김, keepAll=감싼 몸통을 통째로 start 함수에 담음. e3 은 아직 없다. 줄 나눔 초안은 요약에만 있으니 보고를 본다.
3. link.mjs: `node /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/m1/link.mjs <작업>` 은 같은 표의 다른 파일에 있는 이름을 보여 주고, `--write` 는 import · export 를 붙인다. '못 찾은 이름'이 줄지 않을 때까지 두 번 돌린다. '값넣음!' 이 뜨면 상태 변수를 한 파일로 모아야 한다.
4. d3glob.py: d3 · e4 의 전역 이름을 window 로 부르고 내놓게 고친 한 번짜리. 다시 돌리면 겹쳐 붙으니 돌리지 않는다.
5. type.mjs 는 쓰지 않았다(없다). 형은 손으로 달거나 새로 써야 한다. 어디가 틀렸는지는 tsc.txt, 표마다 견준 결과는 t/<작업>.same 에 있다.

## 끝난 것 · 다음 것
- 끝남: 15개 작업 옮기기, d3 폴더 안 import 와 전역 내놓기, e4 detail.ts 전역 내놓기, 표 15개 없어짐 0.
- 다음: e3(시작 안 함) · 형 달기 · 다른 작업의 전역 확인 · main.ts/entries.json · order-scripts-left.tsv · 옮긴 주석의 날짜 다듬기 · check/build/test.

## e3 (erp-order-shared.js) 나눔 초안 — 옛 파일 줄
- e3a: 1~340 시각 · 값 · 결제 표시 / 341~697 이름 · 주소 · 시공자 · 발주사 / 698~990 단계 · 초안과 주문 번호 / 990~1127 잔금 방법 / 1128~1350 상태 · 금액 글 / 1351~1592 금액 칸 · 합계 / 1594~1800 품목 줄 / 1802~2175 erpNewItemRow
- e3b: 2177~2358 시각 · 긴급 / 2359~2613 불러오기 · 폼 채우기 / 2614~2850 erpCollectStructured / 2856~2995 저장 앞뒤 / 3001~3326 AS 접수 / 3327~3580 erpSaveStructuredOnce / 3584~4418 DOMContentLoaded
- e3c: 4423~4700 첨부 권한 / 4703~5036 품목 첨부 / 5037~5262 불러오기 · 크게 보기 / 5264~5730 올리기 · 지우기 / 5734~6019 변환 글 / 6023~6236 실측 일정 / 6242~6340 설정 읽기 / 6342~6786 fomsMountErpOrderSurface
- 한 파일에 둘 상태: ORDER_ID(39) · ERP_ORDER_ENABLED(41) 과 erpSetOrderId(841) · setErpOrderEnabled(6250) · syncErpOrderGlobalsFromDom(6265); __erpAttachments(4423) 와 erpLoadAttachments(5037); _paymentTogglePending(1448) 과 erpTogglePayment; _erpSaveStructuredInFlight 와 erpSaveStructured.
- ORDER_ID · ERP_ORDER_ENABLED 는 다른 스크립트가 전역으로 읽으니 window 에 getter/setter 로 내놓는다. 6265 의 선언 없는 USE_DIRECT_UPLOAD 대입은 새 코드에서 오류가 나니 window.USE_DIRECT_UPLOAD 로 쓴다.
- `var X = window.X || function` 꼴(약 60개)은 묶음이 다시 돌 때 앞 번 함수를 집는다. 앞 번 것을 지우고 시작하는 파일이 필요하다.
- 전역 이름과 부르는 파일: 스크래치 m1/globals.json · globals.txt
- [m1b] conf.mjs 에 e3 추가, gen.mjs e3 --write 함(frontend/order_edit/shared/). 다시 돌리지 않는다. 다음: link 두 번 -> same_script -> tsv. 지시 글 briefs/m1b.md
- [m1b 끝] e3 옮기기 · import 잇기 · 전역 내놓기(shared/global-names.ts) · ORDER_ID getter/setter(order-id.ts) · order-scripts-left.tsv(109줄) 끝. gen.mjs · split.mjs 는 다시 돌리지 않는다. 다른 표 이름 잇기 cross.mjs, tsv 다시 만들기 left.mjs(인자=스크래치 m1 폴더), 묶어서 돌려 보기 smoke.mjs.
- 다음: 형 달기 · 긴 함수 셋(mount · as-receive-form · new-item-row) · 다시 돌 때 앞 번 함수를 집는 `window.X ||` · 주석의 날짜 27줄 · main.ts/entries.json.
