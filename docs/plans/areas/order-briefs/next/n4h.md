# n4h (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-n4h. 메모 /tmp/order-n4h-memo.md.
맡은 것: templates/order_new/wizard/*.html(460줄) · frontend/order_new/wizard/foms-wizard.css(912줄) · draft/foms-draft-resume.css. 구역 order_new.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_new.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-n4.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_new/test_same_n4h.py · 스크립트를 꺼냈으면 tests/frontend/order_new/n4h.test.ts.
- CSS 는 500줄 안쪽으로 나누고, 도구가 걸리는 '같은 코드'를 합친다. wizard_shell.html 안의 script 도 꺼낸다.

더할 일: templates/order_new/wizard/step1_basic.html 7줄의 보기 글(placeholder "예: …")에 든 사람 이름을 '예: 홍길동'으로 바꾼다. 화면에 보이는 글이 그만큼 달라지니 by_hand 에 "보기 글의 사람 이름을 지어낸 이름으로 바꿨다"고 적고 보고한다(원래 이름은 적지 않는다).

싣는 줄(시작 파일은 이미 있다): wizard_shell.html 에서 draft.js · draft-device.js · wizard-attachments.js · wizard-enrich.js · wizard.js · wizard-send.js · wizard-same-customer.js 일곱 줄을 빼고, 남은 옛 스크립트(우편번호 · spec-width-eval 까지) 뒤에 `<script src="{{ asset_url('dist/order-new.js') }}" defer></script>` 한 줄을 넣는다. product-item.js 줄은 그 자리에서 `dist/order-new-product-rows.js` 로 바꾼다. haptic · voice-input · sync · offline-queue · photo-capture · attachment-preview-zoom · erp-attachment-preview-open 은 다른 구역 것이라 그대로 둔다. 화면 안 `<script>` 에서 꺼낸 것이 있으면 `frontend/order_new/main.ts` 를 고치지 말고 시작 함수 이름과 부를 자리를 보고한다.
회사 값: `frontend/order_new/wizard/summary.ts:38` 과 step3_schedule.html 65줄의 회사 이름 글자를 화면이 `data-*` 로 넘긴 회사 값(`factory2_label`, docs/guides/AREA_BASE_NAMES.md)으로 바꾼다. 우리 회사 값일 때 화면 글이 옛것과 똑같아야 한다.
