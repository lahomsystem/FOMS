"""옛 받기 코드와 새 받기 코드에 같은 것을 넣고 견주는 도구."""

from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import logging
from collections.abc import Callable
from typing import Any

from flask import Flask

from foms.api.channel import channel_webhooks as old_webhooks
from foms.areas.channel_inbound.routes import webhooks as new_webhooks
from tests.support.channel_inbound_paths import CODE, PATCHES

OLD, NEW = 0, 1
SIDES = (OLD, NEW)

#: 시험에서만 쓰는 지어낸 열쇠.
SIGNING_KEY = "made-up-webhook-key"
ENVELOPE_KEY = "11" * 32

#: 옛 코드와 새 코드가 함께 쓰는 로그 이름.
LOGGERS = ("foms.services.channel_security", "foms.services.channel_inbound", "foms.services.channel_identity",
           "foms.services.channel_quick_actions", "foms.api.channel.channel_functions")


def code(name: str, side: int) -> Any:
    """표의 이름을 그쪽 코드에서 꺼낸다."""
    module, _, attribute = CODE[name][side].partition(":")
    found = importlib.import_module(module)
    return getattr(found, attribute) if attribute else found


def patch_both(monkeypatch: Any, name: str, fake: Any) -> None:
    """두 코드가 읽어 쓰는 자리에 같은 가짜를 끼운다."""
    for place in PATCHES[name]:
        monkeypatch.setattr(place.replace(":", "."), fake)


def set_signing_keys(monkeypatch: Any, main: str = SIGNING_KEY, haud: str = "", lahom: str = "") -> None:
    """두 코드가 켜질 때 읽어 둔 웹훅 열쇠를 바꾼다."""
    names = ("CHANNEL_SIGNING_KEY", "CHANNEL_SIGNING_KEY_HAUD", "CHANNEL_SIGNING_KEY_LAHOM")
    for name, value in zip(names, (main, haud, lahom), strict=True):
        for side in SIDES:
            monkeypatch.setattr(code("signing", side), name, value)


def sign(body: bytes, key: str = SIGNING_KEY) -> str:
    """채널톡이 웹훅에 붙이는 서명."""
    return hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def _old_webhook() -> Any:
    return old_webhooks.verify_webhooks_signature() or old_webhooks.handle_webhook()


WEBHOOKS: tuple[Callable[[], Any], ...] = (_old_webhook, new_webhooks.handle_webhook)


def outcome(run: Callable[..., Any], *args: Any, **kwargs: Any) -> tuple[Any, ...]:
    """돌려준 값이나, 낸 오류의 이름과 글."""
    try:
        return "답", run(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001 — 두 코드가 낸 오류까지 견준다
        return "오류", type(exc).__name__, str(exc)


def ask(app: Flask, view: Callable[[], Any], **request: Any) -> tuple[Any, ...]:
    """요청 하나를 view 에 바로 넣고 (상태 번호, 머리글, 몸)을 받는다. 앞을 막는 옛 문이 새 문의 답을 가리지 않게 한다."""

    def run() -> tuple[int, dict[str, str], str]:
        response = app.make_response(view())
        return response.status_code, dict(response.headers), response.get_data(as_text=True)

    with app.test_request_context(**request):
        return outcome(run)


def body_of(payload: Any) -> bytes:
    """채널톡이 보내는 꼴의 본문."""
    return json.dumps(payload, ensure_ascii=False).encode()


def said(caplog: Any) -> list[tuple[str, str]]:
    """받기 코드가 지금까지 남긴 (세기, 글). 읽고 나면 비운다."""
    lines = [(logging.getLevelName(r.levelno), r.getMessage()) for r in caplog.records if r.name in LOGGERS]
    caplog.clear()
    return lines
