"""생산 화면 글 장부 — 첫 화면의 탭 · 날짜 · 줄(작업 시트의 상자 머리도 여기 둔다).

시험은 화면 글을 손으로 다시 적지 않고 여기 이름으로 부른다. 글이 바뀌면 그 줄 하나만 고친다.
글은 앱에서 가져오지 않고 손으로 적은 진짜 글자다. 앱이 정말 이렇게 말하는지는
``tests/domains/test_production_pin_words.py`` 가 맞춰 본다. 공정 이름이나 숫자가 끼는 글은 함수다.
"""
from __future__ import annotations

from tests.support.production_roles import label

#: 첫 화면 제목.
TITLE = "생산"
#: 날짜 탭.
TAB_DATE = "날짜"
#: 찾기 탭.
TAB_FIND = "찾기"
#: 남은 공정 탭.
TAB_REMAINING = "남은 공정"
#: 줄의 공정 네 칸을 읽어 주는 이름.
STEPS_ARIA = "공정"
#: 아직 시작하지 않은 주문의 단계 글.
STAGE_WAITING = "제작 대기"
#: 도면이 아직인 주문의 단계 글.
STAGE_DRAWING = "도면 기다림"
#: 도면이 아직인 주문을 쥐고 있는 쪽.
OWNER_DRAWING = "도면팀"
#: 컨펌이 아직인 주문을 쥐고 있는 쪽.
OWNER_SALES = "영업"
#: 날짜 장에서 도면이나 컨펌을 기다리는 주문 묶음의 머리.
DRAWING_CONFIRM_WAIT = "도면·컨펌 기다림"
#: 시공일을 안 정한 주문.
NO_INSTALL_DAY = "시공일 없음"
#: 출고일을 안 정한 주문 묶음.
NO_SHIP_DAY = "출고일 없음"
#: 오늘.
TODAY = "오늘"
#: 줄의 날짜 앞에 붙어 시공일임을 알리는 말.
INSTALL = "시공"
#: 늦은 주문의 표.
LATE = "늦음"
#: 내일이 시공인데 아직 시작하지 않은 주문의 줄.
LATE_TOMORROW_NOT_STARTED = "늦음 — 내일 시공, 아직 시작 전"
#: 공정 칸에서 지금 할 차례를 알리는 말.
HERE_NOW = "지금 여기"
#: 날짜 장에서 만들 주문 묶음의 머리(뒤에 건수가 붙는다).
TO_MAKE = "만들 것"
#: 작업 시트에서 이 주문에 만들 것(치수 · 수량)을 적은 상자의 머리.
SHEET_TO_MAKE = "만들 것"
#: 남은 공정 탭에서 바로 앞 공정에 와 있는 주문 묶음의 머리.
COMING_SOON = "곧 올 것"
#: 날짜 띠에서 그날 도면이 모두 왔을 때 붙는 말.
ALL_ARRIVED = "다 내려옴"
#: 취소한 주문 줄의 표.
ORDER_CANCELLED = "주문 취소"


def working_stage(part: str) -> str:
    """그 공정을 하는 중인 주문의 단계 글."""
    return f"{label(part)} 작업 중"


def drawings_arrived(arrived: int, total: int) -> str:
    """날짜 장 머리의, 그날 주문 ``total`` 건 가운데 도면이 온 수를 알리는 말."""
    return f"도면 {arrived}/{total} 내려옴"


def past_ship_days(days: int) -> str:
    """출고일이 ``days`` 일 넘게 지난 주문 묶음의 이름."""
    return f"지난 출고일 ({days}일 넘음)"


def older_hidden(count: int) -> str:
    """너무 오래돼 안 보여 주는 주문 수를 알리는 말."""
    return f"더 오래된 {count}건은 안 보여요"


def tomorrow_sub(weekday: str) -> str:
    """내일 날 줄의 작은 글(``weekday`` = 요일 한 글자)."""
    return f"{weekday} · 내일"


def others(count: int) -> str:
    """앞의 것 말고 더 있는 수(이름 · 시공일)."""
    return f"외 {count}"
