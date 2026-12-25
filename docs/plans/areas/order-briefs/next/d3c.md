# d3c (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-d3c. 메모 /tmp/order-d3c-memo.md.
맡은 파일: frontend/order_detail/panel/{start,quest,entry}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-d3.script.json. 까닭 R20-d3.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_detail/d3c.test.ts.
- d3b 를 옮긴 뒤. start.ts(431줄)를 300줄 안쪽으로 나눈다. 같은 코드로 걸리는 quest.ts 를 본다. 화면이 갈아 끼워질 때 다시 걸리는 것과 한 번만 걸리는 것을 옛것과 같게 둔다.
- d3b 가 넘긴 것: loadOrderDetail · safeJsonFetch(detail.ts)를 옛 이름으로 내놓는 것은 start.ts 몫이다. startDashboardDrawing()(panel/drawing.ts)은 startDashboardAttachments() 다음에 부른다. 없으면 멈추는 도우미는 panel/needed.ts 에 있다.
