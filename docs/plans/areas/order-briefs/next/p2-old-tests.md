# 스위치를 켠 옛 시험을 새 자리에 맞추기

먼저 `docs/plans/areas/order-briefs/common.md` 를 읽는다.

주문의 스위치 열넷을 모두 켜고 옛 시험을 돌리니 60개가 떨어진다. 대부분은 시험이 옛 모듈을 바꿔 끼우거나(monkeypatch) 옛 파일 이름을 찾아서다. 스위치를 켰을 때는 새 자리를, 껐을 때는 옛 자리를 보게 고친다.

- 옛 자리와 새 자리는 표에 적는다: `tests/support/area_paths.py` 의 `AreaPaths`(칸 뜻은 그 파일의 설명글). 있는 표는 `order_inbox_paths.py` · `order_list_paths.py`, 쓰는 예는 `tests/domains/test_kakao_alimtalk_api.py`. 덩이마다 표 하나(`tests/support/order_<덩이>_paths.py`)다. 다른 일꾼과 겹치지 않게 네 몫의 표만 만든다.
- 바꿔 끼우는 자리는 그 이름을 **읽어 쓰는** 새 모듈이다. 새 함수가 나뉘어 여러 모듈이 읽으면 그 시험이 겪는 길의 모듈이다. `grep -rn "<이름>" foms/areas/order_*` 로 찾는다.
- 시각을 멈추는 시험은 새 코드에서 시각을 읽는 자리를 찾아 바꿔 끼운다.
- 새 화면 파일 이름은 `templates/order_*` 와 `frontend/order_*/entries.json`(묶음 `dist/<이름>.js`) 에 있다. 옛 `js/orders/….js` 를 찾는 시험은 새 묶음 이름을 찾게 한다. 옛 스크립트 안의 글자를 찾는 시험은 같은 일을 하는 새 `frontend/order_*/**.ts` 의 글자를 찾게 한다.
- **시험이 보던 것을 줄이지 않는다.** 단언을 지우거나 느슨하게 하지 않는다. 옛 코드로 돌릴 때는 지금과 똑같이 봐야 한다.
- 새 코드가 정말 옛것과 다르게 도는 것이 보이면 시험을 고치지 말고 그대로 두고 보고한다(시험 이름, 옛 답, 새 답, 짚이는 새 파일:줄).
- 고치는 것은 `tests/` 아래뿐이다. 시험 파일은 500줄 안쪽이다(이미 넘는 파일은 줄을 늘리지 않는다).

확인(둘 다 통과해야 끝):
```
cd <사본>; . /tmp/foms-env.sh; python -m pytest -q <네 파일들>
FOMS_NEW_AREAS=$(ls -d foms/areas/order_* | xargs -n1 basename | paste -sd,) FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q <네 파일들>
```
떨어진 까닭 글: `/tmp/order-swap/old.txt`(길다. 시험 이름으로 grep 해서 그 둘레만 본다). 출력은 파일로 받아 끝만 본다.
끝나면 `ruff check tests` 도 0 이어야 한다.
