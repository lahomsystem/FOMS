"""도면 상세의 AS 도면 카드와 재시공 카드를 눌러 본다.

장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
재시공 카드는 `FOMS_REMAKE_ENABLED=1` 이어야 나온다. `compare_area.py` 는 표(`profiles/drawing_detail.py`)에 적힌 대로 켜고,
`same_actions.py` 를 손으로 돌릴 때는 명령 앞에 붙인다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import PDF, WORDS, Desk, picture
from tools.qa.behave.tab import Run, Tab

START, SUBMIT = "[data-dw-as-start-open]", "[data-dw-as-start-form] button[type=submit]"
#: 시공을 기다리는 주문. 재시공을 접수할 수 있는 하나뿐인 주문이다.
AT_SITE = 42


def as_start(tab: Tab) -> None:
    """접수가 없는 주문에서 AS 를 접수하며 도면을 시작한다."""
    desk = Desk(tab)
    desk.open(35)
    desk.click(START, name="시작 창")
    desk.click("[data-dw-as-start-close]", name="닫기")
    desk.click(START, name="다시 시작 창")
    desk.click(SUBMIT, name="내용 없이 시작", ms=1200)
    if not tab.visible("#dw-as-content").count():
        desk.click(START, name="접힌 시작 창 다시 열기")
    desk.write("#dw-as-content", "문이 처졌습니다")
    desk.write("#dw-as-memo", "경첩 자리만 다시")
    desk.put("#dw-as-photos", picture("site.png", 31), picture("site-big.png", 32, (3000, 2200)))
    desk.click('label[for="dw-as-channel"]', name="채널톡에 안 올리기")
    desk.click(SUBMIT, name="접수하고 시작", ms=6000)


def as_start_open(tab: Tab) -> None:
    """이미 접수한 AS 에 도면을 시작했다가 그만둔다."""
    desk = Desk(tab)
    desk.open(36)
    desk.click(START, name="시작 창")
    if tab.visible("#dw-as-memo").count():
        desk.write("#dw-as-memo", "손잡이 자리")
    desk.click(SUBMIT, name="시작하기", ms=5000)
    desk.refuse()
    desk.click('[data-dw-as-act="cancel"]', name="그만두기 거절")
    desk.note_asked()
    desk.click('[data-dw-as-act="cancel"]', name="그만두기", ms=4000)


def as_files(tab: Tab) -> None:
    """AS 도면 파일을 올리고 빼고 보낸다."""
    desk = Desk(tab)
    desk.open(37)
    desk.put("[data-dw-as-file-input]", picture("as-one.png", 33), PDF, name="파일 올리기", ms=5000)
    desk.put("[data-dw-as-file-input]", WORDS, name="도면이 아닌 파일 올리기", ms=3500)
    desk.click("[data-dw-as-file-drop]", 0, name="첫 파일 빼기", ms=4000)
    desk.refuse()
    desk.click('[data-dw-as-act="transfer"]', name="보내기 거절")
    desk.note_asked()
    desk.click('[data-dw-as-act="transfer"]', name="보내기", ms=5000)


def as_review_back(tab: Tab) -> None:
    """영업이 AS 도면을 고쳐 달라고 한다."""
    desk = Desk(tab)
    desk.open(28)
    desk.click('[data-dw-as-act="revision-open"]', name="고쳐 주세요")
    desk.click('[data-dw-as-act="revision"]', name="글 없이 보내기", ms=1200)
    desk.write("#dw-as-revision-reason", "문 두께를 다시 봐 주세요")
    desk.click('[data-dw-as-act="revision"]', name="고쳐 달라고 보내기", ms=4500)


def as_review_ok(tab: Tab) -> None:
    """영업이 AS 도면을 확인한다."""
    desk = Desk(tab)
    desk.open(37)
    desk.refuse()
    desk.click('[data-dw-as-act="confirm"]', name="확인 거절")
    desk.note_asked()
    desk.click('[data-dw-as-act="confirm"]', name="확인했어요", ms=4500)


def as_room(tab: Tab) -> None:
    """확인한 AS 도면을 채널톡 도면방에 보낸다. 이 컴퓨터에는 채널톡이 없다."""
    desk = Desk(tab)
    desk.open(28)
    desk.click('[data-dw-as-act="room"]', name="도면방에 보내기", ms=3000)
    desk.open(28, "보내 본 뒤")


def as_pictures(tab: Tab) -> None:
    """AS 사진을 크게 보고, 지난 AS 도면을 편다."""
    desk = Desk(tab)
    desk.open(35)
    desk.click("[data-dw-as-media]", 0, name="사진 크게", ms=1500)
    desk.key("ArrowRight", name="다음 사진")
    desk.key("Escape", name="닫기", ms=900)


def _remake(desk: Desk) -> None:
    """시공을 기다리는 주문에 재시공을 접수해 둔다."""
    desk.open(AT_SITE, "접수 앞")
    ref = desk.page.evaluate("async road => (await (await fetch(road)).json()).data.items[0].ref", f"/api/orders/{AT_SITE}/remake/form")
    desk.make("재시공 접수", "POST", f"/api/orders/{AT_SITE}/remake", {"item_refs": [ref], "reason": "drawing", "note": "문짝이 안 맞음"})
    desk.open(AT_SITE, "재시공 접수 뒤")


def remake_fix(tab: Tab) -> None:
    """재시공으로 돌아온 도면을 고치기로 하고, 마법사로 갔다가 돌아온다."""
    desk = Desk(tab)
    _remake(desk)
    desk.press('[data-rmk-route="fix"]', ms=5000)
    tab.note("도면 고치기를 누른 뒤 간 곳", tab.page.url.removeprefix(tab.base))
    desk.open(AT_SITE, "고치기로 한 뒤")


def factory_remake(tab: Tab) -> None:
    """재시공으로 돌아온 도면을 그대로 공장에 보낸다. `remake_fix` 와 같은 주문을 쓰므로 두 장면은 다른 묶음에서 돌린다."""
    desk = Desk(tab)
    _remake(desk)
    desk.click('[data-rmk-route="factory"]', name="도면 그대로 공장으로", ms=4500)


RUNS = [
    *(Run("drawing", "pc", act) for act in (as_room, as_start, as_pictures, as_start_open, as_files)),
    *(Run("sales", "pc", act) for act in (as_review_back, as_review_ok)),
    Run("admin", "pc", remake_fix), Run("admin", "pc", factory_remake),
]
