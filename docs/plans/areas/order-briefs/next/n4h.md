# n4h (opus) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-n4h. 메모 /tmp/order-n4h-memo.md.
맡은 것: templates/order_new/wizard/*.html(460줄) · frontend/order_new/wizard/foms-wizard.css(912줄) · draft/foms-draft-resume.css. 구역 order_new.
템플릿 · CSS 표 tools/qa/moves/order/R20-look-order_new.json(나눈 조각은 이 표에 옛 파일의 줄 범위로 나눠 적는다) · 스크립트 표  · R20-n4.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/order_new/test_same_n4h.py · 스크립트를 꺼냈으면 tests/frontend/order_new/n4h.test.ts.
- CSS 는 500줄 안쪽으로 나누고, 도구가 걸리는 '같은 코드'를 합친다. wizard_shell.html 안의 script 도 꺼낸다.

더할 일: templates/order_new/wizard/step1_basic.html 7줄의 보기 글(placeholder "예: …")에 든 사람 이름을 '예: 홍길동'으로 바꾼다. 화면에 보이는 글이 그만큼 달라지니 by_hand 에 "보기 글의 사람 이름을 지어낸 이름으로 바꿨다"고 적고 보고한다(원래 이름은 적지 않는다).
