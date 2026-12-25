먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 t1a. 표 tools/qa/moves/order/R20-t1.json, 스위치 order_stage, 사본 /tmp/order-t1a, 메모 /tmp/order-t1a-memo.md, 시험 tests/areas/order_stage/test_same_t1a.py, 주문 번호 1_030_001~ · 사람 번호 930_001~.
맡은 파일: foms/areas/order_stage/ 의 routes/status.py · service/status.py(약 440) · service/status_common.py · service/status_logistics.py. 나머지는 다른 몫이다.
손볼 함수: update_order_status_response(181줄, 복잡도 29). service/status_common.py 와 routes/complete.py 의 _idempotency_key 는 같은 코드라 하나로 합친다.
service/status_bulk.py 는 다음 몫이 맡는다. 네가 바꾼 함수를 그 파일이 부르면 그 부르는 줄만 맞추고 보고에 적는다.
단계 쌍마다(계획서 6 · 7절에서 grep "단계 쌍") 답 · 주문 줄 · 사건 · 감사 · 바깥 일 상자(고객 알림톡이 여기로 나간다)를 옛것과 견준다. 되감는 자리와 멱등 열쇠로 다시 온 것, 권한 없는 사람, 휴지통 주문도 견준다.
옛 status.py 의 명령 등록(COMMAND_REGISTRY)은 옛 파일을 읽을 때 돈다. 새 코드도 같은 등록부를 본다. 두 번 등록하지 않는다.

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
R20-t1.by_hand.json 에 옛 update_order_status_response 의 까닭도 적는다. 이 함수가 답을 돌려받는 두 줄은 이미 (dict, 번호)에 맞췄고 test_same_t2b.py::test_plain_status_refuses_punch 가 그것을 본다.
