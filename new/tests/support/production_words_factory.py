"""생산 화면 글 장부 — 공장 완료 · 공장 알림 · 바뀐 것.

시험은 화면 글을 손으로 다시 적지 않고 여기 이름으로 부른다. 글이 바뀌면 그 줄 하나만 고친다.
글은 앱에서 가져오지 않고 손으로 적은 진짜 글자다. 앱이 정말 이렇게 말하는지는
``tests/domains/test_production_pin_words.py`` 가 맞춰 본다. 공장 번호가 끼는 글은 함수다.
"""
from __future__ import annotations

#: 바뀐 것 탭.
TAB_CHANGES = "바뀐 것"
#: 도면 장을 다른 공장으로 옮겼을 때의 표.
FACTORY_CHANGED = "공장 바뀜"
#: 새 도면이 온 주문의 표.
DRAWING_CHANGED = "도면 바뀜"
#: 시공일이 바뀐 주문의 표.
INSTALL_DAY_CHANGED = "시공일 바뀜"
#: 하던 도면을 고치기 시작했을 때 작업자에게 가는 공장 알림.
ALARM_STOP_REVISING = "멈추세요 — 도면을 고치는 중이에요"
#: 하던 주문이 보류됐을 때 작업자에게 가는 공장 알림.
ALARM_STOP_HOLD = "멈추세요 — 보류됐어요"


def factory_complete(number: int) -> str:
    """그 공장 몫만 끝내는 단추."""
    return f"{number}공장 제작 완료"


def factory_complete_ask(number: int) -> str:
    """그 공장 몫을 끝내기 전에 묻는 말."""
    return f"{number}공장 제작 완료할까요?"


def factory_only_left(number: int) -> str:
    """그 공장 도면은 다 끝났는데 공장 완료만 안 누른 줄."""
    return f"{number}공장 제작 완료만 남음"
