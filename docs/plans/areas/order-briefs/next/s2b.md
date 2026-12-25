먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 s2b. 표 tools/qa/moves/order/R20-s2.json, 스위치 order_save, 사본 /tmp/order-s2b, 메모 /tmp/order-s2b-memo.md, 시험 tests/areas/order_save/test_same_s2b.py, 주문 번호 1_060_001~ · 사람 번호 960_001~.
맡은 파일: foms/areas/order_save/routes/ 의 patch.py(약 200) · payment_confirm.py(약 115) · read.py(약 85). 나머지는 다른 몫이다.
손볼 함수: api_patch_order_structured_fields(152줄, 복잡도 17) · api_payment_confirm(94줄). 넓은 except 는 동작 그대로 두고 까닭을 적는다. 몸은 service 의 새 파일(patch_fields.py · payment_confirm.py)로 보낸다. read.py 의 회사 이름 글자는 current_company() 에서 읽는다.
입금 확인은 돈이다. 금액 · 확인한 사람 · 시각 · 취소 · 두 번 누르기를 옛것과 견준다.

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
s2a 에서 정한 것(그대로 따른다): 새 함수 save_order_document 는 (본문, 번호, 머리글)을 준다. 단계 옮기기는 foms.areas.order_stage.service.status 의 apply_canonical_main_stage(실패 때 (본문, 번호), 성공 때 None)를 부른다. 로그인한 사람의 번호와 이름은 routes 에서 읽어 넘기고, 그 까닭을 R20-s2.by_hand.json 에 적는다(그 파일에 이미 있는 줄은 지우지 않는다). 시험 틀은 tests/areas/order_save/test_same_s2a.py 의 Desk 를 본보기로 한다.
