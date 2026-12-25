# n6w (sonnet) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-n6w. 메모 /tmp/order-n6w-memo.md.
맡은 파일: frontend/order_new/draft/{client,submit,resume,device}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-n6.script.json. 까닭 R20-n6.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_new/n6w.test.ts.
- 905줄이라 조금 크다. client.ts(349줄)를 300줄 안쪽으로. 쓰다 만 주문이 사라지면 안 된다. 기기에 남기는 열쇠 이름과 값의 꼴이 같아야 한다(옛 화면이 남긴 것을 새 화면이 읽는다). node tests/support/erp_order_new_draft_node_checks.js 도 초록.
