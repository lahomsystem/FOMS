# R20-p1 둘째 몫: 옛 대 옛이 도는 표 만들기
먼저 같은 폴더의 `common.md` 를 읽고, 그다음 `/tmp/order-p1-memo.md` 의 맨 아래 '끝난 것 · 다음 것'을 읽는다. 사본은 `/tmp/order-p1`(node_modules · build 있음). 앞 사람이 준비물과 주소 목록 19개를 만들어 두었다. 다시 만들지 않는다.

## 이번 몫(이것만)
1. `tools/qa/profiles/order_quest.py` 를 쓴다. 쓰는 법은 `tools/qa/area_profiles.py` 맨 위 설명만 읽고, 본보기는 `tools/qa/profiles/completion.py` 에서 필요한 줄만 본다.
2. 스크래치패드의 `old_old.py order_quest api` 를 돌려 옛 코드 둘을 맞세운다. 모두 같음 · 빈 장면 0 이 될 때까지 고친다. 도구가 틀렸으면 `old_old.py` 를 고치고, `tools/qa/` 의 도구는 고치지 않는다.
3. 같은 꼴로 `order_changes` · `order_detail` · `order_trash` · `order_field` 의 표를 쓰고 덩이마다 같은 확인을 한다.
4. 앞 사람이 적은 빈틈 (1) 제안 승인이 다 409 인 것 — 준비물에 AI 직원 수준을 심는다. (3) `/api/orders/nearby` 시공 조회가 500 인 까닭을 한 줄로 적는다(옛 코드는 고치지 않는다).

## 정해 둔 것
- 누를 장면 자리는 `tools/qa/behave/` 다(작업표의 scenarios 가 틀렸다).
- 견주기는 하나씩만 돌린다(다른 일꾼 둘이 같은 컴퓨터를 쓴다). 화면 찍기(screens)와 누르기(behave)는 다음 사람 몫이다. 표에 화면 자리가 꼭 있어야 하면 주소만 적는다.
- 새 파일은 다섯 개, 합쳐 500줄 안쪽.

## 돌려줄 것
덩이마다 판정 원문 한 줄, 아직 안 된 것, 다음 사람이 알아야 할 것. 메모는 덩이 하나가 끝날 때마다 `/tmp/order-p1-memo.md` 에 한 줄.
