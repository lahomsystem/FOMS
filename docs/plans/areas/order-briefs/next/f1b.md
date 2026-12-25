먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 f1b. 표 tools/qa/moves/order/R20-f1.json, 스위치 order_field, 사본 /tmp/order-f1b, 메모 /tmp/order-f1b-memo.md, 시험 tests/areas/order_field/test_same_f1b.py, 주문 번호 1_080_001~ · 사람 번호 980_001~.
맡은 파일: foms/areas/order_field/ 의 service/field_update.py(616) · routes/api.py(12). 나머지는 다른 몫이다.
손볼 함수: update_order_field_from_payload(520줄, 복잡도 72, 중첩 5). 칸 종류마다 작은 함수를 두고 표에서 골라 부르게 나눈다. 새 파일 둘 셋으로 나눠 파일마다 500줄 안쪽. 함수 안 import 여섯은 위로 올린다. 회사 이름 글자는 current_company() 에서 읽는다.
고칠 수 있는 칸을 옛 코드에서 모두 모아, 칸마다 맞는 값 · 빈 값 · 이상한 값을 넣어 답 · DB 줄 · 사건 · 감사 · 바깥 일을 옛것과 견준다. 전화 꼴은 tests/domains/test_phone_format_same_everywhere.py 가 지킨다.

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

앞 몫(f1a)이 남긴 것
- service/field_effects.py 의 함수들은 이제 (dict, 번호)를 준다. field_update.py 의 부르는 세 곳은 jsonify 로 임시로 감싸 두었으니 이번에 값 그대로 넘기게 바꾼다. _bridge_as_completed_date 에는 user_id 인자가 하나 늘었다.
- field_update.py 는 아직 옛 foms.services.orders.admin_override 를 부른다. 새 자리는 foms/areas/order_stage/service/admin_override.py 이고 답은 (dict, 번호)다. apply_canonical_main_stage 도 새것(성공이면 None, 아니면 (dict, 번호))을 쓴다.
- AS 구역에서 빌린 _as_error_response 는 flask 답을 주고 _idempotency_key 는 요청 머리글을 스스로 읽는다. AS 구역 몫이니 그대로 둔다.
- 기록 이름은 logging.getLogger("app") 이다.
- 시험은 tests/areas/order_field/test_same_f1a.py 의 Desk · Both 를 본보기로 한다.
- 표의 이름 자리를 옮기면 tools/qa/moves/order/area-order_field.json 에도 같은 이름이 있는지 보고, 있으면 함께 고친다. moved_same.py order_field --kind py 의 모자란 것이 0 이어야 한다.
