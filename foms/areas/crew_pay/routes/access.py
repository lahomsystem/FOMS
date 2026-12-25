"""시공비 주소가 함께 쓰는 답 꼴과 권한 확인."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Optional, TypeVar

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.crew_pay.schemas.month_names import valid_month
from foms.areas.crew_pay.service.entries import EntryError
from foms.areas.crew_pay.service.inquiries import MSG_BAD_MONTH
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst
from foms.services.settlement_channel_access import is_accounting_or_admin

SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
Saved = TypeVar("Saved")


def ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str, data: Any = None):
    return jsonify({"success": False, "data": data, "error": error}), status


def request_body() -> dict[str, Any]:
    """보내온 JSON. 사전이 아니면 빈 사전으로 본다."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def accounting_user() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """관리자 · 회계만(정산 화면과 같은 게이트). 협력사 계정은 role 과 무관하게 거부."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, fail(401, "로그인이 필요합니다.")
    if not is_accounting_or_admin(user) or getattr(user, "partner_org_id", None) is not None:
        return None, fail(403, "회계팀과 관리자만 볼 수 있습니다.")
    return user, None


def asked_month() -> str:
    """주소에 적힌 달. 안 적었으면 이번 달이다."""
    return (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")


def accounting_month() -> tuple[str, Optional[tuple[Any, int]]]:
    """회계 권한과 달을 함께 확인한다 → ``(달, 거절하는 답)``. 거절할 것이 없으면 뒤 칸이 None 이다."""
    _actor, denied = accounting_user()
    if denied:
        return "", denied
    month = asked_month()
    if not valid_month(month):
        return "", fail(400, MSG_BAD_MONTH)
    return month, None


def save_or_refuse(
    logger: logging.Logger, failed_note: str, work: Callable[[Any], Saved],
) -> tuple[Optional[Saved], Optional[tuple[Any, int]]]:
    """저장하는 일 하나를 하고 커밋한다 → ``(일의 결과, 거절하는 답)``. 거절되거나 실패하면 모두 되돌린다."""
    db = get_db()
    try:
        saved = work(db)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return None, fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception(failed_note)
        return None, fail(500, SAVE_FAILED)
    return saved, None
