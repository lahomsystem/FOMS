"""defect_board.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import hashlib
from typing import Any, Optional

from foms.areas.production_base.service.part_access import can_revert_completed
from foms.areas.production_base.service.part_constants import (
    account_production_lead,
    account_production_parts,
    production_parts_label,
)
from foms.areas.production_base.service.write_access import can_write_production
from foms.services.feature_flags import env_bool
from foms.services.orders.team_labels import team_label

SWITCH_ENV = "FOMS_PRODUCTION_DEFECT_BOARD"

#: ③단계 알리기 창 스위치(설계서 §5-6 — 이름은 설계서 그대로). '불량' 탭 스위치와 따로 켠다.
EXTRA_ENV = "FOMS_PRODUCTION_DEFECT_EXTRA"

#: ④단계 영업 담당 · 관리자 알림 스위치(설계서 §5-6 — 이름은 설계서 그대로). 줄을 만드는 web 만 읽는다.
NOTIFY_ENV = "FOMS_PRODUCTION_DEFECT_NOTIFY"

#: ⑤단계 영업 폰 주문 목록 '불량' 표 스위치(설계서 §13-3-5 — web 만 읽는다). '불량' 탭 스위치와 따로 켠다(켜도 탭이 꺼져 있으면 안 보인다).
TAG_ENV = "FOMS_PRODUCTION_DEFECT_TAG"

#: 메모 한 줄 상한(설계서 §1-1 · §3-3 — 넘으면 알리기 API 가 400 ``MEMO_TOO_LONG``).
MEMO_MAX = 100

#: 주소 ``?tab=defects`` — 스위치가 꺼져 있으면 날짜 탭으로 돌린다(``home_flow.resolve_home_tab``).
DEFECTS_TAB = "defects"

#: 한 번에 그리는 줄 수 상한(넘으면 머리 글을 바꾼다 — §2-1-2).
LIST_CAP = 300

#: 사유 → 표 색 열쇠(§2-1-4 — 있던 상태 색만: 막힘 주황 · 작업 중 남색 · 경고 빨강 · 남은 장 노랑).
REASON_KEYS = {"자재 불량": "mat", "가공 오류": "work", "파손": "break", "기타": "etc"}
_SHORT_TEAM = {"SALES": "영업", "CS": "CS"}
_REQUEST_KEY_LEN = 32


def board_on() -> bool:
    """'불량' 탭 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_DEFECT_BOARD``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(SWITCH_ENV, False)


def extra_on() -> bool:
    """알리기 창 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_DEFECT_EXTRA``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(EXTRA_ENV, False)


def notify_on() -> bool:
    """영업 담당 · 관리자 알림 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_DEFECT_NOTIFY``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(NOTIFY_ENV, False)


def tag_on() -> bool:
    """영업 폰 주문 목록 '불량' 표를 그릴지 — 읽는 곳은 여기 하나(``FOMS_PRODUCTION_DEFECT_TAG`` 켬 **그리고** :func:`board_on`).

    '불량' 탭 스위치까지 같이 보는 까닭(설계서 §13-3-5): 탭이 꺼지면 [처리했어요]를 누를 곳이 없어 표가 사라질 길이 없다.

    Returns:
        둘 다 켜졌으면 True.
    """
    return env_bool(TAG_ENV, False) and board_on()


def request_key(user_id: Any, idempotency_key: Optional[str]) -> Optional[str]:
    """같은 요청 열쇠 — ``sha256("<사람 번호>:<Idempotency-Key>")`` 앞 32자(§3-3). 열쇠가 없으면 None(옛 화면 요청).

    Args:
        user_id: 알린 사람 번호(엔진 영수증과 같은 범위 — 사람마다 따로).
        idempotency_key: 요청 머리글 · 몸의 열쇠(없으면 None).

    Returns:
        32자 16진 글 또는 None.
    """
    if not idempotency_key:
        return None
    raw = f"{user_id}:{idempotency_key}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:_REQUEST_KEY_LEN]


def reporter_label(user: Any) -> str:
    """알린 사람 역할 글 — 관리자 '관리자' · 반장 '반장' · 파트 계정 '엣지'(여럿이면 '재단 · 엣지') · 그 밖 팀 이름('영업' · '생산팀' …).

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · 반장 · 파트 칸을 읽는다(쿼리 0).

    Returns:
        역할 글(모르면 '').
    """
    if user is None:
        return ""
    if getattr(user, "role", None) == "ADMIN":
        return "관리자"
    if account_production_lead(user):
        return "반장"
    parts = production_parts_label(account_production_parts(user))
    if parts:
        return parts
    team = str(getattr(user, "team", "") or "").strip()
    return _SHORT_TEAM.get(team) or (team_label(team) if team else "")


def can_resolve(user: Any) -> bool:
    """[처리했어요] · [처리 취소]를 누를 수 있는지 — 반장 누구나 · 관리자(답 142, 어느 공장 불량이든).

    [완료 취소] · [수정 제작]과 같은 판정(:func:`~foms.services.production.part_access.can_revert_completed`)에 생산 쓰기 사람
    (관리자 · 생산팀 — 처리 API 앞문 ``PRODUCTION_EDIT`` 과 같은 함수)을 겹친다. 파트 계정 · 파트도 반장도 아닌 생산팀 · 영업 · 그 밖은
    False. API 거절과 화면 단추가 이 함수 하나를 본다(화면은 여기에 쓰기 단추 기기 판정 ``can_act`` 를 더 건다 — 설계서 §2-1-6).

    Args:
        user: 사용자 객체(None 허용).

    Returns:
        반장 · 관리자면 True.
    """
    return bool(user is not None and can_write_production(user) and can_revert_completed(user))
