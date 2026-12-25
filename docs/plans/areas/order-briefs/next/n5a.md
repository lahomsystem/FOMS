# n5a (sonnet) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-n5a. 메모 /tmp/order-n5a-memo.md.
맡은 파일: frontend/order_new/send/{trace,server,sheet,send}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-n5.script.json. 까닭 R20-n5.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_new/n5a.test.ts.
- 고객에게 나가는 글을 보내는 창이다. 보내는 요청의 주소 · 몸 · 차례 · 두 번 눌렀을 때를 옛것과 견준다.
