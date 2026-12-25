# d3a (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-d3a. 메모 /tmp/order-d3a-memo.md.
맡은 파일: frontend/order_detail/panel/{core,grid-resize,attachment-list,gateway,attachments,drawing-targets}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-d3.script.json. 까닭 R20-d3.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_detail/d3a.test.ts.
- 여덟 구역 화면이 부르는 전역 이름을 하나도 빼지 않는다. detail · start · drawing · quest · entry 는 d3b · d3c 몫이다. 함께 쓸 형은 types.ts 에 둔다.
