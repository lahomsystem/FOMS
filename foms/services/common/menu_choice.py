"""팀별 · 사람별 보이는 메뉴 — 열한 줄 정본과 판정 함수(설계서 docs/specs/2026-12-20-team-menu-choice_SPEC.md 3 · 5 · 6 · 8절).

주문 메뉴 열한 줄(앞 아홉 줄은 ``erp_navigation_contract.ERP_TAB_IDS``, 뒤 두 줄은 여기서 덧붙임)의 id · 차례 · 이름이 이 모듈 한
곳에 있다. 한 사람에게 보이는 줄은::

    visible_menu_ids(user) = ((팀 기본값 ∪ 사람이 더한 줄) − 사람이 뺀 줄) ∩ 권한으로 열 수 있는 줄

* 팀 기본값은 ``SystemSetting`` 한 줄(:data:`SETTINGS_KEY`)에 팀마다 "안 보이는 줄" 목록으로 둔다. 줄이 없거나 팀 열쇠가 없으면
  :data:`FIRST_TEAM_HIDDEN`(처음 기본값)을 따른다. 프로세스 안에서 30초 들고 있고, 그 줄이 쓰이면 바로 비운다.
* 사람별은 ``users.menu_choice`` = ``{"add": [...], "remove": [...]}``. NULL 이면 팀 기본값 그대로.
* 메뉴를 숨길 뿐이다. 주소로 여는 길과 서버의 권한 검사는 그대로다(권한을 넘는 줄은 :func:`allowed_menu_ids` 가 막는다).
* 영업 프리랜서(``freelancer_nav_items()``)와 협력사 계정은 이 함수 밖이다. 협력사(``partner_org_id`` 가 있음)는 ``None`` 을 돌려주고,
  프리랜서는 팀 · 역할만으로 알 수 없어(설정 줄을 읽어야 한다) 부르는 쪽이 지금처럼 프리랜서 갈래를 먼저 탄다.
* 팀을 바꿀 때 ``menu_choice`` 를 비우는 일은 여기서 하지 않는다(사용자 수정 화면이 한다).
"""
from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple, Optional

from flask import g, has_request_context
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import object_session
from sqlalchemy.orm.attributes import flag_modified

from foms.core.area import uses_new
from foms.persistence.main.db import db_session
from foms.services.common.erp_navigation_contract import ERP_TAB_IDS
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.orders.order_mutation_policy import user_can
from models import SystemSetting

__all__ = [
    "CONFLICT_MESSAGE",
    "FIRST_TEAM_HIDDEN",
    "MENU_IDS",
    "MENU_LABELS",
    "MENU_PC_LABELS",
    "MenuChoice",
    "MenuChoiceError",
    "NO_TEAM",
    "SETTINGS_KEY",
    "TEAM_KEYS",
    "allowed_menu_ids",
    "clear_cache",
    "countable_menu_ids",
    "first_default_ids",
    "normalize_choice",
    "read_choice",
    "save_team_defaults",
    "team_default_ids",
    "team_defaults_fingerprint",
    "team_defaults_snapshot",
    "team_key_of",
    "version_matches",
    "visible_menu_ids",
    "visible_menu_ids_for_current_user",
]

log = logging.getLogger(__name__)

SETTINGS_KEY = "team_menu_defaults"
#: 저장 모양 번호 — 다르면 깨진 값으로 보고 처음 기본값을 쓴다.
_VALUE_VERSION = 1

#: 정산 · 협력사 명세서 — 앞 아홉 줄(``ERP_TAB_IDS``) 뒤에 덧붙이는 두 줄.
MENU_IDS: tuple[str, ...] = (*ERP_TAB_IDS, "settlement", "partner_statements")

#: 폰 · 태블릿 이름 — 관리자 화면에서 고를 때도 이 이름을 쓴다.
MENU_LABELS: dict[str, str] = {
    "dashboard": "대시보드",
    "measurement": "실측",
    "drawing_workbench": "도면",
    "production": "생산",
    "shipment": "출고",
    "as": "AS",
    "construction": "시공",
    "completion": "완료",
    "history": "이력",
    "settlement": "정산",
    "partner_statements": "협력사 명세서",
}

