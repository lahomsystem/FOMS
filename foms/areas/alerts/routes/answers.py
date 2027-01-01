"""알림 주소들이 함께 쓰는 답 틀. 저장하다 오류가 나면 되돌리고 무엇을 못 했는지 알려 준다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import jsonify
from sqlalchemy.orm import scoped_session

from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception

Answer = tuple[dict[str, Any], int]


def with_message(text: str) -> dict[str, Any]:
    """종 알림 주소가 쓰는 실패 답."""
    return {"success": False, "message": text}


def with_error(text: str) -> dict[str, Any]:
    """휴대폰 알림 주소와 다시 띄울 알림이 쓰는 실패 답."""
    return {"success": False, "data": None, "error": text}


def save_and_answer(work: Callable[[scoped_session], Answer], failed: dict[str, Any]) -> Any:
    """``work`` 가 준 답을 보낸다. 오류가 나면 되돌리고 ``failed`` 를 500 으로 보낸다."""
    db = None
    try:
        db = get_db()
        body, status = work(db)
        return jsonify(body), status
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면에 알려야 한다
        log_handled_exception()
        if db is not None:
            db.rollback()
        return jsonify(failed), 500


def send_and_answer(work: Callable[[scoped_session], Answer], failed: str) -> Any:
    """알림을 보내는 주소의 답. 되돌리기까지 실패해도 ``failed`` 를 500 으로 보낸다."""
    db = None
    try:
        db = get_db()
        body, status = work(db)
        return jsonify(body), status
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면에 알려야 한다
        log_handled_exception()
        if db is not None:
            _roll_back(db)
        return jsonify(with_message(failed)), 500


def _roll_back(db: scoped_session) -> None:
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 — 되돌리기가 실패해도 처음 오류를 화면에 알려야 한다
        log_handled_exception("notifications rollback")
