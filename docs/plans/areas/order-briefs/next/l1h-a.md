# l1h-a (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-l1h-a. 메모 /tmp/order-l1h-a-memo.md.
맡은 것: templates/order_list/index.html 1~608줄의 style(601줄) · frontend/order_list/page/{list-page,foms-as-cycle-badge}.css. 구역 order_list.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_list.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-l1.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_list/test_same_l1h_a.py · 스크립트를 꺼냈으면 tests/frontend/order_list/l1h-a.test.ts.
- list-page.css 가 그 style 의 사본인지 먼저 견준다. `!important` 가 일흔 줄이다. 무엇을 이기려던 것인지 자리별로 묶어서 본다. 템플릿에서는 style 덩이만 뺀다(나머지는 l1h-b).
