먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 l1b. 표 tools/qa/moves/order/R20-l1.json, 스위치 order_list, 사본 /tmp/order-l1b, 메모 /tmp/order-l1b-memo.md, 시험 tests/areas/order_list/test_same_l1b.py, 주문 번호 1_150_001~ · 사람 번호 1_050_001~.
맡은 파일: foms/areas/order_list/ 의 routes/bulk.py(187) · routes/copy.py · service/copy.py(292) · service/copy_request.py(104). 나머지는 다른 몫이다.
손볼 함수: bulk_action(165줄, 복잡도 27, 중첩 5) · copy_orders_batch(66줄) · copy_orders_response(56줄). bulk.py 가 부르는 foms.web.orders.listing 의 _form_owner_user_id 는 order_new/service 에 새 것이 있으면 그것을 부르고, 없으면 그대로 두고 보고한다. 회사 이름 글자는 current_company() 에서 읽는다.
한꺼번에 바꾸기와 복사는 좌표 일과 바깥 일 상자에 넣는다. 넣는 값이 같아야 한다. 섞인 묶음(되는 것 · 없는 번호 · 휴지통)도 견준다.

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
