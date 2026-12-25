먼저 두 글을 끝까지 읽고 그대로 따른다: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md 와 같은 폴더의 work.md.

작업 n2a. 표 tools/qa/moves/order/R20-n2.json, 스위치 order_new, 사본 /tmp/order-n2a, 메모 /tmp/order-n2a-memo.md, 시험 tests/areas/order_new/test_same_n2a.py, 주문 번호 930_001~ · 사람 번호 830_001~.
맡은 파일: foms/areas/order_new/routes/drafts.py(422줄)뿐이다. routes/page.py 와 send 쪽은 다른 몫이다.
손볼 함수: api_submit_order_draft(143줄, 복잡도 15) · api_put_order_draft(76줄) · api_upload_order_draft_attachment(53줄). 50줄째의 foms.services.storage.get_storage 는 foms.core.files.get_storage 로. 같은 코드 여섯 군데(73 · 77 · 79 · 116줄이 되풀이됨)를 작은 함수로 모은다. 꺼낸 일은 service 의 새 파일에 두고 이미 있는 service/drafts.py · create.py 를 부른다.
moved_same.py order_new --kind py 가 지금 모자라다고 하는 셋(api_list_order_drafts · api_delete_order_draft · api_submit_order_draft)의 까닭을 R20-n2.by_hand.json 에 적어 0 으로 만든다.
보내기가 끝난 초안, 이미 주문이 된 초안, 같은 멱등 열쇠로 두 번 보내기, 판이 다른 저장을 모두 견준다.

주의(모두 같음)
- 답(글 · 칸 · 번호), DB 줄, 이벤트와 감사 줄, 바깥 일 상자, 커밋과 되감는 자리는 옛것과 똑같아야 한다.
- 요청 본문과 머리글을 읽는 때도 옛것과 같아야 한다. 옛것이 주문을 찾은 뒤에 읽으면 읽는 함수를 넘긴다(본보기 foms/areas/order_quest/service/stage_quest.py 의 read_payload).
- service 는 (dict, 번호)를 주고 jsonify 는 routes 에서만 한다. DB 읽기는 queries 로 보낸다.
- 예외 클래스가 옛 모듈에도 있으면 두 벌로 만들지 말고 옛 모듈 것을 불러 쓴다.
- 옛 코드는 고치지 않는다. 옛 결함을 찾으면 보고에만 적는다.
- 시험 본보기는 tests/areas/order_quest/test_same_q2a.py(한 번에 200줄 안쪽만).
커밋 · 푸시하지 않는다. 돌려줄 글은 work.md 13번대로 40줄 안쪽.
