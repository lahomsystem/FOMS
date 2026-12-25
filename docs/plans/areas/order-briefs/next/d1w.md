# d1w (sonnet) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-d1w. 메모 /tmp/order-d1w-memo.md.
맡은 파일: frontend/order_detail/mobile/{attachments,products,quest,call-log,call-filter,timeline,urgent-call}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-d1.script.json. 까닭 R20-d1.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_detail/d1w.test.ts.
- call-log.ts 는 300줄 안쪽으로. 옛 노드 모듈 시험이 있으면 함께 돌린다. 급한 전화 단추는 실제로 전화를 건다. 시험에서는 이동을 막고 주소만 본다.
