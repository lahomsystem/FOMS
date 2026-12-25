# e4c (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-e4c. 메모 /tmp/order-e4c-memo.md.
맡은 파일: frontend/order_edit/autosave/detail.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-e4.script.json. 까닭 R20-e4.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_edit/e4c.test.ts.
- e4a 를 옮긴 뒤. detail.ts(367줄)를 나눈다.
- 옛 파일은 static/js/orders/order-detail-fragment.js 다. 주문 상세 창(frontend/order_detail/panel/detail.ts)이 hub 로 patchOrderDetailAttachments · parseAttachmentsPayload · buildMainAttachThumbsHtml · resolveOrderRoleAssignees · buildOrderRoleAssigneesHtml · registerOrderDetailDrawingViewerGroups 를 찾아 쓴다. 이름과 인자를 그대로 내놓는다.
