# e4b (opus) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-e4b. 메모 /tmp/order-e4b-memo.md.
맡은 파일: frontend/order_edit/autosave/{restore,cohort,inline}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-e4.script.json. 까닭 R20-e4.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_edit/e4b.test.ts.
- e4a 를 옮긴 뒤. detail.ts 는 e4c 몫이라 건드리지 않는다.
- e4a 가 넘긴 것: restore.ts 의 showIndicator 형은 (text: string, ms?: number) 다. kept.ts · save.ts 에 남은 형 오류 두 줄이 이것으로 없어진다. restore.ts 가 window 로 부르는 erpFillOrderForm 같은 이름은 shared/ 에서 바로 불러온다. 이어쓰기 · 버리기는 autosave/resume.ts, 기다리는 작업본은 waiting.ts, 시작은 start.ts 에 있다. 견주는 도우미는 tests/frontend/order_edit/e4a-both.ts 다.
