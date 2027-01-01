"""설치 시공비 — 지사 실측비 · 월 운영비용 고치기(수당-002).

- ``POST /branch/measures`` ``{work_date, order_id, worker_name, mode: km|amt|off, km?, amount?, reason, added?, replaces?}``
- ``POST /branch/monthly`` ``{month, worker_name, amount, scope: this|from_this|from_next, reason, replaces?}``
- ``POST /branch/entries/<id>/void`` — 자동 값으로 되돌리기 · 더한 집 지우기.
- ``POST /branch/distances`` ``{month, worker_name}`` — 거리를 못 잰 집을 거점에서 바로 잰다(많아야 20곳 · 15초).
- ``GET /branch/fee-preview?free_km=&base=&step_km=&step_pay=&kms=79,80`` → ``{rows: [{km, amount}]}`` — 쓰는 것은 없다(셈을 서버 한 곳에 두려고).

마감된 달은 409. 돈이 바뀌므로 저장한 뒤 폰 기억(:mod:`live_cache`)을 비운다. 검사와 잠금은
:mod:`foms.services.installer_pay.branch_entries` 가 하고, 여기서는 권한 · 커밋 · 감사 기록만 맡는다.
"""
from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.api.installer_pay import settings_api
from foms.core.own_words import own_words
from foms.services.installer_pay import live_cache
from foms.services.installer_pay.branch_measure import measure_branch_now
from foms.services.installer_pay.branch_entries import (branch_entry_dict, branch_worker, save_measure, save_monthly,
                                                        void_branch_entry)
from foms.services.installer_pay.branch_rules import clean_rule, measure_fee
from foms.services.installer_pay.entries import EntryError
from foms.services.installer_pay.month_view import month_view
from foms.services.installer_pay.settings import load_settings
from models import Order, SecurityLog

logger = logging.getLogger(__name__)

PREVIEW_MAX = 20
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _log(db, actor, action: str, target_id, message: str, detail: dict) -> None:
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry", target_id=target_id,
                       message=message, detail=detail))


def _saved(work, what: str):
    """저장 한 번 → ``(결과, None)`` 또는 ``(None, 거절 응답)``."""
    db = get_db()
    try:
        result = work(db)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return None, fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] %s 실패", what)
        return None, fail(500, _SAVE_FAILED)
    live_cache.drop()
    return result, None


@installer_pay_api_bp.route("/branch/measures", methods=["POST"], endpoint="save_branch_measure")
def api_save_measure():
    """실측비 고치기 · 실측한 집 더하기."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()

    def work(db):
        row, old = save_measure(db, body, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_MEASURE_SAVED", row.id, f"지사 실측비 고침: {row.work_date.isoformat()}",
             {**branch_entry_dict(row), "replaces": old.id if old is not None else None})
        return {"entry": branch_entry_dict(row), "voided": branch_entry_dict(old)}

    result, refused = _saved(work, "실측비 저장")
    return refused or ok(result, 201)


@installer_pay_api_bp.route("/branch/monthly", methods=["POST"], endpoint="save_branch_monthly")
def api_save_monthly():
    """월 운영비용 바꾸기 — 이 달만 · 이 달부터 계속 · 다음 달부터 계속."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()

    def work(db):
        done = save_monthly(db, body, actor_user_id=int(actor.id))
        entry, voided = branch_entry_dict(done["entry"]), branch_entry_dict(done["voided"])
        _log(db, actor, "INSTALLER_PAY_MONTHLY_SAVED", entry["id"] if entry else None,
             f"지사 운영비용 바꿈: {done['month']}",
             {**{k: done[k] for k in ("scope", "month", "worker", "amount", "before")},
              "reason": str(body.get("reason") or "").strip(), "voided": voided["id"] if voided else None})
        return {**done, "entry": entry, "voided": voided}

    result, refused = _saved(work, "운영비용 저장")
    return refused or ok(result, 201)


@installer_pay_api_bp.route("/branch/entries/<int:entry_id>/void", methods=["POST"], endpoint="void_branch_entry")
def api_void_entry(entry_id: int):
    """자동 값으로 되돌리기."""
    actor, denied = accounting_user()
    if denied:
        return denied

    def work(db):
        row = void_branch_entry(db, entry_id, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_BRANCH_VOIDED", row.id, f"지사 정산 고친 것 되돌림: {row.work_date.isoformat()}",
             {**branch_entry_dict(row), "created_by": row.created_by_user_id})
        return {"entry": branch_entry_dict(row)}

    result, refused = _saved(work, "되돌리기")
    return refused or ok(result)


@installer_pay_api_bp.route("/branch/distances", methods=["POST"], endpoint="measure_branch_distances")
def api_measure_distances():
    """그 달 그 지사의 거리 못 잰 집을 바로 잰다. 못 잰 것은 밤에 다시 잰다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body, db = _body(), get_db()
    month, name = str(body.get("month") or ""), str(body.get("worker_name") or "").strip()
    try:
        people = month_view(db, month, worker=name)["people"] if len(month) == 7 and name else []
        branch = (people[0].get("branch") if people else None) or {}
        ids = sorted({m["order_id"] for m in branch.get("measures") or [] if m["status"] == "no_distance"})
        if not ids:
            return fail(400, "거리를 잴 집이 없습니다. 화면을 새로 고친 뒤 다시 봐 주세요.")
        _version, settings = load_settings(db)
        _worker, rules = branch_worker(settings, people[0]["worker_key"], month)
        orders = db.query(Order).filter(Order.id.in_(ids)).all()
        measured = measure_branch_now(db, orders, rules["measure"] or {}, settings_api._route_converter())
        _log(db, actor, "INSTALLER_PAY_BRANCH_DISTANCE", None, f"지사 실측 거리 재기: {len(measured['ok'])}곳",
             {"month": month, "order_ids": ids, "measured": measured})
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except (SQLAlchemyError, ValueError):
        db.rollback()
        logger.exception("[INSTALLER_PAY] 지사 거리 재기 실패")
        return fail(500, "거리를 재지 못했습니다. 잠시 뒤 다시 해 주세요.")
    live_cache.drop()
    return ok({"measured": measured})


@installer_pay_api_bp.route("/branch/fee-preview", methods=["GET"], endpoint="branch_fee_preview")
def api_fee_preview():
    """설정 화면의 [바로 계산해 보기]와 고치는 창의 미리 보기."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    kms = [km.strip() for km in request.args.get("kms", "").split(",") if km.strip()]
    if not 0 < len(kms) <= PREVIEW_MAX:
        return fail(400, f"거리는 한 번에 {PREVIEW_MAX}개까지 계산할 수 있습니다.")
    try:
        rule = clean_rule(request.args)
        meters = [Decimal(km) * 1000 for km in kms]
        if not all(m.is_finite() and 0 <= m <= 10_000_000 for m in meters):
            raise InvalidOperation
    except InvalidOperation:
        return fail(400, "거리(km)를 숫자로 넣어 주세요.")
    except ValueError as exc:
        return fail(400, own_words(exc, "칸에 숫자를 적어 주세요."))
    return ok({"rows": [{"km": float(m / 1000), "amount": measure_fee(m, rule)["amount"]} for m in meters]})
