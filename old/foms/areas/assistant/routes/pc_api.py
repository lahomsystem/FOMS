"""PC 에서 도는 반복이 비상 정지를 읽는 주소. 로그인 대신 나눠 가진 열쇠로 들어온다."""

from __future__ import annotations

import hmac
import logging
import time
from typing import Any, Callable, Optional

from flask import jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.turns import read_switch
from foms.core.db import get_db
from foms.core.settings import env_text
from foms.core.threads import Lock

logger = logging.getLogger("foms.api.cs_agent_pc")

#: PC 반복과 나눠 가진 열쇠(값은 web env 에만 — 저장소에 두지 않는다).
TOKEN_ENV = "FOMS_CS_PC_SWITCH_TOKEN"
SWITCH_HEADER = "X-FOMS-CS-PC-TOKEN"

#: 서버 열쇠의 가장 짧은 길이(글자) — 이보다 짧으면 맞혀 보기에 약해 설정 미비로 보고 길을 닫는다.
MIN_TOKEN_LENGTH = 32

#: 같은 경고를 한 줄로 묶는 창(초).
WARN_WINDOW_SECONDS = 60.0
_CLOSED = "PC 스위치 길이 꺼져 있습니다."


class LogBundle:
    """같은 경고를 창마다 한 줄로 묶는다 — 창의 첫 번은 바로 남기고, 창 안의 나머지는 세었다가 다음 줄에 싣는다."""

    def __init__(self, window_s: float = WARN_WINDOW_SECONDS, clock: Callable[[], float] = time.monotonic) -> None:
        """창 길이와 시계(시험은 가짜 시계)."""
        self.window_s, self.clock = window_s, clock
        self._lock = Lock()
        self._last: dict[str, float] = {}
        self._held: dict[str, int] = {}

    def due(self, key: str) -> Optional[int]:
        """지금 한 줄을 남길 차례면 그사이 묶은 수(0 이상), 아니면 ``None``(세기만 한다)."""
        now = self.clock()
        with self._lock:
            last = self._last.get(key)
            if last is not None and now - last < self.window_s:
                self._held[key] = self._held.get(key, 0) + 1
                return None
            self._last[key] = now
            return self._held.pop(key, 0)


_WARNINGS = LogBundle()


def _warn(key: str, message: str, *args: Any) -> None:
    """묶어서 경고 — 창의 첫 번만 남기고 그사이 묶은 수(``suppressed``)를 붙인다."""
    held = _WARNINGS.due(key)
    if held is not None:
        logger.warning(message + " suppressed=%d", *args, held)


def _reply(payload: dict[str, Any], status: int = 200) -> Any:
    """JSON 응답 — 캐시하지 않는다."""
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _token_ok(given: str, expected: str) -> bool:
    """열쇠 비교(상수 시간 — 글자를 바이트로 바꿔 견준다. 글자가 아스키가 아니어도 오류 없이 틀림)."""
    return hmac.compare_digest(given.strip().encode("utf-8"), expected.encode("utf-8"))


def _stopped() -> bool:
    """감시 루프 비상 정지인가 — 줄을 못 읽으면 정지로 본다(닫힌 쪽). 읽기 트랜잭션은 닫는다."""
    session = get_db()
    try:
        running = read_switch(session)
        session.rollback()  # 읽기만 했다 — 트랜잭션을 닫는다
        return not running
    except SQLAlchemyError:
        logger.warning("[CS PC] 비상 정지 값을 못 읽어 정지로 알린다")
        _discard(session)
        return True


def _discard(session: Any) -> None:
    """읽다 실패한 트랜잭션을 버린다 — 버리기마저 실패하면 남기고 넘어간다(답은 이미 정지다)."""
    try:
        session.rollback()
    except SQLAlchemyError:
        logger.warning("[CS PC] 읽기 실패 뒤 되돌리기도 실패했다 — 요청 끝에서 세션을 닫는다")


def cs_agent_pc_switch() -> Any:
    """PC 반복용 비상 정지 읽기 — 503(열쇠 env 없음 · 짧음) · 401(열쇠 틀림) · 429(IP 한도) · 200 ``{"stop": bool}``."""
    expected = env_text(TOKEN_ENV)
    if len(expected) < MIN_TOKEN_LENGTH:
        if expected:  # 열쇠는 넣었는데 짧다 — 설정 미비(길이 · 글은 싣지 않는다)
            _warn("short", "CS_PC_SWITCH_KEY_SHORT min=%d", MIN_TOKEN_LENGTH)
        return _reply({"success": False, "data": None, "error": _CLOSED}, 503)
    if not _token_ok(request.headers.get(SWITCH_HEADER) or "", expected):
        _warn("denied", "CS_PC_SWITCH_DENIED ip=%s", request.remote_addr)
        return _reply({"success": False, "data": None, "error": "열쇠가 맞지 않습니다."}, 401)
    return _reply({"success": True, "data": {"stop": _stopped()}, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_agent_pc.cs_agent_pc_switch": cs_agent_pc_switch,
}
