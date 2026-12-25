# e7h (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-e7h. 메모 /tmp/order-e7h-memo.md.
맡은 것: templates/order_edit/estimate/estimate_pane.html(823줄). 구역 order_edit.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_edit.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-e7.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_edit/test_same_e7h.py · 스크립트를 꺼냈으면 tests/frontend/order_edit/e7h.test.ts.
- 회사 이름 · 전화 · 계좌 같은 값 열 곳은 current_company() 에 있는 이름으로 읽고, 없는 값은 고치지 말고 자리와 뜻만 보고한다(값 글자는 보고에 적지 않는다).
