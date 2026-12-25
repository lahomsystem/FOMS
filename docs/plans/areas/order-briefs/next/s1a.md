먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 s1a. 표 tools/qa/moves/order/R20-s1.json, 스위치 order_save, 사본 /tmp/order-s1a, 메모 /tmp/order-s1a-memo.md, 시험 tests/areas/order_save/test_same_s1a.py, 주문 번호 940_001~ · 사람 번호 840_001~.
맡은 파일: foms/areas/order_save/ 의 service/preserve.py(405) · queries/preserve.py(37) · service/put_guards.py(69) · queries/put_guards.py(20) · service/item_removal_guard.py(52) · queries/payment_history.py(45). 나머지 s1 파일은 다른 몫이다.
손볼 함수: _lock_payment_confirmation 이나 lock_payment_confirmation(46줄, 복잡도 11) · _lock_mapping, 그리고 clean_area 가 이 파일들에서 짚은 것. 회사 이름 글자는 current_company() 에서 읽는다(똑같은지는 default_orderer, 들어 있는지는 brand_keyword).
tests/domains/test_as_register_keeps_other_edits.py 를 고치지 않고 통과해야 한다. 돈(입금 확인)을 지키는 규칙이니 갈래마다 자료를 넣어 견준다.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.