#: PC 둘째 줄 이름 — 폰 · 태블릿 이름과 다른 세 줄만 적는다(나머지는 같다).
MENU_PC_LABELS: dict[str, str] = {
    "drawing_workbench": "도면작업실",
    "completion": "시공 완료",
    "history": "과거 이력 검색",
}

#: 사용자 목록 화면이 묶는 팀 열쇠(``foms.web.auth.routes.TEAMS``)와 같다.
TEAM_KEYS: tuple[str, ...] = ("CS", "SALES", "DRAWING", "PRODUCTION", "CONSTRUCTION", "SHIPMENT", "ACCOUNTING")
#: ``TEAM_KEYS`` 에 없는 팀(팀 없음 · 옛 팀 값)을 묶는 열쇠.
NO_TEAM = "_NONE"
_ALL_TEAM_KEYS: tuple[str, ...] = (*TEAM_KEYS, NO_TEAM)

#: 처음 기본값(설계서 4-3) — 팀마다 안 보이는 줄. 여기 없는 팀은 숨기는 줄이 없다.
FIRST_TEAM_HIDDEN: dict[str, tuple[str, ...]] = {
    "CONSTRUCTION": ("dashboard", "measurement", "drawing_workbench", "production", "history", "settlement",
                     "partner_statements"),
    "PRODUCTION": ("dashboard", "measurement", "history"),
}

#: 시공팀이 고를 수 없는 줄 — 서버 문(``_erp_construction_team_restrict`` · 이력 화면)이 막는다(설계서 3절).
_CONSTRUCTION_LOCKED: frozenset[str] = frozenset(
    {"dashboard", "measurement", "drawing_workbench", "history", "settlement", "partner_statements"})

#: 때에 따라 보이는 줄(팀별) — 시공팀 AS. "보이는 메뉴가 하나 이상" 검사에서는 없는 것으로 친다(설계서 8절).
_CONDITIONAL_IDS: dict[str, frozenset[str]] = {"CONSTRUCTION": frozenset({"as"})}

_MENU_ID_SET: frozenset[str] = frozenset(MENU_IDS)
_TTL_SEC = 30.0
#: ``(만료 시각, {팀: 안 보이는 줄}, 저장 줄 version)`` — 없으면 아직 안 읽음.
_STATE: Optional[tuple[float, dict[str, frozenset[str]], int]] = None
_G_MEMO = "menu_choice_visible"


