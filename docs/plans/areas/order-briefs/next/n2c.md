먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 n2c. 표 tools/qa/moves/order/R20-n2.json, 스위치 order_new, 사본 /tmp/order-n2c, 메모 /tmp/order-n2c-memo.md, 시험 tests/areas/order_new/test_same_n2c.py, 주문 번호 980_001~ · 사람 번호 880_001~.
맡은 파일: foms/areas/order_new/ 의 routes/send.py · service/send.py · queries/send.py. 나머지는 다른 몫이다.
손볼 것: api_draft_channel_push_send(63줄) · api_draft_alimtalk_send(53줄), send.py 안의 같은 코드 두 군데, service/send.py 의 flask.jsonify · session.
알림톡 · 채널톡은 고객에게 나간다. 시험에서는 바깥으로 보내는 함수를 반드시 가짜로 바꿔 끼우고, 몇 번 · 어떤 값으로 불렸는지를 견준다. 진짜 보내기는 어떤 까닭으로도 부르지 않는다.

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
