지시 글: /home/user/FOMS/docs/plans/areas/order-briefs/{hand-html.md,next/e1h.md}. 사본 /tmp/order-e1h
창 요약 1회. 조사 끝, 손보기 시작
창 요약 2회. 결정: fragment-loader 는 src 를 문서마다 한 번만 돌림 → 신호 · 한쪽 폼 지우기는 셸 신호를 듣고 이어감. split 에 embedded CSS 가 새지 않게 뿌리 클래스 order-sheet-page. 다음: edit_order_body 나누기
- 세 번째 요약 뒤: 인라인 셋(폼 한쪽 지우기 · split 신호 둘)은 noqa 까닭 달고 남긴다. 지금: edit_order_body 를 조각으로 나누는 중
지금: 템플릿 · CSS · 표 끝. 다음 = TS 둘(shared/page-values.ts, page/blueprint-tab.ts), 스크립트 표, 시험 둘, 화면 견주기
찾은 것: 단계 옮기기 스크립트가 실리자마자 MY_ROLE 을 읽는다(없으면 [단계] 단추를 숨김). 그래서 그 줄을 order-edit.js 뒤로 옮긴다
임시: main.css · main.ts 에 줄을 넣어 확인 중. 끝나면 git restore frontend/order_edit/main.css frontend/order_edit/main.ts
main.css · main.ts 는 되돌렸다(고치면 안 되는 파일). 확인은 /tmp/order-e1h-tmp/try 사본에서만. 보고에 잠깐 고쳤다 되돌린 것을 적는다.
스크립트 표는 못 만듦: 값만 적은 스크립트라 도구가 받을 이름이 없다(지웠다). by_hand 는 적음. 다음 = 시험 둘 → try 사본에서 묶음 · 화면 견주기
시험 test_same_e1h.py 씀, 도는 중
e1h.test.ts 씀, 도는 중
시험 · tsc · clean · moved_same 통과(12-27). 다음 = try 사본 묶음 · 화면 견주기 → 틀리게 바꿔 보기 한 번 → 보고
사본 둘: /tmp/order-e1h-tmp/base(옛) /tmp/order-e1h-tmp/try(새 줄 넣음), same_styles.py 로 견줌
same_styles 한 번 돌림: look.txt. 규칙 글만 다르고 요소는 거의 0
