먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 t1b. 표 tools/qa/moves/order/R20-t1.json, 스위치 order_stage, 사본 /tmp/order-t1b, 메모 /tmp/order-t1b-memo.md, 시험 tests/areas/order_stage/test_same_t1b.py, 주문 번호 1_040_001~ · 사람 번호 940_001~.
맡은 파일: foms/areas/order_stage/service/status_bulk.py(약 440)와 이것을 부르는 routes/status.py 의 한 함수. 나머지는 다른 몫이다.
손볼 함수: bulk_update_order_status_response(282줄, 복잡도 47, 중첩 4) · _bulk_soft_delete_response(77줄), 안에서 되풀이되는 같은 코드 둘. 앞 몫(t1a)이 만든 작은 함수를 먼저 보고 다시 쓴다.
한꺼번에 바꾸기는 하나가 실패해도 나머지가 어떻게 되는지까지 같아야 한다. 섞인 묶음(되는 것 · 없는 번호 · 휴지통 · 단계가 안 맞는 것 · 할 일이 남은 것 · 강제 변경)을 차례를 바꿔 가며 옛것과 견준다. 실패한 개수와 까닭 글, 커밋한 횟수, 바깥 일 상자까지 본다.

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
R20-t1.by_hand.json 에 옛 bulk_update_order_status_response 의 까닭도 적는다. 두 줄은 이미 (dict, 번호)에 맞췄고 test_same_t2b.py::test_plain_status_refuses_punch 가 그것을 본다.

더할 일
- t1a 가 끝나 단건 쪽은 새 모양이다(service/status.py · status_gates.py · status_common.py). 거기서 이미 만든 함수를 다시 쓰고, R20-t1.by_hand.json 의 bulk_update_order_status_response 까닭은 네 것으로 바꿔 쓴다.
- order_stage 폴더 전체의 설명글 · 주석에서 옛 작업 번호와 만든 사람만 아는 말을 고친다(common.md 끝의 '설명글과 이름'). 코드 줄은 그대로 둔다. 새 clean_area 가 `python -X utf8 tools/qa/clean_area.py order_stage` 로 자리를 알려 준다. service/status.py 의 등록 설명 덩이와 쓰이지 않는 _POLICY_SET_MAIN_STAGE 는 부르는 곳이 없음을 확인하고 지운다.
- 알려진 옛 결함: 머리글 열쇠를 묶음이 나눠 써 두 번째 주문에서 409 가 난다. 그대로 둔다.
