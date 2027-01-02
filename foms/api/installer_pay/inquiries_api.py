"""설치 시공비 — 기사님 문의 API(설계서 ``2026-12-19-installer-pay-phone-dashboard`` §3.4).

- ``POST /my/inquiries`` ``{month, line_ref, reason, message}`` → 201 ``{inquiry}``. 기사님은 로그인 계정에서 서버가 찾고
  요청 몸의 ``worker_key`` 는 무시한다. 계정이 기사님에게 안 붙었으면 403.
- ``GET /my/inquiries?month=`` → ``{inquiries}`` (내 것만).
- ``GET /inquiries?month=&worker=`` → ``{inquiries, open_by_worker, waiting}`` (회계 · 관리자만).
- ``PUT /inquiries/<id>`` ``{answer}`` → ``{inquiry}`` (회계 · 관리자만, ``DONE`` 으로).

만들기 · 답하기가 커밋된 뒤에만 알림(:mod:`foms.services.notifications.installer_pay_inquiry_notice`)을 부른다.
알림 모듈이 없거나 실패해도 문의 저장은 그대로 둔다.
"""
from __future__ import annotations

import importlib
import logging
from typing import Any

from flask import g, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.datetime_kst import get_today_kst
from foms.services.installer_pay import inquiry_lines
from foms.services.installer_pay.inquiries import (
    MSG_BAD_MONTH,
    MSG_UNLINKED,
    InquiryError,
    answer_inquiry,
    create_inquiry,
    inquiry_view,
    linked_worker_name,
    list_mine,
    list_month,
    valid_month,
)
from foms.services.installer_pay.phone_view import settings_value
from foms.services.installer_pay.settings_phone import MSG_PHONE_HIDDEN, phone_is_hidden
from models import SecurityLog

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
_READ_FAILED = "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요."
_NOTICE_MODULE = "foms.services.notifications.installer_pay_inquiry_notice"
_NAME_MAX = 40


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _my_user() -> tuple[Any, Any]:
    """로그인한 기사님 후보. 비로그인 401, 협력사 계정 · 설정에서 폰을 막아 둔 때 403."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, fail(401, "로그인이 필요합니다.")
    if getattr(user, "partner_org_id", None) is not None:
        return None, fail(403, MSG_UNLINKED)
    if phone_is_hidden(settings_value(get_db())):
        return None, fail(403, MSG_PHONE_HIDDEN)
    return user, None


def _notify(func_name: str, inquiry_id: int, actor_user_id: int) -> None:
    """커밋 뒤 알림. 알림 모듈이 아직 없거나 실패해도 문의 결과는 그대로 둔다."""
    from models import InstallerPayInquiry

    db = get_db()
    try:
        notice = importlib.import_module(_NOTICE_MODULE)
    except ImportError:
        logger.info("[INSTALLER_PAY] 문의 알림 모듈 없음 — 알림 건너뜀 id=%s", inquiry_id)
        return
    try:
        row = db.get(InstallerPayInquiry, inquiry_id)
        getattr(notice, func_name)(db, row, actor_user_id)
    except Exception:  # noqa: BLE001 - 알림 실패는 저장된 문의와 무관
        logger.exception("[INSTALLER_PAY] 문의 알림 실패 %s id=%s", func_name, inquiry_id)


@installer_pay_api_bp.route("/my/inquiries", methods=["POST"], endpoint="create_my_inquiry")
def api_create_my_inquiry():
    """기사님이 명세서 줄에 대해 사무실에 문의를 보낸다."""
    user, denied = _my_user()
    if denied:
        return denied
    body = _body()
    db = get_db()
    try:
        row = create_inquiry(db, user=user, month=body.get("month"), line_ref=body.get("line_ref"),
                             reason=body.get("reason"), message=body.get("message"),
                             check_line=inquiry_lines.assert_my_line)
        view = inquiry_view(row)
        db.add(SecurityLog(user_id=int(user.id), action="INSTALLER_PAY_INQUIRY_CREATED",
                           target_type="installer_pay_inquiry", target_id=view["id"],
                           message=f"시공비 문의 {view['month']} {view['reason']}",
                           detail={"month": view["month"], "reason": view["reason"], "line_ref": view["line_ref"]}))
        db.commit()
    except InquiryError as exc:
        db.rollback()
        return fail(exc.status_code, exc.message)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 문의 저장 실패 user=%s", getattr(user, "id", None))
        return fail(500, _SAVE_FAILED)
    _notify("notify_inquiry_created", view["id"], int(user.id))
    return ok({"inquiry": view}, 201)


@installer_pay_api_bp.route("/my/inquiries", methods=["GET"], endpoint="my_inquiries")
def api_my_inquiries():
    """내 문의와 처리 상태(그 달)."""
    user, denied = _my_user()
    if denied:
        return denied
    month = (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")
    if not valid_month(month):
        return fail(400, MSG_BAD_MONTH)
    db = get_db()
    try:
        if linked_worker_name(db, int(user.id)) is None:
            return fail(403, MSG_UNLINKED)
        data = {"inquiries": list_mine(db, user_id=int(user.id), month=month)}
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 내 문의 읽기 실패 user=%s", getattr(user, "id", None))
        return fail(500, _READ_FAILED)
    db.rollback()
    return ok(data)


@installer_pay_api_bp.route("/inquiries", methods=["GET"], endpoint="month_inquiries")
def api_month_inquiries():
    """회계용 — 그 달 문의와 기사님마다 기다리는 문의 수."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    month = (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")
    if not valid_month(month):
        return fail(400, MSG_BAD_MONTH)
    worker = (request.args.get("worker") or "").strip()[:_NAME_MAX] or None
    db = get_db()
    try:
        data = list_month(db, month=month, worker=worker)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 문의 읽기 실패 month=%s", month)
        return fail(500, _READ_FAILED)
    db.rollback()
    return ok(data)


@installer_pay_api_bp.route("/inquiries/<int:inquiry_id>", methods=["PUT"], endpoint="answer_inquiry")
def api_answer_inquiry(inquiry_id: int):
    """회계 담당이 답을 적어 문의를 끝낸다 → 그 기사님께 답 알림."""
    actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    try:
        row = answer_inquiry(db, inquiry_id=inquiry_id, actor=actor, answer=_body().get("answer"))
        view = inquiry_view(row)
        db.add(SecurityLog(user_id=int(actor.id), action="INSTALLER_PAY_INQUIRY_ANSWERED",
                           target_type="installer_pay_inquiry", target_id=inquiry_id,
                           message=f"시공비 문의 답 {view['month']}", detail={"month": view["month"]}))
        db.commit()
    except InquiryError as exc:
        db.rollback()
        return fail(exc.status_code, exc.message)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 문의 답 저장 실패 id=%s", inquiry_id)
        return fail(500, _SAVE_FAILED)
    _notify("notify_inquiry_answered", inquiry_id, int(actor.id))
    return ok({"inquiry": view})
