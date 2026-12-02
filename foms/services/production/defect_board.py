"""생산 불량 모아 보기 — 스위치 · 상수 · 알린 사람 글 · 같은 요청 열쇠(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-1 · §3-3 · §4-2 · §5-6, 사장님 답 130 ~ 144).

* :func:`board_on` — '불량' 탭 스위치 :data:`SWITCH_ENV`(기본 꺼짐)를 읽는 곳은 여기 하나다(현장 알람 ``floor_alarm.enabled`` 와 같은 꼴).
  꺼져 있으면 탭 · 탭 숫자 · 탭 줄 고침(답 141)의 마크업이 0 이고 쿼리도 늘지 않는다. 새 표 쓰기(알리기 때 한 줄)는 스위치와
  상관없이 마이그레이션이 올라간 뒤부터 쌓인다 — 탭을 늦게 켜도 그동안의 불량이 다 보인다(§7).
* :func:`request_key` — 알리기 길의 ``Idempotency-Key`` 를 사람 번호와 묶은 열쇠(같은 요청이 다시 오면 줄을 찾는다).
* :func:`reporter_label` — 줄에 적어 둘 알린 사람 역할 글('반장' · '엣지' · '관리자' …).
* :func:`can_resolve` — [처리했어요] · [처리 취소]를 누를 수 있는 사람(②단계, 답 142 "반장 누구나 · 관리자").
* :func:`extra_on` — ③단계 알리기 창(사유 · 사진 · 메모를 넣고 [알리기], 답 139) 스위치 :data:`EXTRA_ENV`(기본 꺼짐). 꺼져 있으면
  [불량 알리기]는 지금처럼 사유 칩 두 번이고(화면 바이트 그대로), 알리기 API 는 메모 · 사진을 받지 않는다(400 — 조용히 버리지 않는다).
* :func:`notify_on` — ④단계 영업 담당 · 관리자 알림(답 133) 스위치 :data:`NOTIFY_ENV`(기본 꺼짐). 꺼져 있으면 알림 줄 0 · 쿼리 0
  (반장 띠는 현장 알람 스위치대로 — 이 스위치와 상관없다). 알림 줄은 ``foms/services/notifications/production_defect_notice.py`` 가 만든다.
* :func:`tag_on` — ⑤단계 영업 폰 주문 목록 '불량' 표(설계서 §13, 답 175 ~ 178) 스위치 :data:`TAG_ENV`(기본 꺼짐) **그리고** '불량' 탭
  스위치. 둘 중 하나라도 꺼져 있으면 표를 얹는 쿼리 0 · 줄 키 0(카드 · 그날 현장 화면 바이트 그대로).

일곱 다 이미 읽은 값만 보므로 쿼리 0 이다.
"""

from __future__ import annotations

import hashlib
from typing import Any, Optional

from foms.services.feature_flags import env_bool
from foms.services.orders.team_labels import team_label
from foms.services.production.part_access import can_revert_completed
from foms.services.production.part_constants import (
    account_production_lead,
    account_production_parts,
    production_parts_label,
)
from foms.services.production.write_access import can_write_production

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
#: 보이는 기간(사장님 답 138 "14일") — 한국 시각 오늘 0시에서 13일 전 0시부터. 취소된 주문 칸(묘비 — ``production_change_alerts``)도
#: 이 값 하나를 같은 셈으로 쓴다(사장님 답 243 "(나) 둘을 같은 14일로").
WINDOW_DAYS = 14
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


__all__ = ["DEFECTS_TAB", "EXTRA_ENV", "LIST_CAP", "MEMO_MAX", "NOTIFY_ENV", "REASON_KEYS", "SWITCH_ENV", "TAG_ENV", "WINDOW_DAYS",
           "board_on", "can_resolve", "extra_on", "notify_on", "reporter_label", "request_key", "tag_on"]
