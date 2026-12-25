"""생산 공정(파트)의 이름과 규칙을 두고, 계정에 저장하는 공정 · 반장 · 펜 기록 칸을 읽고 다듬는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.queries.part_constants import (
    team_can_hold_production_part,
)

PART_CUT = "cut"
PART_EDGE = "edge"
PART_ASSEMBLE = "assemble"
PART_INSPECT = "inspect"

#: 공정 key 와 한글 이름. 화면 순서가 곧 공정 순서다.
PRODUCTION_PART_DEFS: tuple[tuple[str, str], ...] = (
    (PART_CUT, "재단"),
    (PART_EDGE, "엣지"),
    (PART_ASSEMBLE, "조립"),
    (PART_INSPECT, "검수"),
)
PRODUCTION_PART_KEYS: tuple[str, ...] = tuple(key for key, _ in PRODUCTION_PART_DEFS)
PRODUCTION_PART_LABELS: dict[str, str] = {key: label for key, label in PRODUCTION_PART_DEFS}

#: 보기만 하는 공정. 카드와 색 이름표는 보이지만 단추와 표시 쓰기가 없고, 검수 조건 · 제작 완료 · 남은 도면에서 세지 않는다.
#: ``steps.VIEW_ONLY_STEP_KEYS`` 와 같아야 하며 시험이 맞춰 본다.
VIEW_ONLY_PARTS: tuple[str, ...] = (PART_EDGE,)

#: 카드 맨 위에 색 이름표를 다는 공정.
COLOR_LABEL_PARTS: tuple[str, ...] = (PART_CUT, PART_EDGE)

#: 끝내야 다음으로 넘어가는 공정(재단 · 조립 · 검수).
WORK_PART_KEYS: tuple[str, ...] = tuple(key for key in PRODUCTION_PART_KEYS if key not in VIEW_ONLY_PARTS)

#: 표시 상태 — 안 고름 / 작업 중 / 기본(재단 '기본' · 조립 '조립 없음') / 완료.
MARK_STATE_NONE = "NONE"
MARK_STATE_NEED = "NEED"
MARK_STATE_BASIC = "BASIC"
MARK_STATE_DONE = "DONE"
PART_MARK_STATES: tuple[str, ...] = (MARK_STATE_NONE, MARK_STATE_NEED, MARK_STATE_BASIC, MARK_STATE_DONE)

#: 확정 도면이 없는 생산 단계 주문의 표시 줄 key. 저장소 key 는 ``@`` 로 시작하지 않아 겹치지 않는다. 규칙은 :mod:`.order_card`.
ORDER_CARD_KEY = "@order"

#: '기본'(이미 잘라 둔 판)이 있는 재단. 감사 글에서 재단 낱말을 가를 때 쓴다.
BASIC_ALLOWED_PART = PART_CUT

#: 손대지 않고 도면을 끝낼 수 있는(상태 ``BASIC``) 공정 — 재단 '기본'과 조립 '조립 없음'.
#: DB 제약 ``ck_production_part_marks_basic_part`` 도 이 둘만 받으므로 함께 바꿔야 한다.
BASIC_ALLOWED_PARTS: tuple[str, ...] = (PART_CUT, PART_ASSEMBLE)

#: 공정마다 '기본'을 부르는 글. 화면 · 감사 · 거절 글 · 스크립트 설정이 모두 여기서 읽는다.
#: ``full`` 은 단추와 문장, ``short`` 는 다른 공정 줄, ``ask`` 는 확인 창 제목, ``unseen`` 은 작업판 머리, ``audit`` 는 감사 글에 쓴다.
BASIC_WORDS: dict[str, dict[str, str]] = {
    PART_CUT: {"full": "기본", "short": "기본", "ask": "기본으로 처리할까요?", "unseen": "안 본 도면", "audit": "재단 기본"},
    PART_ASSEMBLE: {"full": "조립 없음", "short": "없음", "ask": "조립할 것이 없는 도면인가요?", "unseen": "미정 도면", "audit": "조립 없음"},
}

#: 자주 쓰는 네 색. 엣지와 재단 카드가 이 차례로 먼저 서고, 다른 색은 빨간 글로 쓴다. 견줄 때 빈칸을 빼므로 빈칸 없이 적는다.
EDGE_COMMON_COLORS: tuple[str, ...] = ("화이트", "클린화이트", "포그그레이", "샌드그레이")

#: 상태 표의 CSS 클래스 이름(모양은 ``static/css/contexts/production/parts.css``). 안 고른 도면에는 표를 달지 않는다.
PART_BADGE_CLASSES: dict[str, str] = {
    "need": "fph-part-badge--need",
    "taken": "fph-part-badge--taken",
    "done": "fph-part-badge--done",
    "basic": "fph-part-badge--basic",
    "wait": "fph-part-chip--wait",
}


def basic_word(part: Any, short: bool = False) -> str:
    """그 공정의 '기본' 낱말 — 재단 "기본", 조립 "조립 없음"(``short`` 면 "없음"). 다른 공정이나 모르는 값은 재단 낱말이다."""
    words = BASIC_WORDS.get(part) or BASIC_WORDS[BASIC_ALLOWED_PART]
    return words["short" if short else "full"]


def basic_view(part: Any) -> Optional[dict[str, str]]:
    """작업판과 스크립트 설정에 싣는 그 공정의 '기본' 글 한 벌. '기본'이 없는 공정은 None."""
    words = BASIC_WORDS.get(part)
    if words is None:
        return None
    full = words["full"]
    return {"word": full, "short": words["short"], "toward": f"{full}으로", "ask": words["ask"], "undo": f"{full} 취소",
            "undo_ask": f"{full}을 취소할까요?", "unseen": words["unseen"]}


def normalize_production_part(raw: Any) -> Optional[str]:
    """받은 값 하나를 공정 key 로. 빈 값은 None, 모르는 값은 조용히 버리지 않고 ``ValueError``."""
    text = str(raw or "").strip().lower()
    if not text:
        return None
    if text not in PRODUCTION_PART_KEYS:
        raise ValueError(f"알 수 없는 생산 파트예요: {text}")
    return text


def production_part_for_team(team: Optional[str], part: Optional[str]) -> Optional[str]:
    """계정에 저장할 공정. 생산팀이 아니면 None."""
    return part if team_can_hold_production_part(team) else None


def normalize_production_parts(raw: Any) -> Optional[list[str]]:
    """받은 값들을 저장할 공정 목록으로(공정 순서, 겹침 없음). 하나도 없으면 빈 목록이 아니라 None 이다. 모르는 값은 ``ValueError``."""
    values = list(raw) if isinstance(raw, (list, tuple, set, frozenset)) else [raw]
    picked = {part for part in (normalize_production_part(value) for value in values) if part}
    return [key for key in PRODUCTION_PART_KEYS if key in picked] or None


def production_part_columns(team: Optional[str], parts: Optional[list[str]]) -> tuple[Optional[list[str]], Optional[str]]:
    """저장할 두 칸 ``(production_parts, production_part)``. 옛 칸은 첫 공정이고, 생산팀이 아니면 둘 다 비운다."""
    kept = list(parts) if parts and team_can_hold_production_part(team) else None
    return kept, (kept[0] if kept else None)


def stored_production_parts(user: Any) -> tuple[str, ...]:
    """계정에 저장된 공정들(팀은 보지 않는다). 새 칸이 비었거나 첫 값이 옛 칸과 다르면 옛 칸 하나를 쓴다.

    새 코드는 늘 두 칸을 함께 쓰고 옛 코드는 옛 칸만 고치므로, 둘이 다르면 옛 칸이 나중 값이다.
    """
    legacy = getattr(user, "production_part", None)
    legacy = legacy if legacy in PRODUCTION_PART_KEYS else None
    raw = getattr(user, "production_parts", None)
    parts = tuple(key for key in PRODUCTION_PART_KEYS if isinstance(raw, (list, tuple)) and key in raw)
    if not parts or parts[0] != legacy:
        return (legacy,) if legacy else ()
    return parts


def account_production_parts(user: Any) -> tuple[str, ...]:
    """생산팀 계정이 맡은 공정들(공정 순서). 생산팀이 아니면 빈 tuple."""
    if user is None or not team_can_hold_production_part(getattr(user, "team", None)):
        return ()
    return stored_production_parts(user)


def account_production_part(user: Any) -> Optional[str]:
    """생산팀 계정이 맡은 첫 공정. 없으면 None."""
    parts = account_production_parts(user)
    return parts[0] if parts else None


def production_lead_for_team(team: Optional[str], checked: bool) -> Optional[bool]:
    """저장할 반장 칸. 생산팀이고 체크했으면 True, 아니면 None 이라 팀을 바꾸면 함께 비워진다."""
    return True if checked and team_can_hold_production_part(team) else None


def stored_production_lead(user: Any) -> bool:
    """저장된 반장 칸이 켜졌는지. 감사 기록용이라 팀은 보지 않는다."""
    return getattr(user, "production_lead", None) is True


def account_production_lead(user: Any) -> bool:
    """생산팀이고 반장 칸이 켜졌는지. 활성인지와 역할은 :mod:`part_access` 가 함께 본다."""
    return user is not None and team_can_hold_production_part(getattr(user, "team", None)) and stored_production_lead(user)


def pen_account_eligible(team: Optional[str], role: Optional[str]) -> bool:
    """펜 기록 칸을 가질 수 있는 계정인지 — 생산팀 또는 관리자. 반장 칸과 달리 관리자도 켤 수 있다."""
    return team_can_hold_production_part(team) or str(role or "").strip().upper() == "ADMIN"


def pen_flag_for(team: Optional[str], role: Optional[str], checked: bool) -> Optional[bool]:
    """저장할 펜 기록 칸 하나. 켰고 생산팀이나 관리자면 True, 아니면 None 이라 팀이나 역할을 바꾸면 함께 비워진다."""
    return True if checked and pen_account_eligible(team, role) else None


def _account_pen_flag(user: Any, column: str) -> bool:
    if user is None or getattr(user, column, None) is not True:
        return False
    return pen_account_eligible(getattr(user, "team", None), getattr(user, "role", None))


def account_pen_write(user: Any) -> bool:
    """'펜 기록 쓰기' 칸이 켜진 생산팀 · 관리자인지. 스위치와 쓰기 권한까지 본 판정은 ``pen_record.can_write`` 다."""
    return _account_pen_flag(user, "production_pen_write")


def account_pen_first(user: Any) -> bool:
    """'생산 기록 먼저 보기' 칸이 켜진 생산팀 · 관리자인지. 화면 판정은 ``pen_record.sees_note_first`` 다."""
    return _account_pen_flag(user, "production_pen_first")


def production_part_label(part: Optional[str]) -> Optional[str]:
    """공정 key 의 한글 이름. 모르는 값은 None."""
    return PRODUCTION_PART_LABELS.get(part or "")


def production_parts_label(parts: Any) -> Optional[str]:
    """공정 key 여럿을 "재단 · 엣지"처럼 공정 순서로 잇는다. 하나도 없으면 None."""
    labels = [PRODUCTION_PART_LABELS[key] for key in PRODUCTION_PART_KEYS if parts and key in parts]
    return " · ".join(labels) or None
