# e3h-a (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-e3h-a. 메모 /tmp/order-e3h-a-memo.md.
맡은 것: templates/order_edit/erp_order_tab.html(828줄). 구역 order_edit.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_edit.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-e3.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_edit/test_same_e3h_a.py · 스크립트를 꺼냈으면 tests/frontend/order_edit/e3h-a.test.ts.
- 자리별 조각으로 나눈다. 새 주문 등록 화면도 이 조각을 끼운다(order_new 는 다른 구역이니 order_rules/shared 로 옮길지 보고한다). PC 글자와 단추를 줄이지 않는다.

견적서의 사업자 정보(대표자 · 등록번호 · 소재지 · 전화)는 손님에게 나가는 글이라 바꾸지 않는다. 회사 값으로 읽는 자리가 바탕에 생겼는지(docs/guides/AREA_BASE_NAMES.md) 보고, 없으면 그대로 두고 보고한다.
