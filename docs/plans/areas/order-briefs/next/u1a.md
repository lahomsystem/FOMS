먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 u1a. 표 tools/qa/moves/order/R20-u1.json, 스위치 order_upkeep, 사본 /tmp/order-u1a, 메모 /tmp/order-u1a-memo.md, 시험 tests/areas/order_upkeep/test_same_u1a.py, 주문 번호 1_120_001~ · 사람 번호 1_020_001~.
맡은 파일: foms/areas/order_upkeep/ 의 service/retention_apply.py(274) · service/retention_plan.py(214) · queries/retention_plan.py(36). 나머지는 다른 몫이다.
손볼 함수: apply_delete_retention(90줄). service 의 sqlalchemy.text 는 queries 로 보내고, db.Base 는 foms.core.db 에 있는지 먼저 본다. retention_plan.py:32 가 '캐시 · 방 이름을 직접 지었다'고 짚이는데 캐시 이름이 아니면 까닭을 적는다.
완전히 지우면 되돌릴 수 없다. 시험은 일회용 DB 에서만 돌린다. 지우는 줄 수와 표마다 남는 줄, 지우지 말아야 할 주문(기간이 안 된 것 · 되살린 것 · 딸린 것이 있는 것)을 옛것과 견준다.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
- service 가 읽던 flask 의 request · session · current_app 은 routes 에서 읽어 값으로 넘긴다. service 가 때맞춰 읽어야 하면 읽는 함수를 넘긴다. current_app.logger 는 옛것과 같은 이름의 로거(운영 기록에 남는 이름이 같아야 한다)로 바꾸고 이름이 같은지 시험으로 본다.
- 이미 손본 짝이 (dict, 번호)를 준다: order_rules · order_quest · order_stage/service 의 완료 · 강제 변경 함수들. 부르는 쪽에서 응답 객체로 다루던 줄을 맞춘다.
- 다른 작업이 먼저 지나갔을 수 있으니 줄 번호는 믿지 말고 이름으로 찾는다.
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.
