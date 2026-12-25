# n3h (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-n3h. 메모 /tmp/order-n3h-memo.md.
맡은 것: templates/order_new/add_order.html(841줄: 몸 380 · script 셋 416 · style 하나) · frontend/order_new/add/foms-product-item.css. 구역 order_new.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_new.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-n3.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_new/test_same_n3h.py · 스크립트를 꺼냈으면 tests/frontend/order_new/n3h.test.ts.
- 스크립트가 부르는 것이 e3 의 새 묶음에 있으면 다른 구역이라 import 하지 못한다. `ask` 로 찾는다. e3-8 과 n3w 를 옮긴 뒤.

싣는 줄(시작 파일은 이미 있다): 383줄의 erp_order_js.html 은 e1h 가 새것으로 바꾼다. 여기서는 부르는 이름만 `order_edit/erp_order_js.html` 로 바꾸지 말고 그대로 둔다(보고만). 화면 안 `<script>` 셋에서 꺼낸 코드는 시작 파일 `frontend/order_new/add-main.ts` 로 묶고 entries.json 의 screens 에 `"order-new-add": "add-main.ts"` 한 줄을 더한다. 회사 이름 글자(110줄 둘레)는 회사 값(`current_company()`)으로 바꾼다.
