# e6w (sonnet) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-e6w. 메모 /tmp/order-e6w-memo.md.
맡은 파일: frontend/order_edit/fields/{date-multi,name-chips,discounts,send-trace}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-e6.script.json. 까닭 R20-e6.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/order_edit/e6w.test.ts.
- 939줄이라 조금 크다. 창이 요약되면 메모부터 읽는다. 날짜를 여럿 고르는 칸은 바깥 라이브러리(flatpickr)를 쓴다.
