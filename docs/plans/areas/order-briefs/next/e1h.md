# e1h (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-e1h. 메모 /tmp/order-e1h-memo.md.
맡은 것: templates/order_edit/{edit_order_body,order_detail_split_panel,foms_order_detail_fragment,erp_order_js}.html · frontend/order_edit/page/*.css. 구역 order_edit.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_edit.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-e1.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_edit/test_same_e1h.py · 스크립트를 꺼냈으면 tests/frontend/order_edit/e1h.test.ts.
- erp_order_js.html 이 옛 스크립트 마흔한 개를 싣는다. 새 묶음 하나로 바꾸는 줄은 보고만 한다(e3-8 뒤에 총괄이 넣는다).

싣는 줄(시작 파일은 이미 있다. 이번에 바로 넣는다): erp_order_js.html 과 edit_order_body.html 에서 아래 옛 스크립트를 빼고, 남은 옛 스크립트가 모두 실린 뒤(맨 끝, column-resizer 뒤)에 `<script src="{{ asset_url('dist/order-edit.js') }}" defer></script>` 한 줄을 넣는다.
빼는 것: erp-order-cohort · erp-channel-push-confirm · erp-send-trace · erp-discount-items · erp-name-chips · as-receive-draft · erp-date-multi · erp-order-as-rounds · erp-order-shared · erp-same-customer-notice · erp-as-drawing-panel · erp-construction-only · erp-measure-done · erp-item-construction-done · erp-items-master-detail · erp-order-autosave · erp-wdc-split · erp-spec-picker · erp-spec-calc · inline-edit · estimate-preview · estimate-table-columns.
바꾸는 것: product-item → `{% if area_is_new('order_new') %}dist/order-new-product-rows.js{% else %}옛 줄{% endif %}` · order-change-reason → `order_changes` 스위치면 dist/order-changes-reason.js · order-change-history → `order_changes` 면 dist/order-changes.js · erp-stage-override → `order_stage` 면 dist/order-stage.js · foms-admin-override → `order_stage` 면 dist/order-stage-admin-ask.js. 갈림 줄의 else 는 옛 줄 그대로 둔다.
나머지(알림톡 · 공유 · 도면 · AS · 네이버 · 까닭 시트 · sync · offline-queue · column-resizer)는 다른 구역 것이라 그대로 둔다. 화면 안 `<script>` 의 값(결제 그림 주소 · 품목 고르기 켜기 · 내 역할)은 `#erp-order-config` 의 data-* 로 넘기고, 읽어서 옛 이름으로 내놓는 작은 시작 함수를 frontend/order_edit/shared/ 에 만들어 보고한다(main.ts 의 맨 앞에서 총괄이 부른다). 뺀 옛 스크립트를 다른 옛 스크립트가 실릴 때 바로 부르는 곳이 없는지 확인해 보고한다.
as_drift_banner.html 의 as-drift-banner.js 줄은 e8c 가 dist/order-edit-as-drift.js 로 바꾼다.
