# e4a (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-e4a. 메모 /tmp/order-e4a-memo.md.
맡은 파일: frontend/order_edit/autosave/{kept,collect,save}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-e4.script.json. 까닭 R20-e4.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_edit/e4a.test.ts.
- 저절로 저장이다. save.ts(550줄)를 300줄 안쪽으로 나눈다. 보내는 때(기다리는 시간 · 떠날 때 · 다시 해 보기)와 If-Match 가 같아야 한다. 가짜 시계로 견준다.
