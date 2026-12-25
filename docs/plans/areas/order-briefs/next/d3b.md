# d3b (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-d3b. 메모 /tmp/order-d3b-memo.md.
맡은 파일: frontend/order_detail/panel/{detail,drawing}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-d3.script.json. 까닭 R20-d3.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_detail/d3b.test.ts.
- d3a 를 옮긴 뒤. detail.ts(535줄)를 300줄 안쪽으로 나눈다.
- d3a 가 넘긴 것: detail.ts 가 attachmentsCache · attachmentsCacheAt 에 바로 담는 두 줄은 attachment-list.ts 의 attachmentsCacheInUse() · attachmentsCacheAtInUse() 로 바꾼다. 형은 panel/types.ts 를 쓴다. 시작 차례는 startDashboardCore → startDashboardGateway → startDashboardAttachments → 도면 · 퀘스트 · 상세다.
