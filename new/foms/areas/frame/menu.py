"""이 사람에게 보이는 메뉴를 고르고, 팀 기본값을 읽고 저장한다."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable, Mapping
from typing import Any, Optional

from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from foms.areas.frame.menu_items import (
    FIRST_TEAM_HIDDEN,
    MENU_IDS,
    _ALL_TEAM_KEYS,
    _CONSTRUCTION_LOCKED,
    _MENU_ID_SET,
    _known,
    _ordered,
    first_default_ids,
    read_choice,
    team_key_of,
)
from foms.core.auth import current_user
from foms.core.memo import once_per_request
from foms.core.settings import SettingConflictError, locked_setting, saved_setting, write_setting
from foms.persistence.main.db import db_session
from foms.services.common import menu_choice as old_menu  # 서로 부르므로 모듈째 가져온다
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.orders.order_mutation_policy import user_can

log = logging.getLogger("foms.services.common.menu_choice")
SETTINGS_KEY = "team_menu_defaults"
#: 저장한 값의 꼴 번호. 다르면 깨진 값으로 보고 처음 기본값을 쓴다.
_VALUE_VERSION = 1
_TTL_SEC = 30.0
# 옛 코드와 함께 돌아도 서로의 기억과 표시를 가져가지 않게 이름을 따로 쓴다.
_REQUEST_MEMO = "frame.menu_visible"
#: 세션이 팀 기본값 줄을 건드렸다는 표시(``session.info`` 열쇠).
_WROTE_KEY = "frame_menu_wrote_defaults"


class _Remembered:
    """읽어 둔 팀 기본값: ``(만료 시각, {팀: 안 보이는 줄}, 저장 줄 version)``. 아직 안 읽었으면 ``None``."""

    state: Optional[tuple[float, dict[str, frozenset[str]], int]] = None


# --------------------------------------------------------------------------
# 팀 기본값 읽기(30초 기억)
# --------------------------------------------------------------------------
def _parse_defaults(value: Any) -> dict[str, frozenset[str]]:
    """저장한 값을 ``{팀: 안 보이는 줄}`` 로 읽는다. 모르는 팀 · id 는 버리고, 깨진 값이나 팀 칸은 비워 처음 기본값을 쓰게 한다."""
    if not isinstance(value, dict) or value.get("v") != _VALUE_VERSION or not isinstance(value.get("teams"), dict):
        return {}
    out: dict[str, frozenset[str]] = {}
    for team, entry in value["teams"].items():
        if team in _ALL_TEAM_KEYS and isinstance(entry, dict) and isinstance(entry.get("hidden"), list):
            out[team] = _known(entry["hidden"])
    return out


def _read_state(now: float) -> tuple[float, dict[str, frozenset[str]], int]:
    """DB 에서 팀 기본값 줄을 읽는다. 읽지 못하면 처음 기본값으로 가되 기억하지 않아 다음에 다시 읽는다."""
    try:
        with db_session.no_autoflush:  # 메뉴를 그리다 요청이 아직 안 보낸 변경을 밀어 넣지 않는다(읽기만)
            saved = saved_setting(db_session, SETTINGS_KEY)
    except SQLAlchemyError:
        log.warning("팀 기본 메뉴 읽기 실패 — 처음 기본값으로 그린다", exc_info=True)
        return 0.0, {}, 0
    parsed = _parse_defaults(saved.value)
    if not parsed and saved.value is not None:
        log.warning("팀 기본 메뉴 저장 값이 깨졌다 — 처음 기본값으로 그린다")
    return now + _TTL_SEC, parsed, saved.version


def _state() -> tuple[float, dict[str, frozenset[str]], int]:
    """30초 안이면 들고 있는 값, 아니면 새로 읽은 값."""
    now = time.monotonic()
    state = _Remembered.state
    if state is not None and state[0] > now:
        return state
    state = _read_state(now)
    if state[0] > 0:
        _Remembered.state = state
    return state


def clear_cache() -> None:
    """들고 있는 팀 기본값을 비운다(저장 · 시험용)."""
    _Remembered.state = None


def team_defaults_fingerprint() -> str:
    """팀 기본값이 바뀌면 달라지는 짧은 글(저장 줄 version, 없으면 ``"0"``). 화면 조각 캐시 열쇠에 넣는다."""
    return str(_state()[2])


def team_default_ids(team_key: str) -> tuple[str, ...]:
    """그 팀의 지금 기본값(열한 줄에서 안 보이는 줄을 뺀 것). 저장한 값이 없으면 처음 기본값."""
    stored = _state()[1].get(team_key)
    if stored is None:
        return first_default_ids(team_key)
    return tuple(menu_id for menu_id in MENU_IDS if menu_id not in stored)


def team_defaults_snapshot() -> tuple[int, dict[str, tuple[str, ...]]]:
    """``(저장 줄 version, {팀 열쇠: 안 보이는 줄})`` 을 팀 여덟 곳 모두 돌려준다. 저장이 없는 팀은 처음 기본값."""
    _until, stored, version = _state()
    hidden = {team: _ordered(stored[team]) if team in stored else _ordered(FIRST_TEAM_HIDDEN.get(team, ()))
              for team in _ALL_TEAM_KEYS}
    return version, hidden


# 팀 기본값 줄이 쓰이면 이 프로세스의 기억은 바로 비운다. 다른 프로세스는 30초 안에 따라온다.
def _is_defaults_row(target: Any) -> bool:
    return getattr(target, "setting_key", None) == SETTINGS_KEY


def _on_flush(session, _context) -> None:
    if any(_is_defaults_row(target) for target in (*session.new, *session.dirty, *session.deleted)):
        session.info[_WROTE_KEY] = True
        clear_cache()


def _on_session_commit(session) -> None:
    """커밋이 끝나면 한 번 더 비운다. 쓰는 동안 다른 요청이 옛 값을 다시 읽었을 수 있다."""
    if session.info.get(_WROTE_KEY):
        clear_cache()
        # 새 줄은 저장점 안에서 넣어서, 저장점이 끝날 때도 여기로 온다. 표시는 진짜 커밋 때만 지운다.
        if not session.in_nested_transaction():
            del session.info[_WROTE_KEY]


def _on_session_rollback(session, previous_transaction=None) -> None:  # noqa: ARG001 — SQLAlchemy 가 주는 인자를 모두 받아야 한다
    """팀 기본값 줄을 건드린 세션을 되돌릴 때만 비운다."""
    if session.info.pop(_WROTE_KEY, False):
        clear_cache()


def _watch_defaults_row() -> None:
    event.listen(Session, "after_flush", _on_flush)
    event.listen(db_session, "after_commit", _on_session_commit)
    event.listen(db_session, "after_soft_rollback", _on_session_rollback)


_watch_defaults_row()


# --------------------------------------------------------------------------
# 판정
# --------------------------------------------------------------------------
def allowed_menu_ids(user: Any) -> frozenset[str]:
    """권한으로 열 수 있는 줄. 메뉴 설정은 이 집합을 넘지 못한다.

    * 정산 · 협력사 명세서는 정책 ``SETTLEMENT_DASHBOARD_READ`` · ``PARTNER_STATEMENT`` 이 열어 줄 때만.
    * 시공팀은 서버가 막는 여섯 줄(:data:`_CONSTRUCTION_LOCKED`)을 못 고르고, AS 는 :func:`account_sees_as_tab` 이 참일 때만.
    """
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
    """요청 안에서 기억한 값이 아직 맞는지 가리는 값.

    :func:`allowed_menu_ids` 가 읽는 칸을 모두 넣는다. id 가 같은 다른 사용자 객체가 앞의 판정을 물려받지 않게.
    """
    raw = getattr(user, "menu_choice", None)
    return (team_key, getattr(user, "team", None), getattr(user, "role", None), getattr(user, "is_active", None),
            getattr(user, "as_installer", None),
            json.dumps(raw, sort_keys=True, ensure_ascii=False, default=str), team_defaults_fingerprint())


def _compute_visible(user: Any, team_key: str) -> tuple[str, ...]:
    """보이는 줄을 한 번 센다. 하나도 없으면 그 팀의 처음 기본값 가운데 열 수 있는 줄로 돌아가고 경고를 남긴다."""
    allowed = allowed_menu_ids(user)
    choice = read_choice(user)
    chosen = ((set(team_default_ids(team_key)) | choice.add) - choice.remove) & allowed
    if not chosen:
        log.warning("보이는 메뉴가 비어 처음 기본값으로 그린다 (user_id=%s, team=%s)", getattr(user, "id", None), team_key)
        chosen = set(first_default_ids(team_key)) & allowed
    return _ordered(chosen)


def visible_menu_ids(user: Any) -> Optional[tuple[str, ...]]:
    """이 사람에게 보이는 줄의 id. 사용자가 없거나 협력사 계정이면 ``None``(여기서 정하지 않는다).

    요청 하나에서는 한 번만 센다. 사람이 고른 값은 이미 읽은 사용자 줄에 있고 팀 기본값은 30초 기억해 두어 쿼리가 늘지 않는다.
    """
    if user is None or getattr(user, "partner_org_id", None) is not None:
        return None
    team_key = team_key_of(user)
    # 요청 밖에서는 늘 빈 그릇을 받아 매번 다시 센다.
    memo: dict[str, tuple[Any, ...]] = once_per_request(_REQUEST_MEMO, dict)
    user_id, signature = getattr(user, "id", None), _choice_signature(user, team_key)
    last = memo.get("last")
    if last is not None and last[0] == user_id and last[1] == signature:
        return last[2]
    value = _compute_visible(user, team_key)
    memo["last"] = (user_id, signature, value)
    return value


def visible_menu_ids_for_current_user() -> Optional[tuple[str, ...]]:
    """템플릿에서 쓴다. 지금 로그인한 사람의 :func:`visible_menu_ids`."""
    return visible_menu_ids(current_user())


# --------------------------------------------------------------------------
# 팀 기본값 저장
# --------------------------------------------------------------------------
def _clean_hidden(hidden_by_team: Mapping[str, Iterable[str]]) -> dict[str, list[str]]:
    """저장하려는 ``{팀: 안 보이는 줄}`` 을 검사하고 메뉴 차례로 정리한다. 모르는 팀이나 줄은 거절한다."""
    if not isinstance(hidden_by_team, Mapping):
        raise old_menu.MenuChoiceError("팀 기본 메뉴 모양이 맞지 않아요.")
    out: dict[str, list[str]] = {}
    for team, hidden in hidden_by_team.items():
        if team not in _ALL_TEAM_KEYS:
            raise old_menu.MenuChoiceError(f"알 수 없는 팀입니다: {team}")
        if isinstance(hidden, (str, bytes)) or not isinstance(hidden, Iterable):
            raise old_menu.MenuChoiceError("팀 기본 메뉴 모양이 맞지 않아요.")
        items = list(hidden)
        unknown = [item for item in items if item not in _MENU_ID_SET]
        if unknown:
            raise old_menu.MenuChoiceError(f"알 수 없는 메뉴입니다: {unknown[0]}")
        out[team] = list(_ordered(items))
    return out


CONFLICT_MESSAGE = "그사이 다른 사람이 팀 기본 메뉴를 저장했습니다. 화면을 새로 고친 뒤 다시 해 주세요."


def version_matches(base_version: Any, current: int) -> bool:
    """화면이 읽을 때 본 version 이 지금 version 과 같은지. 숫자가 아니거나 참거짓 값이면 다르다고 본다."""
    if isinstance(base_version, bool):
        return False
    try:
        return int(base_version) == int(current)
    except (TypeError, ValueError):
        return False


def save_team_defaults(db: Any, hidden_by_team: Mapping[str, Iterable[str]], *,
                       base_version: Any) -> tuple[int, dict[str, Any]]:
    """팀 기본값을 저장하고 ``(새 version, 저장한 값)`` 을 돌려준다. 커밋은 부르는 쪽이 한다.

    ``hidden_by_team`` 에 든 팀만 바꾼다. ``base_version`` 은 화면이 읽을 때 본 version(줄이 없었으면 0)이다.
    줄을 잠그고, 그 version 이 지금과 다르면 409 를 던진다.
    """
    cleaned = _clean_hidden(hidden_by_team)
    saved = locked_setting(db, SETTINGS_KEY)
    current = saved.version
    if not version_matches(base_version, current):
        raise old_menu.MenuChoiceError(CONFLICT_MESSAGE, 409)
    teams = {team: {"hidden": list(_ordered(hidden))} for team, hidden in _parse_defaults(saved.value).items()}
    teams.update({team: {"hidden": hidden} for team, hidden in cleaned.items()})
    value: dict[str, Any] = {"v": _VALUE_VERSION, "teams": teams}
    try:
        write_setting(db, SETTINGS_KEY, value, expected_version=current, description="팀별 기본 메뉴(안 보이는 줄)")
    except SettingConflictError as exc:
        # 처음 저장을 둘이 함께 하면 늦은 쪽은 version 이 어긋난 것과 같다.
        db.rollback()
        clear_cache()
        raise old_menu.MenuChoiceError(CONFLICT_MESSAGE, 409) from exc
    clear_cache()
    return current + 1, value
