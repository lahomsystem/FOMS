# e5b (sonnet) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-e5b. 메모 /tmp/order-e5b-memo.md.
맡은 파일: frontend/order_edit/items/{catalog,options,calc,view,wdc-split}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-e5.script.json. 까닭 R20-e5.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_edit/e5b.test.ts.
- 금액 계산이다. 옵션 · 할인 · 빈 값 · 글자로 된 숫자를 모두 넣어 옛 답과 견준다.
