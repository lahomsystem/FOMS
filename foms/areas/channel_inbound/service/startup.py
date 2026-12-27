"""서버가 켜질 때 웹훅 열쇠가 있는지 본다."""

from __future__ import annotations

import logging
import os
import sys

from foms.areas.channel_inbound.service.envelope import _webhook_envelope_key
from foms.areas.channel_inbound.service.signing import (
    CHANNEL_SIGNING_KEY,
    CHANNEL_SIGNING_KEY_HAUD,
    CHANNEL_SIGNING_KEY_LAHOM,
)

logger = logging.getLogger("foms.services.channel_security")


def _is_railway_web_process() -> bool:
    """Railway 위 gunicorn(웹) 프로세스인지 — 웹훅을 받는 곳만 열쇠 빠짐을 알린다.

    WORKER(RQ) · SIDEFX · cron 도 앱을 불러 이 모듈이 읽히지만 웹훅은 받지 않고 열쇠도 없다.
    거기서까지 알리면 기동마다 헛경보가 쌓인다.
    """
    if not (os.environ.get("RAILWAY_ENVIRONMENT") or "").strip():
        return False
    return "gunicorn" in os.path.basename(sys.argv[0] if sys.argv else "")


def _warn_default_on_webhook_keys() -> None:
    """스위치를 비워 둔(기본 켬) Railway 서비스에서 웹훅 열쇠가 빠졌으면 기동 때 크게 알린다.

    기동을 막지는 않는다(웹훅을 안 받는 서비스까지 멈추면 안 된다). 다만 이 상태면 들어오는
    채널톡 웹훅이 모두 401 이나 500 으로 조용히 버려지므로 ``logger.error`` 로 남겨 Sentry 에 뜨게 한다.
    """
    if not any((CHANNEL_SIGNING_KEY, CHANNEL_SIGNING_KEY_HAUD, CHANNEL_SIGNING_KEY_LAHOM)):
        logger.error(
            "[ChannelSecurity] CHANNEL_INBOUND_ENABLED 미설정(기본 켬)인데 CHANNEL_SIGNING_KEY* 가 "
            "없다 — 채널톡 웹훅이 모두 401 로 버려진다. 키를 넣거나 CHANNEL_INBOUND_ENABLED=false 로 끈다"
        )
    try:
        _webhook_envelope_key()
    except RuntimeError as exc:
        logger.error(
            "[ChannelSecurity] CHANNEL_INBOUND_ENABLED 미설정(기본 켬)인데 웹훅 봉투 키가 쓸 수 없다 — "
            "채널톡 웹훅 접수가 실패한다: %s", exc,
        )


def validate_webhook_config() -> None:
    """enforce 상태(``CHANNEL_INBOUND_ENABLED`` 명시적 true)의 필수 key 를 기동 시 검증한다.

    unset(dev/test 기본)·명시적 false 면 no-op — fail-start 는 운영 enforcement 를 명시적
    으로 켠 배포에서만 발동한다. enforce 상태에서 provider token key(``CHANNEL_SIGNING_KEY``)
    나 envelope key 가 없으면 ``RuntimeError`` 로 앱 기동을 막는다(조용한 우회 금지).
    """
    flag = os.environ.get("CHANNEL_INBOUND_ENABLED", "").strip().lower()
    if flag != "true":
        if not flag and _is_railway_web_process():
            _warn_default_on_webhook_keys()
        return
    if not os.environ.get("CHANNEL_SIGNING_KEY", "").strip():
        raise RuntimeError(
            "CHANNEL_SIGNING_KEY is required when CHANNEL_INBOUND_ENABLED=true"
        )
    _webhook_envelope_key()
