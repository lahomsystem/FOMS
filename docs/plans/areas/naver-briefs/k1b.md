# R18-k1b: 네이버 창의 줄 값과 옵션 글
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-k1b`. 스위치 `naver_dock`, 옮긴 표 `tools/qa/moves/naver/R18-k1.json`.
고칠 파일: `foms/areas/naver_dock/{schemas/option_copy,service/dock_household,service/dock_rows}.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_k1b.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `_row_source`(76)와 도구가 짚은 줄. `dock.py` · `coupon_view.py` 는 다른 일꾼 몫이다.
- 주문 고치기 화면(/edit)은 아직 옛 길로 창을 만들어서 `naver_dock` 읽기 주소의 "같음"은 새 코드를 본 것이 아니다. 나눈 함수는 모두 견줌 시험(집이 여럿 · 쿠폰 · 추가 상품 · 취소 · 줄이 없는 주문)으로 지킨다. 저장 주소(`_write`)는 새 코드를 본다.
- `tools/qa/moves/naver/R18-k1.by_hand.json` 이 이미 있다(함수 넷). 지우지 말고 나눈 함수의 까닭과 시험을 이어 적는다.
- 맡은 세 파일의 설명글 · 주석에 실제 손님 이름과 우리 주문번호(`#` 와 숫자 넷) · 네이버 주문번호가 남아 있다. 모두 지우고, 까닭이 필요하면 "추가 결제가 둘 붙은 주문"처럼 상황으로 적는다.
