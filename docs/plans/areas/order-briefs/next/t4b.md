# t4b (opus, t4a 를 옮긴 뒤) — 단계 바꾸기 창: 보내기와 단추 잇기
공통: ../common.md · ../web.md. 사본 /tmp/order-t4b. 메모 /tmp/order-t4b-memo.md.
맡은 파일(570줄): frontend/order_stage/override/{move,wire}.ts. 표 R20-t4.script.json. 시험 tests/frontend/order_stage/t4b.test.ts. 까닭은 R20-t4.script.by_hand.json 에 더한다.
- 옛 submitOverride(182줄) · openModal · wireUi 를 나눈다. move.ts 는 300줄 안쪽으로. 형은 t4a 가 만든 것을 쓴다.
- 보내는 요청의 몸 · 머리글(If-Match) · 다시 물어보는 차례(품목 끝내기 확인 → 도면 경고 → 관리자 까닭 → 판 번호 다름)가 옛것과 같아야 한다. 갈래마다 시험으로 견준다.
- move.ts:218 과 wire.ts:240 의 전역 이름은 그대로 내놓는다(부르는 곳 `git grep`).
- t4a 가 알려 온 것: 형은 override/types.ts(OrderPage · BlockedOrder · StageData · StageAnswer · OpenOptions · RetryRequest · RetryResult). _pending 의 형과 __erpLastStructuredData 는 없으니 더한다. MY_ROLE · __erpLastMutationVersion 은 여러 스크립트가 window 에 바로 고쳐 쓰니 ask 가 아니라 window 에서 읽는다. rules.ts 의 canOverride 는 매니저도 되고 admin-ask.ts 의 것은 관리자만 된다. move.ts 와 wire.ts 는 서로 import 하니 나눌 때 푼다. window.FomsAdminOverride 가 없을 때 옛것이 타는 길이 있다. 결과가 같을 때만 retry 를 바로 부른다. main.ts 에 넣을 줄은 startAdminOverride(); startStageOverride();
- move.ts 의 밑줄 이름 가운데 wire.ts 가 부르는 것은 밑줄을 떼고 표에 " as 새이름" 으로 적는다.
- 단계 바꾸기 창과 까닭 창이 body 에 남는지, _pending 이 화면을 갈아 끼운 뒤에도 이어지는지 web.md 의 '화면을 갈아 끼울 때'대로 견준다.