class MenuChoiceError(ValueError):
    """화면에 그대로 보일 수 있는 거부 이유. ``status`` 는 HTTP 코드(409 = 그사이 다른 사람이 저장함)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class MenuChoice(NamedTuple):
    """한 사람이 따로 고른 줄 — 팀 기본값에 더한 줄과 뺀 줄."""

    add: frozenset[str]
    remove: frozenset[str]


def _ordered(ids: Iterable[str]) -> tuple[str, ...]:
    """정본 차례대로 세운 id(모르는 id 는 버린다)."""
    wanted = set(ids)
    return tuple(menu_id for menu_id in MENU_IDS if menu_id in wanted)


def _known(value: Any) -> frozenset[str]:
    """목록 값에서 아는 줄 id 만 — 목록이 아니면 빈 집합."""
    if not isinstance(value, (list, tuple, set, frozenset)):
        return frozenset()
    return frozenset(item for item in value if isinstance(item, str) and item in _MENU_ID_SET)


# --------------------------------------------------------------------------
# 팀 열쇠 · 처음 기본값
# --------------------------------------------------------------------------
def team_key_of(user: Any) -> str:
    """사용자 목록 화면이 묶는 방식 그대로 — ``user.team`` 이 아는 팀이면 그 팀, 아니면 :data:`NO_TEAM`.

    글자를 다듬지 않는다(앞뒤 빈칸 · 대소문자 그대로 견준다). 템플릿 · ``inject_menu`` · 시공팀 판정 · 사용자 목록이 모두 날것으로 견주므로,
    여기서만 빈칸을 떼면 같은 사람이 화면마다 다른 팀이 된다.
    """
    if uses_new("frame"):
        from foms.areas.frame import menu_items
        return menu_items.team_key_of(user)
    team = str(getattr(user, "team", None) or "")
    return team if team in TEAM_KEYS else NO_TEAM


def countable_menu_ids(team_key: str, ids: Iterable[str]) -> frozenset[str]:
    """"보이는 메뉴가 하나 이상" 검사에서 세는 줄 — 때에 따라 보이는 줄(시공팀 AS)은 뺀다."""
    if uses_new("frame"):
        from foms.areas.frame import menu_items
        return menu_items.countable_menu_ids(team_key, ids)
    return frozenset(ids) - _CONDITIONAL_IDS.get(team_key, frozenset())


def first_default_ids(team_key: str) -> tuple[str, ...]:
    """그 팀의 처음 기본값(열한 줄 − 처음에 안 보이는 줄), 정본 차례."""
    if uses_new("frame"):
        from foms.areas.frame import menu_items
        return menu_items.first_default_ids(team_key)
    hidden = set(FIRST_TEAM_HIDDEN.get(team_key, ()))
    return tuple(menu_id for menu_id in MENU_IDS if menu_id not in hidden)


# --------------------------------------------------------------------------
# 팀 기본값 읽기(30초 기억)
# --------------------------------------------------------------------------
def _parse_defaults(value: Any) -> dict[str, frozenset[str]]:
    """저장 값 → ``{팀: 안 보이는 줄}``. 모르는 팀 · 모르는 id 는 버리고, 깨진 값(또는 깨진 팀 칸)은 그 몫을 비워 처음 기본값을 쓰게 한다."""
    if not isinstance(value, dict) or value.get("v") != _VALUE_VERSION or not isinstance(value.get("teams"), dict):
        return {}
    out: dict[str, frozenset[str]] = {}
    for team, entry in value["teams"].items():
        if team in _ALL_TEAM_KEYS and isinstance(entry, dict) and isinstance(entry.get("hidden"), list):
            out[team] = _known(entry["hidden"])
    return out


def _read_state(now: float) -> tuple[float, dict[str, frozenset[str]], int]:
    """DB 에서 팀 기본값 줄을 읽어 새 기억을 만든다. 읽기에 실패하면 처음 기본값으로 가되 기억하지 않는다(다음에 다시 시도)."""
    try:
        with db_session.no_autoflush:  # 메뉴를 그리다 요청이 아직 안 보낸 변경을 밀어 넣지 않는다(읽기만)
            row = (db_session.query(SystemSetting.setting_value, SystemSetting.version)
                   .filter(SystemSetting.setting_key == SETTINGS_KEY).first())
    except SQLAlchemyError:
        log.warning("팀 기본 메뉴 읽기 실패 — 처음 기본값으로 그린다", exc_info=True)
        return 0.0, {}, 0
    if row is None:
        return now + _TTL_SEC, {}, 0
    parsed = _parse_defaults(row[0])
    if not parsed and row[0] is not None:
        log.warning("팀 기본 메뉴 저장 값이 깨졌다 — 처음 기본값으로 그린다")
    return now + _TTL_SEC, parsed, int(row[1] or 1)


def _state() -> tuple[float, dict[str, frozenset[str]], int]:
    """30초 안이면 들고 있는 값, 아니면 새로 읽은 값."""
    global _STATE
    now = time.monotonic()
    state = _STATE
    if state is not None and state[0] > now:
        return state
    state = _read_state(now)
    if state[0] > 0:
        _STATE = state
    return state


def clear_cache() -> None:
    """들고 있는 팀 기본값을 비운다(저장 · 시험용)."""
    global _STATE
    if uses_new("frame"):
        from foms.areas.frame import menu
        menu.clear_cache()
    _STATE = None


def team_defaults_fingerprint() -> str:
    """팀 기본값이 바뀌면 달라지는 짧은 글(저장 줄 version, 줄이 없으면 ``"0"``) — 조각 캐시 열쇠에 넣는 재료."""
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.team_defaults_fingerprint()
    return str(_state()[2])


def team_default_ids(team_key: str) -> tuple[str, ...]:
    """그 팀의 지금 기본값(열한 줄 − 안 보이는 줄), 정본 차례. 저장 값이 없으면 처음 기본값."""
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.team_default_ids(team_key)
    stored = _state()[1].get(team_key)
    if stored is None:
        return first_default_ids(team_key)
    return tuple(menu_id for menu_id in MENU_IDS if menu_id not in stored)


def team_defaults_snapshot() -> tuple[int, dict[str, tuple[str, ...]]]:
    """``(저장 줄 version, {팀 열쇠: 안 보이는 줄})`` — 팀 여덟 곳 모두, 저장이 없는 팀은 처음 기본값. 화면이 읽는다."""
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.team_defaults_snapshot()
    _until, stored, version = _state()
    hidden = {team: _ordered(stored[team]) if team in stored else _ordered(FIRST_TEAM_HIDDEN.get(team, ()))
              for team in _ALL_TEAM_KEYS}
    return version, hidden


# 팀 기본값 줄이 쓰이면(같은 프로세스) 기억을 바로 비운다 — 다른 프로세스는 30초 안에 따라온다.
def _is_defaults_row(target: Any) -> bool:
    return getattr(target, "setting_key", None) == SETTINGS_KEY


#: 세션이 팀 기본값 줄을 건드렸다는 표지(``session.info`` 열쇠) — 그 세션이 되돌려질 때만 기억을 비운다.
_WROTE_KEY = "menu_choice_wrote_defaults"


def _mark_written(target: Any) -> None:
    session = object_session(target)
    if session is not None:
        session.info[_WROTE_KEY] = True


def _on_row_written(mapper, connection, target) -> None:  # noqa: ARG001 - SQLAlchemy 서명
    if _is_defaults_row(target):
        _mark_written(target)
        clear_cache()


def _on_value_changed(target, *_args) -> None:
    if _is_defaults_row(target):
        _mark_written(target)
        clear_cache()


def _on_session_commit(session) -> None:
    """커밋이 끝나면 한 번 더 비운다(쓰는 중에 다른 요청이 옛 값을 다시 들고 있었을 수 있다). 표지는 내린다."""
    if session.info.pop(_WROTE_KEY, False):
        clear_cache()


def _on_session_rollback(session, previous_transaction=None) -> None:  # noqa: ARG001
    """팀 기본값 줄을 건드린 세션이 되돌려질 때만 비운다 — 관계없는 세션의 되돌림은 30초 기억을 건드리지 않는다."""
    if session.info.pop(_WROTE_KEY, False):
        clear_cache()


for _row_event in ("after_insert", "after_update", "after_delete"):
    event.listen(SystemSetting, _row_event, _on_row_written)
event.listen(SystemSetting.setting_value, "set", _on_value_changed)
event.listen(SystemSetting.setting_value, "modified", _on_value_changed)
event.listen(db_session, "after_commit", _on_session_commit)
event.listen(db_session, "after_soft_rollback", _on_session_rollback)


# --------------------------------------------------------------------------
# 사람별 고른 줄
# --------------------------------------------------------------------------
def read_choice(user: Any) -> MenuChoice:
    """이 사람이 따로 고른 줄 — 칸이 비었거나 꼴이 이상하면 둘 다 빈 집합, 모르는 id 는 버린다."""
    if uses_new("frame"):
        from foms.areas.frame import menu_items
        return menu_items.read_choice(user)
    raw = getattr(user, "menu_choice", None)
    if not isinstance(raw, dict):
        return MenuChoice(frozenset(), frozenset())
    return MenuChoice(_known(raw.get("add")), _known(raw.get("remove")))


def normalize_choice(add: Iterable[Any], remove: Iterable[Any], *,
                     team_hidden: Optional[Iterable[str]] = None) -> Optional[dict[str, list[str]]]:
    """저장할 값 — 아는 id 만 정본 차례로. 팀 기본값과 다른 게 없으면 ``None``(칸을 비운다 = 팀 기본값 그대로).

    ``team_hidden`` 을 주면(그 팀의 안 보이는 줄) 팀 기본값과 같은 더함 · 뺌은 버린다: 이미 보이는 줄을 더하거나, 이미 안 보이는
    줄을 빼는 것은 차이가 아니다. 같은 id 가 더함 · 뺌에 함께 있으면 뺌이 이긴다(판정식과 같다).
    """
    if uses_new("frame"):
        from foms.areas.frame import menu_items
        return menu_items.normalize_choice(add, remove, team_hidden=team_hidden)
    added, removed = _known(list(add or ())), _known(list(remove or ()))
    added -= removed
    if team_hidden is not None:
        hidden = set(team_hidden)
        added &= hidden
        removed -= hidden
    if not added and not removed:
        return None
    return {"add": list(_ordered(added)), "remove": list(_ordered(removed))}


# --------------------------------------------------------------------------
# 판정
# --------------------------------------------------------------------------
def allowed_menu_ids(user: Any) -> frozenset[str]:
    """권한으로 열 수 있는 줄 — 지금 코드의 권한 조건 그대로(설계서 3절). 메뉴 설정은 이 집합을 넘지 못한다.

    * 정산 · 협력사 명세서는 정책 ``SETTLEMENT_DASHBOARD_READ`` · ``PARTNER_STATEMENT`` 이 열어 줄 때만.
    * 시공팀은 서버가 막는 여섯 줄(:data:`_CONSTRUCTION_LOCKED`)을 못 고르고, AS 는 :func:`account_sees_as_tab` 이 참일 때만.
    """
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.allowed_menu_ids(user)
    allowed = set(MENU_IDS)
    if team_key_of(user) == "CONSTRUCTION":
        allowed -= _CONSTRUCTION_LOCKED
        if not account_sees_as_tab(user):
            allowed.discard("as")
    if not user_can("SETTLEMENT_DASHBOARD_READ", user):
        allowed.discard("settlement")
    if not user_can("PARTNER_STATEMENT", user):
        allowed.discard("partner_statements")
    return frozenset(allowed)


def _choice_signature(user: Any, team_key: str) -> tuple[Any, ...]:
    """요청 기억이 아직 맞는지 가리는 표 — 같은 사람이어도 팀 · 역할 · 권한을 가르는 칸 · 고른 줄 · 팀 기본값 version 이 달라지면 다시 센다.

    ``allowed_menu_ids`` 가 읽는 칸(팀 글 · 역할 · 켜짐 여부 · AS 담당)을 모두 넣는다. 같은 id 의 다른 사용자 객체(전환 · 시험)가 앞 판정을 물려받지 않게.
    """
    raw = getattr(user, "menu_choice", None)
    return (team_key, getattr(user, "team", None), getattr(user, "role", None), getattr(user, "is_active", None),
            getattr(user, "as_installer", None),
            json.dumps(raw, sort_keys=True, ensure_ascii=False, default=str), team_defaults_fingerprint())


def _compute_visible(user: Any, team_key: str) -> tuple[str, ...]:
    """판정식 한 번 — 결과가 비면 그 팀의 처음 기본값 ∩ 권한으로 돌아가고 경고 한 줄을 남긴다(설계서 8절)."""
    allowed = allowed_menu_ids(user)
    choice = read_choice(user)
    chosen = ((set(team_default_ids(team_key)) | choice.add) - choice.remove) & allowed
    if not chosen:
        log.warning("보이는 메뉴가 비어 처음 기본값으로 그린다 (user_id=%s, team=%s)", getattr(user, "id", None), team_key)
        chosen = set(first_default_ids(team_key)) & allowed
    return _ordered(chosen)


def visible_menu_ids(user: Any) -> Optional[tuple[str, ...]]:
    """이 사람에게 보이는 줄 — 정본 차례대로 선 id. 사용자가 없거나 협력사 계정이면 ``None``(이 함수 밖).

    요청 하나 안에서는 ``flask.g`` 에 한 번만 센다(사람 · 팀 · 고른 줄 · 팀 기본값 version 이 그대로일 때). 사람별 값은 이미 읽은
    사용자 줄에 있어 쿼리가 늘지 않고, 팀 기본값은 30초 기억이다.
    """
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.visible_menu_ids(user)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        return None
    team_key = team_key_of(user)
    if not has_request_context():
        return _compute_visible(user, team_key)
    user_id, signature = getattr(user, "id", None), _choice_signature(user, team_key)
    memo = g.get(_G_MEMO)
    if memo is not None and memo[0] == user_id and memo[1] == signature:
        return memo[2]
    value = _compute_visible(user, team_key)
    setattr(g, _G_MEMO, (user_id, signature, value))
    return value


def visible_menu_ids_for_current_user() -> Optional[tuple[str, ...]]:
    """템플릿용 — 지금 로그인한 사람(``g.current_user``)의 :func:`visible_menu_ids`."""
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.visible_menu_ids_for_current_user()
    return visible_menu_ids(getattr(g, "current_user", None))


# --------------------------------------------------------------------------
# 팀 기본값 저장
# --------------------------------------------------------------------------
def _row(db: Any, *, lock: bool = False) -> Optional[SystemSetting]:
    query = db.query(SystemSetting).filter(SystemSetting.setting_key == SETTINGS_KEY)
    return (query.with_for_update() if lock else query).first()


def _clean_hidden(hidden_by_team: Mapping[str, Iterable[str]]) -> dict[str, list[str]]:
    """저장하려는 ``{팀: 안 보이는 줄}`` 을 검사하고 정본 차례로 정리한다. 모르는 팀 · 모르는 줄은 거절한다."""
    if not isinstance(hidden_by_team, Mapping):
        raise MenuChoiceError("팀 기본 메뉴 모양이 맞지 않아요.")
    out: dict[str, list[str]] = {}
    for team, hidden in hidden_by_team.items():
        if team not in _ALL_TEAM_KEYS:
            raise MenuChoiceError(f"알 수 없는 팀입니다: {team}")
        if isinstance(hidden, (str, bytes)) or not isinstance(hidden, Iterable):
            raise MenuChoiceError("팀 기본 메뉴 모양이 맞지 않아요.")
        items = list(hidden)
        unknown = [item for item in items if item not in _MENU_ID_SET]
        if unknown:
            raise MenuChoiceError(f"알 수 없는 메뉴입니다: {unknown[0]}")
        out[team] = list(_ordered(items))
    return out


CONFLICT_MESSAGE = "그사이 다른 사람이 팀 기본 메뉴를 저장했습니다. 화면을 새로 고친 뒤 다시 해 주세요."


def version_matches(base_version: Any, current: int) -> bool:
    """화면이 읽을 때 본 version 이 지금 저장 줄의 version 과 같은지(숫자가 아니거나 참거짓 값이면 다르다)."""
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.version_matches(base_version, current)
    if isinstance(base_version, bool):
        return False
    try:
        return int(base_version) == int(current)
    except (TypeError, ValueError):
        return False


def save_team_defaults(db: Any, hidden_by_team: Mapping[str, Iterable[str]], *,
                       base_version: Any) -> tuple[int, dict[str, Any]]:
    """팀 기본값을 저장한다 → ``(새 version, 저장한 값)``. 커밋은 부르는 쪽.

    ``hidden_by_team`` 에 든 팀만 바꾸고 나머지 팀의 저장 값은 그대로 둔다. ``base_version`` 은 화면이 읽을 때 본 version(줄이
    없던 때는 0). 줄을 ``FOR UPDATE`` 로 잡고 지금 version 과 다르면 409 를 던진다(``installer_pay.settings`` 와 같은 틀).
    """
    if uses_new("frame"):
        from foms.areas.frame import menu
        return menu.save_team_defaults(db, hidden_by_team, base_version=base_version)
    cleaned = _clean_hidden(hidden_by_team)
    row = _row(db, lock=True)
    current = int(row.version or 1) if row is not None else 0
    if not version_matches(base_version, current):
        raise MenuChoiceError(CONFLICT_MESSAGE, 409)
    teams = {team: {"hidden": list(_ordered(hidden))}
             for team, hidden in _parse_defaults(row.setting_value if row else None).items()}
    teams.update({team: {"hidden": hidden} for team, hidden in cleaned.items()})
    value: dict[str, Any] = {"v": _VALUE_VERSION, "teams": teams}
    if row is None:
        row = SystemSetting(setting_key=SETTINGS_KEY, description="팀별 기본 메뉴(안 보이는 줄)", version=1)
        db.add(row)
    else:
        row.version = current + 1
    row.setting_value = value
    flag_modified(row, "setting_value")
    try:
        db.flush()
    except IntegrityError as exc:
        # 줄이 아직 없을 때 둘이 동시에 처음 저장하면 FOR UPDATE 가 잡을 줄이 없어 둘 다 여기까지 온다 — 늦은 쪽은 version 이 어긋난 것과 같다.
        db.rollback()
        clear_cache()
        raise MenuChoiceError(CONFLICT_MESSAGE, 409) from exc
    clear_cache()
    return int(row.version), value
