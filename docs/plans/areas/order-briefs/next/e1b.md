먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 e1b(opus). 표 tools/qa/moves/order/R20-e1.json, 스위치 order_edit, 사본 /tmp/order-e1b, 메모 /tmp/order-e1b-memo.md, 시험 tests/areas/order_edit/test_same_e1b.py, 주문 번호 1190001~ · 사람 번호 1090001~.
맡은 파일: foms/areas/order_edit/ 의 routes/page.py(270) · service/view_context.py(149) · queries/view_context.py(31) · service/bootstrap.py(67) · service/ledger.py(179). 나머지는 다른 몫이다.
손볼 함수: edit_order(175줄, 복잡도 23) · build_order_edit_get_context(116줄, 중첩 7) · _build_erp_order_bootstrap(57줄). enqueue_geocode_order_address 는 foms.core.jobs 에 있다. GET 화면에 넘기는 값의 이름과 수가 옛것과 같은지 render_template 을 붙잡아 견준다. e1a 를 옮긴 뒤. 그리고 clean_area 가 이 파일들에서 짚은 것.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.
