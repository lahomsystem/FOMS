"""서버가 켜질 때 웹훅 열쇠가 있는지 본다."""

from __future__ import annotations

import logging
import os
import sys

from foms.areas.channel_inbound.service.envelope import webhook_envelope_key
from foms.areas.channel_inbound.service.signing import signing_keys
from foms.core.settings import env_text

logger = logging.getLogger("foms.services.channel_security")


def _is_railway_web_process() -> bool:
    """Railway 에서 도는 웹 서버인지. 워커와 밤 작업도 이 파일을 읽지만 웹훅은 받지 않으니 알릴 것이 없다."""
    if not env_text("RAILWAY_ENVIRONMENT"):
        return False
    return "gunicorn" in os.path.basename(sys.argv[0] if sys.argv else "")


def _warn_default_on_webhook_keys() -> None:
    """받기 설정을 비워 둔 채(켜진 것으로 본다) 열쇠가 빠졌으면 크게 알린다.

    서버를 멈추지는 않는다. 다만 이대로면 채널톡이 보낸 글이 모두 조용히 버려지므로 고장으로 기록한다.
    """
    if not signing_keys():
        logger.error(
            "[ChannelSecurity] CHANNEL_INBOUND_ENABLED 미설정(기본 켬)인데 CHANNEL_SIGNING_KEY* 가 "
            "없다 — 채널톡 웹훅이 모두 401 로 버려진다. 키를 넣거나 CHANNEL_INBOUND_ENABLED=false 로 끈다"
        )
    try:
        webhook_envelope_key()
    except RuntimeError as exc:
        logger.error(
            "[ChannelSecurity] CHANNEL_INBOUND_ENABLED 미설정(기본 켬)인데 웹훅 봉투 키가 쓸 수 없다 — "
            "채널톡 웹훅 접수가 실패한다: %s", exc,
        )


def validate_webhook_config() -> None:
    """받기를 켜 두었으면(``CHANNEL_INBOUND_ENABLED=true``) 꼭 있어야 하는 열쇠를 확인한다.

    Raises:
        RuntimeError: 켜 두었는데 서명 열쇠나 봉투 열쇠가 없거나 틀렸을 때.
    """
    flag = env_text("CHANNEL_INBOUND_ENABLED").lower()
    if flag != "true":
        if not flag and _is_railway_web_process():
            _warn_default_on_webhook_keys()
        return
    if not env_text("CHANNEL_SIGNING_KEY"):
        raise RuntimeError(
            "CHANNEL_SIGNING_KEY is required when CHANNEL_INBOUND_ENABLED=true"
        )
    webhook_envelope_key()
