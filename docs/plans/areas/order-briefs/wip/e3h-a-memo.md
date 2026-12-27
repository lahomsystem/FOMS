# e3h-a 메모
지시: docs/plans/areas/order-briefs/hand-html.md · next/e3h-a.md. 사본 /tmp/order-e3h-a. 옛 파일 templates/orders/partials/erp_order_tab.html
회사 값: factory2_label=라홈시스템, cs_team_short=라홈팀(CS). erpTogglePayment 는 frontend/order_edit/shared/payment-toggle.ts
e3h-a: 조각 나누기 됨 (split.py 로 다시 만들 수 있음)
e3h-a: CSS·payment-buttons.ts·켜는 TS 셋 됨. 다음 by_hand·시험
e3h-a: pytest 둘 통과, main.ts/main.css 에 잠깐 줄 넣음(끝에 git restore). vitest 91 실패 원인 보는 중: 시험이 새 템플릿을 ?raw 로 읽음
e3h-a: vitest·tsc 됨. 다음 화면 견주기(/edit/31 /add)
e3h-a: 사본 base/try 를 /tmp/order-e3h-a-tmp 에 만들어 same_styles 도는 중(look.txt). 다음=틀리게 바꾸기 → restore → 보고
e3h-a: 틀리게 바꾸기 10/10 잡음. same_styles 는 크로미움이 죽어서 look.py(#erp-order 만 잼)로 견줌
e3h-a: main.ts·main.css 되돌림. look2.txt 기다리는 중, 뒤에 보고만 남음
