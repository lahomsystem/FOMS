"""시험 서버에서 실제 손님 번호로 카톡·문자가 나가지 않게 막는 곳.

SOLAPI 로 실제 요청을 보내는 두 함수(:mod:`foms.services.kakao_alimtalk` 의 ``_solapi_send`` ·
``_solapi_send_text``)가 보내기 직전에 :func:`ensure_recipient_allowed` 를 부른다. 손 발송·자동 발송이
모두 이 두 함수를 지난다.

* 시험 서버(``FOMS-DEV`` 또는 ``FOMS_ENV=staging``)는 env :data:`ALLOWLIST_ENV` 에 적은 번호로만 보낸다.
  env 가 없으면 아무 데도 보내지 않는다.
* 그 밖의 곳은 env 가 있을 때만 그 번호로 좁히고, 없으면 그대로 보낸다(운영).
"""

from __future__ import annotations

import logging
import os
import re

from foms.platform.sentry_setup import resolve_environment

__all__ = ["ALLOWLIST_ENV", "BLOCKED_ERROR_CODE", "OutboundMessageBlocked", "ensure_recipient_allowed"]

logger = logging.getLogger(__name__)

#: 시험 발송을 받을 번호 목록(쉼표로 구분). 실제 번호는 Railway 변수에만 넣는다(저장소는 PUBLIC).
ALLOWLIST_ENV = "FOMS_OUTBOUND_MSG_ALLOWLIST"
#: 막은 발송의 이력 error 코드. 재시도 대상이 아니다.
BLOCKED_ERROR_CODE = "test_server_blocked"


class OutboundMessageBlocked(Exception):
    """허용 목록에 없는 번호라 보내지 않았다(벤더 요청 0회). 메시지에 번호 전체를 담지 않는다."""


def _digits(value: str) -> str:
    """숫자만 남긴다(``010-0000-0000`` → ``01000000000``)."""
    return re.sub(r"\D", "", value or "")


def _is_test_server() -> bool:
    """시험 서버인가.

    Railway 환경 이름은 스테이징도 ``production`` 이라 프로젝트 이름으로 가른다. 스테이징에 ``FOMS_ENV`` 가
    잘못 남아 있어도 ``-DEV`` 프로젝트면 시험 서버다.
    """
    project = (os.environ.get("RAILWAY_PROJECT_NAME") or "").strip().upper()
    return project.endswith("-DEV") or resolve_environment() == "staging"


def ensure_recipient_allowed(to: str) -> None:
    """이 번호로 실제 발송해도 되는지 확인한다.

    Args:
        to: 수신 휴대폰 번호(하이픈이 섞여도 된다).

    Raises:
        OutboundMessageBlocked: 발송을 좁히는 곳인데 번호가 허용 목록에 없다.
    """
    raw = os.environ.get(ALLOWLIST_ENV)
    if raw is None and not _is_test_server():
        return
    allowed = {_digits(part) for part in (raw or "").split(",")} - {""}
    number = _digits(to)
    if number in allowed:
        return
    logger.warning("시험 서버 발송 막음: 허용 목록에 없는 번호라 보내지 않았습니다 (끝 4자리=%s)", number[-4:])
    raise OutboundMessageBlocked("recipient not in allowlist")
