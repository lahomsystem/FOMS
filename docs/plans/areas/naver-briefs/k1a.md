# R18-k1a: 주문 고치기 화면의 네이버 창(답 만들기)
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-k1a`. 스위치 `naver_dock`, 옮긴 표 `tools/qa/moves/naver/R18-k1.json`.
고칠 파일: `foms/areas/naver_dock/{routes/dock,service/dock,service/coupon_view}.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_k1a.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `build_dock_payload`(221 안팎, 고리 59줄과 돌려주는 dict 56줄) · `naver_ingest_dock_state`(77) · `build_coupon_view`(55). 화면이 읽는 칸 이름과 차례를 지킨다.
- 주문 구역의 옛 edit 코드가 옛 길로 부른다. 그 파일은 고치지 않는다.
- `option_copy.py` · `dock_household.py` · `dock_rows.py` 는 다른 일꾼 몫이다.
- 주문 고치기 화면(/edit)은 아직 옛 길로 창을 만들어서 `naver_dock` 읽기 주소의 "같음"은 새 코드를 본 것이 아니다. 나눈 함수는 모두 견줌 시험(집이 여럿 · 쿠폰 · 추가 상품 · 취소 · 줄이 없는 주문)으로 지킨다. 저장 주소(`_write`)는 새 코드를 본다.
