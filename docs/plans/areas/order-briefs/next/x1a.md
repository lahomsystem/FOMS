먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 x1a(opus). 표 tools/qa/moves/order/R20-x1.json, 스위치 order_trash, 사본 /tmp/order-x1a, 메모 /tmp/order-x1a-memo.md, 시험 tests/areas/order_trash/test_same_x1a.py, 주문 번호 1160001~ · 사람 번호 1060001~.
맡은 파일: foms/areas/order_trash/ 의 service/mobile_delete.py(228) · mobile_delete_guard.py(62) · trash_mirror.py(92) · routes/mobile.py(16). 나머지는 다른 몫이다.
손볼 함수: mobile_delete_order_response(111줄, 복잡도 15) · soft_delete_with_trash_mirror(60줄) · service 의 flask(g · jsonify · request · session · current_app). trash_mirror 의 current_app 은 부르는 쪽 routes 가 넘기는 값으로 바꾸되 부르는 때와 값이 같아야 한다. 그리고 clean_area 가 이 파일들에서 짚은 것.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.
