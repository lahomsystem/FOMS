# n4a (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-n4a. 메모 /tmp/order-n4a-memo.md.
맡은 파일: frontend/order_new/wizard/{collect,merge,fill,check,summary,amounts}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-n4.script.json. 까닭 R20-n4.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_new/n4a.test.ts.
- 보내는 문서의 칸과 차례가 옛것과 JSON 글자까지 같아야 한다. 함께 쓸 형은 types.ts 에 둔다.
