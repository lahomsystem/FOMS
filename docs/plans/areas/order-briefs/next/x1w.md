# x1w (sonnet) — 휴지통 화면 스크립트와 템플릿
공통: ../common.md · ../web.md. 사본 /tmp/order-x1w. 메모 /tmp/order-x1w-memo.md.
맡은 파일: frontend/order_trash/page/{delete-reason,mobile-delete}.ts(323줄) · templates/order_trash/{trash,order_delete_mobile_sheet}.html 과 trash.html 안의 스크립트 44줄 · 스타일 31줄(새 frontend/order_trash/page/{trash-page.ts,trash.css} 로 꺼낸다).
표: R20-x1.script.json(스크립트 줄을 더한다. 템플릿 안 스크립트는 `templates/orders/trash.html#1:이름` 꼴, 쓰는 법 docs/plans/areas/tool-templates.md 46~65줄 · 92줄부터) · R20-x1.json.
- 템플릿의 인라인 style= · on…= 도 클래스와 스크립트로 옮긴다. 새 클래스 이름은 `otrash-` 로 시작한다. 보이는 모양은 한 점도 달라지지 않아야 한다.
- 전화번호 · 담당자 같은 값이 스크립트에 찍히던 자리는 `data-*` 로 넘긴다.
- 시험 tests/frontend/order_trash/x1.test.ts. 서버 쪽 파일(foms/areas/order_trash)은 남의 몫이다.
