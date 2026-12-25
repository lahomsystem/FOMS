# d1h (sonnet) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-d1h. 메모 /tmp/order-d1h-memo.md.
맡은 것: templates/order_detail/*.html(약 680줄) · frontend/order_detail/mobile/*.css(760줄). 구역 order_detail.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_detail.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-d1.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_detail/test_same_d1h.py · 스크립트를 꺼냈으면 tests/frontend/order_detail/d1h.test.ts.
- order_detail_mobile_v2.html(487줄)을 나눈다. 휴대폰 틀에 새 화면을 넣는 문은 둘이다(틀의 몸 class 와 머리 CSS).
- 부르는 템플릿 바꾸기: order_detail_mobile_v2.html 133줄은 order_trash/order_delete_mobile_sheet.html 을, mobile_order_detail.html 6 · 24줄은 dist/order-trash.css · dist/order-trash.js 를 부른다. 저마다 {% if area_is_new('order_trash') %} 갈림 줄로 두고 옛 줄은 그대로 남긴다.
