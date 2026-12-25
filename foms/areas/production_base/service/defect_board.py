"""불량 알리기와 '불량' 목록의 스위치 · 정해진 값 · 권한 판정."""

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

#: 불량을 알리는 창의 스위치. '불량' 탭 스위치와 따로 켠다.
EXTRA_ENV = "FOMS_PRODUCTION_DEFECT_EXTRA"

#: 불량을 영업 담당 · 관리자에게 알리는 스위치. 알림 줄을 만드는 웹 서버만 읽는다.
NOTIFY_ENV = "FOMS_PRODUCTION_DEFECT_NOTIFY"

#: 영업 폰 주문 목록의 '불량' 표 스위치. 켜도 '불량' 탭이 꺼져 있으면 보이지 않는다.
TAG_ENV = "FOMS_PRODUCTION_DEFECT_TAG"

#: 메모 글자 수 한도. 넘으면 400 ``MEMO_TOO_LONG`` 으로 막는다.
MEMO_MAX = 100

#: 주소 ``?tab=defects``. 스위치가 꺼져 있으면 날짜 탭으로 돌린다.
DEFECTS_TAB = "defects"

#: 한 번에 그리는 줄 수의 한도. 넘으면 머리 글을 바꾼다.
LIST_CAP = 300

#: 사유 → 표 색 이름.
REASON_KEYS = {"자재 불량": "mat", "가공 오류": "work", "파손": "break", "기타": "etc"}
_SHORT_TEAM = {"SALES": "영업", "CS": "CS"}
_REQUEST_KEY_LEN = 32


def board_on() -> bool:
    """'불량' 탭 스위치가 켜졌는지. 값이 없거나 ``off`` 면 꺼짐이다."""
    return env_bool(SWITCH_ENV, False)


def extra_on() -> bool:
    """불량을 알리는 창의 스위치가 켜졌는지. 값이 없거나 ``off`` 면 꺼짐이다."""
    return env_bool(EXTRA_ENV, False)


def notify_on() -> bool:
    """영업 담당 · 관리자 알림 스위치가 켜졌는지. 값이 없거나 ``off`` 면 꺼짐이다."""
    return env_bool(NOTIFY_ENV, False)


def tag_on() -> bool:
    """영업 폰 주문 목록에 '불량' 표를 그릴지.

    '불량' 탭도 켜져 있어야 한다. 탭이 꺼지면 [처리했어요]를 누를 곳이 없어 표가 사라지지 않는다.
    """
    return env_bool(TAG_ENV, False) and board_on()


def request_key(user_id: Any, idempotency_key: Optional[str]) -> Optional[str]:
    """같은 요청인지 견줄 열쇠 — 사람 번호와 ``Idempotency-Key`` 를 합친 sha256 의 앞 32자. 받은 열쇠가 없으면 None."""
    if not idempotency_key:
        return None
    raw = f"{user_id}:{idempotency_key}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:_REQUEST_KEY_LEN]


def reporter_label(user: Any) -> str:
    """알린 사람의 역할 글 — '관리자' · '반장' · 맡은 파트('재단 · 엣지') · 그 밖에는 팀 이름. 모르면 ''."""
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
    """[처리했어요] · [처리 취소]를 누를 수 있는지. 반장과 관리자가 어느 공장 불량이든 처리한다.

    [완료 취소] 권한(:func:`~foms.areas.production_base.service.part_access.can_revert_completed`)에 생산 쓰기 권한을 겹쳐 본다.
    주소의 거절과 화면 단추가 모두 이 함수를 쓴다.
    """
    return bool(user is not None and can_write_production(user) and can_revert_completed(user))
