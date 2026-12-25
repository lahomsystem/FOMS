# t4b (opus, t4a 를 옮긴 뒤) — 단계 바꾸기 창: 보내기와 단추 잇기
공통: ../common.md · ../web.md. 사본 /tmp/order-t4b. 메모 /tmp/order-t4b-memo.md.
맡은 파일(570줄): frontend/order_stage/override/{move,wire}.ts. 표 R20-t4.script.json. 시험 tests/frontend/order_stage/t4b.test.ts. 까닭은 R20-t4.script.by_hand.json 에 더한다.
- 옛 submitOverride(182줄) · openModal · wireUi 를 나눈다. move.ts 는 300줄 안쪽으로. 형은 t4a 가 만든 것을 쓴다.
- 보내는 요청의 몸 · 머리글(If-Match) · 다시 물어보는 차례(품목 끝내기 확인 → 도면 경고 → 관리자 까닭 → 판 번호 다름)가 옛것과 같아야 한다. 갈래마다 시험으로 견준다.
- move.ts:218 과 wire.ts:240 의 전역 이름은 그대로 내놓는다(부르는 곳 `git grep`).
