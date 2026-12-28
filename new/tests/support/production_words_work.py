"""생산 화면 글 장부 — 맡기 · 완료 · 되돌리기 · 기본(도면 한 장을 두고 하는 일).

시험은 화면 글을 손으로 다시 적지 않고 여기 이름으로 부른다. 글이 바뀌면 그 줄 하나만 고친다.
글은 앱에서 가져오지 않고 손으로 적은 진짜 글자다. 앱이 정말 이렇게 말하는지는
``tests/domains/test_production_pin_words.py`` 가 맞춰 본다. 공정 이름이 끼는 글은 함수다.
"""
from __future__ import annotations

from tests.support.production_roles import label

#: 누군가 그 일을 하고 있을 때(색 설명 · 단계 글).
WORKING = "작업 중"
#: 아직 맡은 사람이 없을 때.
NOBODY = "미정"
#: 맡은 사람이 없는 공정을 풀어 읽어 줄 때.
NOBODY_OWNER = "담당 미정"
#: 내가 맡아 하고 있는 일(도면 카드의 표 · 거르는 단추).
MY_WORK = "내 작업"
#: 일이 끝났을 때.
DONE = "완료"
#: 끝낸 것을 되돌리는 단추.
UNDO_DONE = "완료 취소"
#: 새 도면을 기다리는 동안 붙는 표.
REVISING_TAG = "도면 수정 중"
#: 도면을 고치는 중이라 누를 수 없을 때.
REVISING_NOTE = "도면 수정 중이라 지금은 못 눌러요. 새 도면이 오면 다시 돼요."
#: 보류한 주문의 표.
HOLD = "보류"
#: 보류한 주문의 도면을 누를 수 없을 때.
HOLD_NOTE = "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."
#: 반장이 아닌 사람이 반장만 하는 일을 눌렀을 때.
LEAD_ONLY = "반장으로 지정된 계정만 작업할 수 있어요."
#: 주문의 제작을 여는 일. 단추 · 창 · 기록 글에 이대로 들어간다.
START_ORDER = "제작 시작"
#: 주문의 첫 도면을 시작하는 창.
FIRST_SHEET_STARTS = f"이 주문 첫 도면이라 {START_ORDER}도 같이 돼요."
#: 따로 할 것이 없는 도면을 넘기는 낱말.
BASIC = "기본"
#: 조립할 것이 없는 도면.
NO_ASSEMBLY = "조립 없음"
#: 조립할 것이 없는 도면의 짧은 말.
NO_ASSEMBLY_SHORT = "없음"


def start(part: str) -> str:
    """도면 카드의 시작 단추."""
    return f"{label(part)} 시작"


def start_ask(part: str) -> str:
    """시작을 누르면 묻는 창의 제목."""
    return f"{label(part)} 시작할까요?"


def start_cancel(part: str) -> str:
    """시작한 것을 무르는 단추. HTML 에서는 '시작'과 '취소' 사이가 ``&nbsp;`` 다."""
    return f"{label(part)} 시작 취소"


def done(part: str) -> str:
    """도면 카드의 완료 단추."""
    return f"{label(part)} 완료"


def done_by(part: str, name: str, at: str | None = None) -> str:
    """누가 끝냈는지 알려 주는 줄. ``at`` 을 주면 끝낸 때까지 붙는다."""
    line = f"{label(part)} 완료 · {name}"
    return f"{line} · {at}" if at else line


def old_done(part: str, name: str) -> str:
    """도면이 바뀐 뒤, 옛 도면으로 끝낸 것을 알려 주는 줄."""
    return f"옛 도면으로 {label(part)} 완료({name})"


def join(part: str) -> str:
    """남이 하는 도면에 함께 붙는 단추. 화면 글(HTML) 그대로라 줄이 안 갈리는 빈칸이 들어 있다."""
    return f"{label(part)} 같이&nbsp;작업"


def working_by(name: str) -> str:
    """남이 하고 있는 도면에 뜨는 줄. '작업'과 '중' 사이는 줄이 안 갈리는 빈칸이다."""
    return f"{name} 작업\u00a0중"


def not_done(part: str) -> str:
    """앞 공정이 안 끝나 아직 못 할 때 뜨는 까닭."""
    return f"{label(part)} 미완료"


def hold_for(reason: str) -> str:
    """보류 표 옆에 까닭을 붙인 줄."""
    return f"보류 · {reason}"
