먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 s1b. 표 tools/qa/moves/order/R20-s1.json, 스위치 order_save, 사본 /tmp/order-s1b, 메모 /tmp/order-s1b-memo.md, 시험 tests/areas/order_save/test_same_s1b.py, 주문 번호 950_001~ · 사람 번호 850_001~.
맡은 파일: foms/areas/order_save/ 의 service/save_events.py(426) · queries/save_events.py(18) · service/flat_columns.py(169) · service/form_projection.py(약 425) · service/detail_payload.py(101). 나머지 s1 파일은 다른 몫이다. save_events.py 가 service 에서 부르는 flask 의 has_request_context · session.get("user_id") 는 받는 값으로 바꾸고 부르는 쪽(routes · draft_session.py)을 맞춘다.
손볼 함수: _record_structured_events(56줄) · recompute_totals(50줄) · _coerce_item_price · save_events 의 넓은 except 여덟 곳 · form_projection 의 중첩 4 한 곳, 그리고 clean_area 가 이 파일들에서 짚은 것. 회사 이름 글자는 current_company() 에서 읽는다.
금액 계산(recompute_totals)은 글자 · 빈 값 · 음수 · 소수까지 넣어 견준다.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.

더할 것(s1a 가 끝나 옮겨 두었다)
- form_projection.py 의 lock_payment_confirmation(복잡도 11)과 _lock_mapping(중첩 4)도 네 몫이다. 옛것과 견주는 시험은 tests/areas/order_save/test_same_s1a.py 에 이미 있으니 나눈 뒤 그대로 돌린다.
- tools/qa/moves/order/R20-s1.by_hand.json 이 있으니 줄만 더한다.
